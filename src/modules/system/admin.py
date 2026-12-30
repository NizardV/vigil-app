from django.contrib import admin
from unfold.admin import ModelAdmin
from unfold.decorators import display

from .models import SentAlert, SiteStatus


@admin.register(SentAlert)
class SentAlertAdmin(ModelAdmin):
    list_display = ("key", "kind", "sent_at")
    list_filter = ("kind",)
    search_fields = ("key",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(SiteStatus)
class SiteStatusAdmin(ModelAdmin):
    list_display = ("name", "project", "etat", "url", "last_error", "last_checked_at", "changed_at")
    list_filter = ("project",)
    list_select_related = ("project",)
    readonly_fields = ("is_up", "consecutive_failures", "last_error", "last_checked_at", "changed_at")

    @display(description="État", label={True: "success", False: "danger"})
    def etat(self, obj: SiteStatus) -> tuple:
        return obj.is_up, "En ligne" if obj.is_up else "Hors ligne"

    def get_fields(self, request, obj=None):
        editable = ("name", "url", "project")
        return (*editable, *self.readonly_fields) if obj else editable

    def save_model(self, request, obj, form, change) -> None:
        # Seuls les champs saisis : l'état est écrit en parallèle par la vérification périodique.
        obj.save(update_fields=form.changed_data) if change else obj.save()
