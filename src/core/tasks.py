"""Tâches de fond du socle."""

from procrastinate.contrib.django import app

from core import sso


@app.periodic(cron="50 3 * * *")
@app.task(name="core.purge_sso_tokens", queueing_lock="core.purge_sso_tokens")
def purge_sso_tokens(timestamp: int) -> dict:
    """Supprime les codes et jetons de connexion expirés (ADR 0008)."""
    return {"deleted": sso.purge_expired_tokens()}
