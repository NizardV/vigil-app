"""Logique métier du module watch (seule porte d'entrée pour les autres modules)."""

import re
from datetime import datetime
from typing import Any
from urllib.parse import quote

from django.conf import settings
from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify
from procrastinate.exceptions import AlreadyEnqueued

from core import ai_budget, inventory
from core.llm import GeminiClient, LLMBudgetError
from core.netfetch import FetchError

from . import analysis, feeds, notify, stories, suggestions
from .models import Article, Feedback, Source, Story, Theme

FEEDBACK_AUTHOR_LIMIT = 100
WEB_AUTHOR = "web"
MAX_THEMES = 100
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")

for_you = suggestions.for_you
top_stories = suggestions.top_stories
visible_stories = suggestions.visible_stories


class WatchError(Exception):
    """Demande refusée. Le message est destiné à l'écran."""


def make_llm() -> GeminiClient | None:
    """Client Gemini, ou None si la clé n'est pas configurée."""
    if not settings.GEMINI_API_KEY:
        return None
    return GeminiClient(settings.GEMINI_API_KEY, settings.GEMINI_MODEL, timeout=120, budget=ai_budget)


def run_fetch() -> dict[str, Any]:
    return feeds.fetch_due_sources()


def run_analysis() -> dict[str, Any]:
    llm = make_llm()
    if llm is None:
        return {"status": "not_configured"}
    return {"status": "ok", **analysis.process_pending(llm)}


def run_stories(*, now: datetime | None = None) -> dict[str, Any]:
    llm = make_llm()
    if llm is None:
        return {"status": "not_configured"}
    now = now or timezone.now()
    try:
        result = stories.group(llm, now=now)
    except LLMBudgetError:
        result = {"budget": True}
    return {"status": "ok", **result, "notified": notify.notify(now)}


# --- Thématiques ---------------------------------------------------------------------------------------------------


def refresh_soon() -> None:
    """Collecte sans attendre le prochain passage (une collecte déjà en attente suffit)."""
    from .tasks import fetch_sources

    try:
        with transaction.atomic():
            fetch_sources.defer(timestamp=int(timezone.now().timestamp()))
    except AlreadyEnqueued:
        pass


def follow_theme(theme: Theme, followed: bool) -> None:
    theme.followed = followed
    theme.save(update_fields=["followed"])
    if followed:
        refresh_soon()


def add_theme(name: str) -> Theme:
    """Crée une thématique libre, alimentée par une recherche Google Actualités sur son nom."""
    name = " ".join(_CONTROL.sub(" ", name).split())
    if not 2 <= len(name) <= 60:
        raise WatchError("Le nom doit faire entre 2 et 60 caractères.")
    if Theme.objects.filter(name__iexact=name).exists():
        raise WatchError(f"La thématique « {name} » existe déjà.")
    if Theme.objects.count() >= MAX_THEMES:
        raise WatchError(f"Pas plus de {MAX_THEMES} thématiques.")
    base = slugify(name)[:50] or "theme"
    slug, n = base, 2
    while Theme.objects.filter(slug=slug).exists():
        slug, n = f"{base}-{n}", n + 1
    url = f"https://news.google.com/rss/search?q={quote(name)}&hl=fr&gl=FR&ceid=FR:fr"
    with transaction.atomic():
        theme = Theme.objects.create(name=name, slug=slug, custom=True)
        Source.objects.create(theme=theme, name="Google Actualités", url=url, feed_url=url)
    refresh_soon()
    return theme


def delete_theme(theme: Theme) -> None:
    if not theme.custom:
        raise WatchError("Seules les thématiques que tu as ajoutées se suppriment. Décoche celle-ci.")
    theme.delete()


def add_source(theme: Theme, url: str) -> Source:
    """Ajoute un site, un flux ou une chaîne YouTube, après avoir vérifié qu'on sait le lire."""
    url = url.strip()
    if "://" not in url:
        url = f"https://{url}"
    if len(url) > 500 or not feeds.normalize_url(url):
        raise WatchError("Adresse invalide.")
    if theme.sources.filter(url=url).exists():
        raise WatchError("Cette source est déjà dans la thématique.")
    source = Source(theme=theme, url=url)
    try:
        source.name = feeds.check_source(source)[:100]
    except (FetchError, ValueError, OSError):
        raise WatchError(
            "Vigil n'arrive pas à lire cette adresse : aucun flux d'articles ou de vidéos trouvé."
        ) from None
    if theme.sources.filter(feed_url=source.feed_url).exists():
        raise WatchError("Cette source est déjà dans la thématique.")
    source.save()
    refresh_soon()
    return source


# --- Articles et sujets --------------------------------------------------------------------------------------------


def rate(article: Article, rating: int | None) -> None:
    """« Plus comme ça » (1), « Moins comme ça » (-1) ou avis retiré (None). Remplace tout avis précédent."""
    article.feedbacks.all().delete()
    if rating is not None:
        record_feedback(article.pk, rating, WEB_AUTHOR, origin="web")


def save_for_later(article: Article, saved: bool) -> None:
    article.saved_at = timezone.now() if saved else None
    article.save(update_fields=["saved_at"])


def mark_opened(article: Article) -> None:
    article.opened_at = timezone.now()
    article.save(update_fields=["opened_at"])


def saved_articles():
    return Article.objects.exclude(saved_at=None).select_related("source__theme", "analysis").order_by("-saved_at")


def follow_story(story: Story, followed: bool) -> None:
    story.followed = followed
    # Le suivi signale la SUITE : sans date de référence, le sujet déjà lu serait notifié aussitôt.
    if followed and story.notified_at is None:
        story.notified_at = timezone.now()
    story.save(update_fields=["followed", "notified_at"])


def server_note(story: Story) -> dict[str, Any] | None:
    """Ce que le sujet change pour le serveur, ou None s'il ne vise aucun paquet Linux ou sans relevé récent."""
    packages = notify.story_packages(story)
    if not packages:
        return None
    found = inventory.lookup(packages)
    if found is None:
        return None
    names = ", ".join(f"{name} {version}" for name, version in found.items())
    if found:
        return {"concerned": True, "text": f"Installé sur ton serveur : {names}. À vérifier."}
    plural = len(packages) > 1
    verb = "ne sont pas installés" if plural else "n'est pas installé"
    return {"concerned": False, "text": f"{', '.join(packages)} {verb} sur ton serveur."}


def record_feedback(article_id: int, rating: int, author: str, origin: str = "discord") -> Feedback | None:
    """Enregistre un 👍/👎 (le dernier retour d'un auteur remplace le précédent). None si l'article n'existe pas."""
    if rating not in (1, -1):
        raise ValueError("la note doit valoir 1 (👍) ou -1 (👎)")
    if not Article.objects.filter(pk=article_id).exists():
        return None
    feedback, _ = Feedback.objects.update_or_create(
        article_id=article_id,
        author=(author or "inconnu")[:FEEDBACK_AUTHOR_LIMIT],
        defaults={"rating": rating, "origin": origin, "created_at": timezone.now()},
    )
    return feedback


def search_articles(query: str, limit: int = 20):
    """Recherche plein texte (titre + résumé). Remplace l'ancienne recherche sémantique, sans modèle local."""
    # PostgreSQL refuse l'octet nul (erreur 500) : on retire les caractères de contrôle et on borne la longueur.
    query = _CONTROL.sub(" ", query or "").strip()[:200]
    if not query:
        return Article.objects.none()
    vector = SearchVector("title", weight="A", config="simple") + SearchVector(
        "analysis__summary", weight="B", config="simple"
    )
    search = SearchQuery(query, config="simple", search_type="websearch")
    return (
        Article.objects.annotate(rank=SearchRank(vector, search))
        .filter(rank__gt=0)
        .order_by("-rank", "-fetched_at")
        .select_related("source__theme", "analysis")[:limit]
    )
