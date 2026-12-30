"""Discord prévient, Vigil raconte : un message court avec un lien, quand un sujet mérite le détour.

Au plus `MAX_PER_DAY` messages par jour et jamais la nuit. Seule exception : une faille dans un paquet installé sur le
serveur, signalée tout de suite.
"""

from collections.abc import Callable
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings

from core import inventory
from core.discord_interactions import send_bot_message
from core.notifications import escape, send_discord, webhook_url

from .models import Article, Story, Theme
from .suggestions import visible_stories

PARIS = ZoneInfo("Europe/Paris")
MAX_PER_DAY = 2
MIN_SOURCES = 3
HOURS = range(8, 22)
RECENT = timedelta(days=1)
AGAIN = timedelta(hours=12)  # délai avant de reparler d'un sujet suivi
BUTTON_LINK = {"type": 2, "style": 5}


def story_packages(story: Story) -> list[str]:
    """Paquets Linux touchés d'après les articles du sujet."""
    lists = story.articles.values_list("analysis__linux_packages", flat=True)
    return list(dict.fromkeys(name for names in lists for name in names or []))


def _installed(story: Story) -> list[str]:
    return list(inventory.lookup(story_packages(story)) or {})


def pick(now: datetime) -> list[tuple[Story, list[str]]]:
    """Sujets à signaler maintenant, avec les paquets touchés qui sont installés sur le serveur."""
    local = now.astimezone(PARIS)
    midnight = local.replace(hour=0, minute=0, second=0, microsecond=0)
    left = MAX_PER_DAY - Story.objects.filter(notified_at__gte=midnight).count()
    recent = visible_stories().filter(updated_at__gte=now - RECENT).order_by("-sources", "-score")
    urgent, normal = [], []
    for story in recent:
        if story.notified_at is None and (installed := _installed(story)):
            urgent.append((story, installed))
        elif story.notified_at is None and story.sources >= MIN_SOURCES:
            normal.append((story, []))
        elif story.followed and story.notified_at and story.notified_at < min(story.updated_at, now - AGAIN):
            normal.append((story, []))
    allowed = max(0, left - len(urgent)) if local.hour in HOURS else 0
    return urgent + normal[:allowed]


def message(story: Story, installed: list[str]) -> dict:
    text = f"**{escape(story.title, 200)}**\n{escape(story.summary, 300)}"
    if installed:
        text += f"\nInstallé sur ton serveur : {escape(', '.join(installed), 200)}. À vérifier."
    url = f"{settings.VIGIL_URL}/veille/sujets/{story.pk}"
    return {"content": text, "url": url}


def _deliver(story: Story, body: dict, send_bot: Callable, send_webhook: Callable) -> bool:
    """Envoie dans le salon d'une thématique du sujet, sinon dans le premier salon configuré."""
    own = Article.objects.filter(story=story).values("source__theme")
    themes = [*Theme.objects.filter(pk__in=own), *Theme.objects.exclude(pk__in=own)]
    link = body["url"]
    for theme in themes:
        if theme.discord_channel_id and settings.DISCORD_BOT_TOKEN:
            button = {**BUTTON_LINK, "label": "Voir dans Vigil", "url": link}
            payload = {"content": body["content"], "components": [{"type": 1, "components": [button]}]}
            send_bot(theme.discord_channel_id, payload, settings.DISCORD_BOT_TOKEN)
            return True
        if webhook := webhook_url(f"watch-{theme.slug}"):
            send_webhook(webhook, {"content": f"{body['content']}\n{link}"})
            return True
    return False


def notify(now: datetime, *, send_bot: Callable | None = None, send_webhook: Callable | None = None) -> int:
    """Envoie les notifications dues et renvoie leur nombre. Une erreur d'envoi remonte : rien n'est alors marqué."""
    sent = 0
    for story, installed in pick(now):
        if not _deliver(story, message(story, installed), send_bot or send_bot_message, send_webhook or send_discord):
            break  # aucun salon configuré
        Story.objects.filter(pk=story.pk).update(notified_at=now)
        sent += 1
    return sent
