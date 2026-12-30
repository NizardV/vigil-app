"""Disponibilité des sites hébergés à côté de Vigil (Cyna, portfolio…) : alerte #système en cas de panne.

Complète le signal de vie externe (`VIGIL_HEARTBEAT_URL`) : celui-ci voit le VPS ou Vigil s'arrêter ; ce contrôle voit
une **application** en panne sur un VPS qui tourne (ex. base de données arrêtée, du 2026-11-08 au 2026-11-10).
Une alerte après `FAILURES_BEFORE_ALERT` échecs d'affilée (un raté isolé n'alerte pas), puis une au retour.
"""

import urllib.parse
from collections.abc import Callable
from datetime import datetime
from typing import Any

from django.utils import timezone

from core import netfetch, notifications
from core.models import Project

from .models import SiteStatus

CHANNEL = "system"
FAILURES_BEFORE_ALERT = 2
TIMEOUT = 10.0
RED, GREEN = 0xB91C1C, 0x16A34A

Fetcher = Callable[..., bytes]
Sender = Callable[[str, dict[str, Any]], None]


def _probe(url: str, fetch: Fetcher) -> str:
    """Chaîne vide si le site répond 200 (après redirections), sinon la raison."""
    try:
        fetch(url, timeout=TIMEOUT, max_bytes=500_000)
    except netfetch.FetchError as exc:
        return str(exc)[:300]
    except (OSError, ValueError) as exc:  # réseau, TLS, DNS
        return f"{type(exc).__name__}: {exc}"[:300]
    return ""


def _duration(since: datetime, now: datetime) -> str:
    minutes = int((now - since).total_seconds() // 60)
    return f"{minutes} min" if minutes < 120 else f"{minutes // 60} h {minutes % 60:02d}"


def _alert(send: Sender, title: str, description: str, color: int) -> bool:
    url = notifications.webhook_url(CHANNEL)
    if not url:
        return False
    payload = {"embeds": [{"title": title, "description": description, "color": color, "footer": {"text": "Vigil"}}]}
    try:
        send(url, payload)
    except notifications.NotificationError:
        return False
    return True


def sites_down() -> list[SiteStatus]:
    return list(SiteStatus.objects.filter(is_up=False))


class SiteError(Exception):
    """Demande refusée. Le message est destiné à l'écran."""


def add_site(url: str, name: str = "", project: Project | None = None, *, fetch: Fetcher | None = None) -> SiteStatus:
    """Ajoute un site à surveiller. Il doit déjà répondre : une faute de frappe déclencherait une fausse alerte."""
    url = url.replace("\x00", "").strip()
    if url and "://" not in url:
        url = f"https://{url}"
    try:
        host = urllib.parse.urlsplit(url).hostname
    except ValueError:
        host = None
    if not host or "." not in host or len(url) > 300:
        raise SiteError("Cette adresse n'est pas valide.")
    name = " ".join(name.replace("\x00", "").split()) or host[:100]
    if len(name) > 100:
        raise SiteError("Le nom doit faire 100 caractères au plus.")
    if SiteStatus.objects.filter(url__in={url, url.rstrip("/"), url.rstrip("/") + "/"}).exists():
        raise SiteError("Ce site est déjà surveillé.")
    if SiteStatus.objects.filter(name__iexact=name).exists():
        raise SiteError(f"Un site surveillé s'appelle déjà « {name} » : choisis un autre nom.")
    if error := _probe(url, fetch or netfetch.fetch_public):
        raise SiteError(f"Ce site ne répond pas correctement : {error}")
    return SiteStatus.objects.create(name=name, url=url, project=project, last_checked_at=timezone.now())


def remove_site(site_id: int) -> None:
    SiteStatus.objects.filter(pk=site_id).delete()


def _save_state(status: SiteStatus) -> None:
    """N'écrit que l'état : le site a pu être modifié ou supprimé dans l'admin pendant la vérification."""
    fields = ("is_up", "consecutive_failures", "last_error", "last_checked_at", "changed_at")
    SiteStatus.objects.filter(pk=status.pk).update(**{field: getattr(status, field) for field in fields})


def check_sites(*, fetch: Fetcher | None = None, send: Sender | None = None, now: datetime | None = None) -> dict:
    """Vérifie chaque site enregistré et alerte aux changements d'état. Une alerte non envoyée n'est pas marquée :
    elle sera retentée au passage suivant."""
    fetch = fetch or netfetch.fetch_public  # résolus à l'appel (remplaçables par mock.patch)
    send = send or notifications.send_discord
    now = now or timezone.now()
    result = {"checked": 0, "down": [], "alerted": []}
    for status in list(SiteStatus.objects.all()):
        name, url = status.name, status.url
        status.last_checked_at = now
        error = _probe(url, fetch)
        result["checked"] += 1
        if error:
            result["down"].append(name)
            status.consecutive_failures += 1
            status.last_error = error
            if status.is_up and status.consecutive_failures >= FAILURES_BEFORE_ALERT:
                if _alert(
                    send,
                    f"🔴 {name} ne répond plus",
                    f"{url}\n{notifications.escape(error)}\n({status.consecutive_failures} échecs d'affilée)",
                    RED,
                ):
                    status.is_up, status.changed_at = False, now
                    result["alerted"].append(name)
        else:
            if not status.is_up:
                if _alert(
                    send,
                    f"🟢 {name} répond de nouveau",
                    f"{url}\nPanne de {_duration(status.changed_at, now)}.",
                    GREEN,
                ):
                    status.is_up, status.changed_at = True, now
                    result["alerted"].append(name)
                else:
                    _save_state(status)
                    continue  # retour non signalé : on garde « hors ligne » pour le signaler au prochain passage
            status.consecutive_failures, status.last_error = 0, ""
        _save_state(status)
    return result
