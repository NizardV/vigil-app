"""Comptes, passkeys et applications connectées, réenregistrés avec le thème unfold (ADR 0006)."""

from allauth.account.models import EmailAddress
from allauth.idp.oidc.models import Client, Token
from django import forms
from django.contrib import admin, messages
from django.contrib.auth.admin import GroupAdmin as BaseGroupAdmin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import Group, User
from django.utils.html import format_html
from django_otp_webauthn.admin import WebAuthnCredentialAdmin
from django_otp_webauthn.models import WebAuthnCredential
from unfold.admin import ModelAdmin
from unfold.forms import AdminPasswordChangeForm, UserChangeForm, UserCreationForm
from unfold.widgets import UnfoldAdminTextareaWidget, UnfoldAdminTextInputWidget

from core import sso

admin.site.unregister(User)
admin.site.unregister(Group)
# Tables d'allauth : adresses e-mail inutilisées ; jetons sans intérêt à consulter (seule leur empreinte est gardée).
admin.site.unregister(EmailAddress)
admin.site.unregister(Token)
admin.site.unregister(Client)


@admin.register(User)
class UserAdmin(BaseUserAdmin, ModelAdmin):
    form = UserChangeForm
    add_form = UserCreationForm
    change_password_form = AdminPasswordChangeForm


@admin.register(Group)
class GroupAdmin(BaseGroupAdmin, ModelAdmin):
    pass


@admin.register(WebAuthnCredential)
class PasskeyAdmin(WebAuthnCredentialAdmin, ModelAdmin):
    """Passkeys (ADR 0007) : consultation et suppression. L'ajout se fait depuis la page « Passkeys » (WebAuthn)."""

    def has_add_permission(self, request):
        return False


class ApplicationForm(forms.ModelForm):
    class Meta:
        model = Client
        fields = ("name", "redirect_uris")
        labels = {"name": "Nom", "redirect_uris": "Adresses de retour"}
        help_texts = {
            "redirect_uris": "Une par ligne, exactement comme l'application l'envoie. "
            "Projet .NET : https://mon-projet.nizard.dev/signin-oidc",
        }
        widgets = {"name": UnfoldAdminTextInputWidget, "redirect_uris": UnfoldAdminTextareaWidget}

    def clean_redirect_uris(self) -> str:
        return sso.clean_redirect_uris(self.cleaned_data["redirect_uris"])


@admin.register(Client)
class ApplicationAdmin(ModelAdmin):
    """Applications qui utilisent la connexion Vigil (ADR 0008). Le secret n'est affiché qu'une fois."""

    form = ApplicationForm
    list_display = ("name", "id", "created_at")
    search_fields = ("name", "id")
    readonly_fields = ("id", "created_at")
    actions = ["renew_secret"]

    def get_fields(self, request, obj=None):
        # À la création, l'identifiant affiché ne serait pas celui enregistré : il n'est montré qu'ensuite.
        return ("name", "redirect_uris", "id", "created_at") if obj else ("name", "redirect_uris")

    def save_model(self, request, obj, form, change) -> None:
        secret = sso.save_application(obj)
        if secret:
            self._show_secret(request, obj, secret)

    @admin.action(description="Renouveler le secret (l'ancien cesse de fonctionner)", permissions=["change"])
    def renew_secret(self, request, queryset) -> None:
        for client in queryset:
            self._show_secret(request, client, sso.renew_secret(client))

    def _show_secret(self, request, client: Client, secret: str) -> None:
        text = "Secret de {}, affiché une seule fois : <code>{}</code>"
        self.message_user(request, format_html(text, client.name, secret), level=messages.WARNING)
