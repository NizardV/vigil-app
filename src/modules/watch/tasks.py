"""Tâches de fond du module watch : enveloppes fines autour de `services.py` (ADR 0003). Horaires en UTC."""

from procrastinate import RetryStrategy
from procrastinate.contrib.django import app

from . import services


@app.periodic(cron="*/15 * * * *")  # collecte les sources dont l'intervalle est écoulé (30 min par défaut)
@app.task(
    name="watch.fetch_sources",
    queueing_lock="watch.fetch_sources",
    retry=RetryStrategy(max_attempts=2, wait=300),
)
def fetch_sources(timestamp: int) -> dict:
    """Une source en échec n'est PAS une panne de la tâche : son erreur est visible dans l'admin."""
    return services.run_fetch()


@app.periodic(cron="5,20,35,50 * * * *")  # après chaque collecte, au plus N analyses et dans la limite du budget
@app.task(name="watch.analyze_pending", queueing_lock="watch.analyze_pending")
def analyze_pending(timestamp: int) -> dict:
    result = services.run_analysis()
    if result.get("stopped"):
        # Le service du modèle est en panne (clé, quota, réseau) : sans cette alerte, la veille s'arrêterait en silence.
        raise RuntimeError(f"Analyse interrompue : {result['stopped']}")
    return result


@app.periodic(
    cron="25 5-21 * * *"
)  # en journée : regroupe les articles en sujets, puis prévient sur Discord si l'un le mérite
@app.task(name="watch.update_stories", queueing_lock="watch.update_stories")
def update_stories(timestamp: int) -> dict:
    return services.run_stories()
