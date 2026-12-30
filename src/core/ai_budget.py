"""Plafond de dépense de l'IA : chaque appel est compté, et plus aucun ne part une fois le budget du jour atteint."""

from django.conf import settings
from django.db.models import F
from django.utils import timezone

from .llm import LLMBudgetError
from .models import AIUsage


def spent_today() -> float:
    """Dépense du jour (UTC) en dollars, au tarif des réglages."""
    usage = AIUsage.objects.filter(day=timezone.now().date()).first()
    if usage is None:
        return 0.0
    return (usage.input_tokens * settings.AI_INPUT_PRICE + usage.output_tokens * settings.AI_OUTPUT_PRICE) / 1_000_000


def check() -> None:
    if spent_today() >= settings.AI_DAILY_BUDGET:
        raise LLMBudgetError("budget IA du jour atteint")


def record(input_tokens: int, output_tokens: int) -> None:
    usage, _ = AIUsage.objects.get_or_create(day=timezone.now().date())
    AIUsage.objects.filter(pk=usage.pk).update(
        calls=F("calls") + 1,
        input_tokens=F("input_tokens") + input_tokens,
        output_tokens=F("output_tokens") + output_tokens,
    )
