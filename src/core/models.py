"""Modèles du socle. `Project` est ici, et non dans un module, parce que plusieurs modules s'y rattachent (ADR 0009)."""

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
    created_at = models.DateTimeField(verbose_name="créé le", auto_now_add=True)

    class Meta:
        verbose_name = "projet"
        verbose_name_plural = "projets"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name
