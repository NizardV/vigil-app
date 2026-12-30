"""Modèles du socle. `Project` est ici, et non dans un module, parce que plusieurs modules s'y rattachent (ADR 0009)."""

from django.contrib.postgres.fields import ArrayField
from django.db import models


class Project(models.Model):
    """Un projet personnel : le point commun entre des dépôts, des sites surveillés et une connexion.

    Les modules pointent vers lui (clé étrangère) ; `core` ne connaît pas leurs modèles.
    """

    name = models.CharField(verbose_name="nom", max_length=100, unique=True)
    description = models.TextField(verbose_name="description", blank=True)
    sso_client = models.OneToOneField(
        "allauth_idp_oidc.Client",
        verbose_name="application connectée",
        help_text="Si le projet utilise la connexion Vigil (ADR 0008).",
        on_delete=models.SET_NULL,
        related_name="project",
        null=True,
        blank=True,
    )
    technologies = ArrayField(
        models.CharField(max_length=40),
        verbose_name="technologies",
        help_text="Séparées par des virgules. La veille s'en sert pour signaler ce qui concerne ce projet.",
        default=list,
        blank=True,
    )
    created_at = models.DateTimeField(verbose_name="créé le", auto_now_add=True)

    class Meta:
        verbose_name = "projet"
        verbose_name_plural = "projets"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class AIUsage(models.Model):
    """Consommation de l'IA par jour (UTC) : sert au plafond de dépense (`core/ai_budget.py`)."""

    day = models.DateField(verbose_name="jour", unique=True)
    calls = models.PositiveIntegerField(verbose_name="appels", default=0)
    input_tokens = models.PositiveBigIntegerField(verbose_name="jetons lus", default=0)
    output_tokens = models.PositiveBigIntegerField(verbose_name="jetons écrits", default=0)

    class Meta:
        verbose_name = "consommation de l'IA"
        verbose_name_plural = "consommation de l'IA"
        ordering = ["-day"]

    def __str__(self) -> str:
        return f"{self.day:%d/%m/%Y}"


class ServerInventory(models.Model):
    """Paquets installés sur un serveur ({nom: version}), au dernier audit."""

    server = models.CharField(verbose_name="serveur", max_length=200, unique=True)
    packages = models.JSONField(verbose_name="paquets", default=dict)
    collected_at = models.DateTimeField(verbose_name="relevé le")

    class Meta:
        verbose_name = "inventaire de serveur"
        verbose_name_plural = "inventaires de serveurs"

    def __str__(self) -> str:
        return self.server
