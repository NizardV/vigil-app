"""« Pour toi » : classe les articles selon leur intérêt, leur fraîcheur et tes goûts, et dit pourquoi.

Aucun appel à l'IA ici : le classement est recalculé à chaque affichage et réagit donc tout de suite à un clic.
"""

import math
import unicodedata
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta

from django.db.models import Count, Max, Q
from django.db.models.functions import Coalesce

from core.models import Project

from .models import Article, Feedback, Story, Theme

LIMIT = 30
STORY_LIMIT = 7
MEMORY = timedelta(days=90)  # durée pendant laquelle un goût compte
MIN_SIGNALS = 5  # avant cela, Vigil ne connaît pas assez tes goûts pour parler de découverte
DISCOVERY_EVERY = 6  # une suggestion sur six sort de tes habitudes


@dataclass
class Suggestion:
    article: Article
    reason: str
    kind: str  # project | taste | discovery | theme


def _plain(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))


def _tastes(now: datetime) -> tuple[Counter, Counter, int]:
    """(poids des mots-clés, poids des thématiques, nombre de signaux), d'après les avis et les ouvertures."""
    tags: Counter = Counter()
    themes: Counter = Counter()
    signals = 0
    ratings = Feedback.objects.filter(created_at__gte=now - MEMORY).select_related(
        "article__source", "article__analysis"
    )
    opened = Article.objects.filter(opened_at__gte=now - MEMORY).select_related("source", "analysis")
    weighted = [(f.article, float(f.rating)) for f in ratings] + [(a, 0.3) for a in opened]
    for article, weight in weighted:
        signals += 1
        themes[article.source.theme_id] += weight
        for tag in article.analysis.tags if hasattr(article, "analysis") else []:
            tags[tag] += weight
    return tags, themes, signals


def _project_match(article: Article, technologies: dict[str, tuple[str, str]]) -> str:
    for tag in article.analysis.tags:
        if found := technologies.get(_plain(tag)):
            technology, project = found
            return f"Concerne {technology}, utilisé par {project}"
    return ""


def for_you(now: datetime, *, theme_id: int | None = None) -> list[Suggestion]:
    age = Coalesce("published_at", "fetched_at")
    themes = Theme.objects.filter(followed=True)
    if theme_id:
        themes = themes.filter(pk=theme_id)
    pool = []
    for theme in themes:
        rows = (
            Article.objects.annotate(age=age)
            .filter(
                source__theme=theme,
                story=None,
                analysis__relevance_score__gte=theme.min_score,
                age__gte=now - timedelta(days=theme.lookback_days),
            )
            .exclude(feedbacks__rating=-1)
            .select_related("source__theme", "analysis")
            .order_by("-age")
        )
        pool += rows[:100]
    tags, theme_tastes, signals = _tastes(now)
    technologies = {
        _plain(technology): (technology, project.name)
        for project in Project.objects.all()
        for technology in project.technologies
    }

    scored = []
    for article in pool:
        days = max(0.0, (now - article.age).total_seconds() / 86400)
        taste = math.tanh(sum(tags[t] for t in article.analysis.tags) / 2)
        reason = _project_match(article, technologies)
        value = article.analysis.relevance_score - 0.8 * days + 2 * taste + (1.0 if reason else 0.0)
        value += math.tanh(theme_tastes[article.source.theme_id] / 5) - (1.5 if article.opened_at else 0.0)
        liked = max(article.analysis.tags, key=lambda t: tags[t], default="")
        if reason:
            kind = "project"
        elif liked and tags[liked] >= 1:
            kind, reason = "taste", f"Tu as aimé d'autres contenus sur « {liked} »"
        else:
            kind, reason = "theme", f"Dans ta thématique {article.source.theme.name}"
        scored.append((value, Suggestion(article, reason, kind)))
    rare = _rare_themes(scored, theme_tastes) if signals >= MIN_SIGNALS and not theme_id else set()
    return _mix(scored, rare)


def _rare_themes(scored: list[tuple[float, Suggestion]], tastes: Counter) -> set[int]:
    """La moitié la moins consultée des thématiques présentes."""
    present = sorted({s.article.source.theme_id for _, s in scored}, key=lambda pk: (tastes[pk], pk))
    return set(present[: len(present) // 2])


def _mix(scored: list[tuple[float, Suggestion]], rare: set[int]) -> list[Suggestion]:
    """Meilleurs d'abord, en alternant les thématiques et les sources ; de temps en temps, une découverte."""
    left, shown = list(scored), Counter()
    result: list[Suggestion] = []

    def rank(entry: tuple[float, Suggestion]) -> tuple[float, int]:
        article = entry[1].article
        return entry[0] - 0.6 * shown["theme", article.source.theme_id] - 0.6 * shown[
            "source", article.source_id
        ], article.pk

    while left and len(result) < LIMIT:
        choices = left
        discovery = False
        if rare and len(result) % DISCOVERY_EVERY == DISCOVERY_EVERY - 1:
            unusual = [e for e in left if e[1].article.source.theme_id in rare]
            choices, discovery = unusual or left, bool(unusual)
        best = max(choices, key=rank)
        left.remove(best)
        suggestion = best[1]
        if discovery and suggestion.kind == "theme":
            suggestion.kind = "discovery"
            suggestion.reason = f"Découverte : {suggestion.article.source.theme.name}, que tu consultes peu"
        shown["theme", suggestion.article.source.theme_id] += 1
        shown["source", suggestion.article.source_id] += 1
        result.append(suggestion)
    return result


def visible_stories():
    """Sujets avec leur nombre de sources, limités aux articles des thématiques suivies."""
    followed = Q(articles__source__theme__followed=True)
    return Story.objects.annotate(
        sources=Count("articles__source", filter=followed, distinct=True),
        items=Count("articles", filter=followed, distinct=True),
        score=Max("articles__analysis__relevance_score", filter=followed),
    ).filter(items__gte=1)


def top_stories(now: datetime, *, theme_id: int | None = None) -> list[Story]:
    """Sujets du moment : les plus repris et les plus frais. Un sujet que tu suis passe devant."""
    stories = visible_stories().filter(updated_at__gte=now - timedelta(days=3), items__gte=2)
    if theme_id:
        stories = stories.filter(pk__in=Article.objects.filter(source__theme=theme_id).values("story"))

    def rank(story: Story) -> float:
        days = (now - story.updated_at).total_seconds() / 86400
        return 1.5 * min(story.sources, 6) + (story.score or 0) - 1.5 * days + (3 if story.followed else 0)

    return sorted(stories, key=rank, reverse=True)[:STORY_LIMIT]
