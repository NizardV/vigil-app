from django.contrib import admin
from django.db.models import Count
from unfold.admin import ModelAdmin
from unfold.decorators import display

from core.models import Project

from .models import TrackedRepo
from .services import create_projects, repos_to_attach, run_sync

VERDICT_LABELS = {
    TrackedRepo.Verdict.ACTIF: "success",
    TrackedRepo.Verdict.A_RELANCER: "warning",
    TrackedRepo.Verdict.A_ARCHIVER: "",
    TrackedRepo.Verdict.INTROUVABLE: "danger",
}


def to_attach_badge(request) -> str | None:
    """Pastille du menu : nombre de dépôts à rattacher (aucune pastille s'il n'y en a pas)."""
    return str(repos_to_attach().count() or "") or None


@admin.register(Project)
class ProjectAdmin(ModelAdmin):
    list_display = ("name", "depots", "description", "sso_client")
    search_fields = ("name", "description")
    fields = ("name", "description", "technologies", "sso_client")

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(repo_count=Count("repos"))

    @display(description="Dépôts", ordering="repo_count")
    def depots(self, obj: Project) -> int:
        return obj.repo_count


class AttachmentFilter(admin.SimpleListFilter):
    title = "rattachement"
    parameter_name = "rattachement"

    def lookups(self, request, model_admin):
        return [("a_rattacher", "À rattacher")]

    def queryset(self, request, queryset):
        return queryset & repos_to_attach() if self.value() == "a_rattacher" else queryset


@admin.register(TrackedRepo)
class TrackedRepoAdmin(ModelAdmin):
    """Tout vient de GitHub, sauf le rattachement à un projet : seuls ces champs se modifient."""

    list_display = ("full_name", "project", "language", "open_issues", "pushed_at", "verdict", "is_private")
    list_editable = ("project",)
    list_select_related = ("project",)
    list_filter = (AttachmentFilter, "project", "language", "is_private", "is_archived")
    search_fields = ("full_name", "description")
    actions = ["creer_projets", "ecarter", "synchroniser"]
    EDITABLE = ("project", "dismissed", "notion_page_url")

    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in self.model._meta.fields if f.name not in self.EDITABLE]

    def has_add_permission(self, request):
        return False  # les dépôts viennent de la synchronisation

    @display(description="Verdict", label=VERDICT_LABELS)
    def verdict(self, obj: TrackedRepo) -> tuple:
        verdict = TrackedRepo.Verdict(obj.verdict)
        return verdict.value, verdict.label

    @admin.action(description="Créer un projet pour chaque dépôt sélectionné", permissions=["change"])
    def creer_projets(self, request, queryset):
        self.message_user(request, f"{create_projects(queryset)} dépôt(s) rattaché(s) à un projet.")

    @admin.action(description="Ne plus proposer (hors projet)", permissions=["change"])
    def ecarter(self, request, queryset):
        count = queryset.filter(project__isnull=True).update(dismissed=True)
        self.message_user(request, f"{count} dépôt(s) écarté(s).")

    @admin.action(description="Synchroniser avec GitHub")
    def synchroniser(self, request, queryset):
        count = run_sync()
        self.message_user(request, f"{count} repos synchronisés.")
