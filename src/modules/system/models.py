from django.db import models
from django.utils import timezone

from core.models import Project


class SentAlert(models.Model):
    """Problème système déjà signalé : garantit qu'un même problème n'est notifié qu'une fois."""

    key = models.CharField(
        verbose_name="clé", max_length=200, unique=True
    )  # ex. « failed:42 », « overdue:security.audit_github:2026110805 »
    kind = models.CharField(verbose_name="type", max_length=20)
    sent_at = models.DateTimeField(verbose_name="envoyée le", default=timezone.now)

    class Meta:
        verbose_name = "alerte envoyée"
        verbose_name_plural = "alertes envoyées"
        ordering = ["-sent_at"]

    def __str__(self) -> str:
        return self.key


class SiteStatus(models.Model):
    """Site surveillé (géré dans l'admin) et son état. L'état sert à n'alerter qu'aux changements (panne, retour)."""

    name = models.CharField("site", max_length=100, unique=True)
    url = models.URLField("adresse", max_length=300, help_text="Doit répondre 200 (après redirections).")
    project = models.ForeignKey(
        Project, verbose_name="projet", on_delete=models.SET_NULL, related_name="sites", null=True, blank=True
    )
    is_up = models.BooleanField("en ligne", default=True)
    consecutive_failures = models.PositiveSmallIntegerField("échecs d'affilée", default=0)
    last_error = models.CharField("dernière erreur", max_length=300, blank=True)
    last_checked_at = models.DateTimeField("dernière vérification", null=True, blank=True)
    changed_at = models.DateTimeField("depuis", default=timezone.now)  # dernier passage en ligne / hors ligne

    class Meta:
        ordering = ["name"]
        verbose_name = "site surveillé"
        verbose_name_plural = "sites surveillés"

    def __str__(self) -> str:
        return f"{self.name} ({'en ligne' if self.is_up else 'hors ligne'})"
