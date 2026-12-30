"""Serveur de connexion OpenID Connect pour les projets personnels privés (ADR 0008).

django-allauth fournit le protocole ; ce fichier n'en expose que le strict nécessaire :

- code d'autorisation uniquement, avec PKCE (S256) **et** secret d'application ;
- adresse de retour strictement identique à l'une de celles enregistrées ;
- applications créées à la main dans l'admin (Accès › Applications connectées), jamais par inscription automatique ;
- mot de passe et second facteur : ceux de Vigil (`Require2FAMiddleware` protège la page d'autorisation).

Sans clé de signature (`VIGIL_OIDC_PRIVATE_KEY`), toutes ces adresses répondent 404.
"""

import json
import secrets
from collections.abc import Callable
from functools import wraps
from typing import Any
from urllib.parse import urlsplit

from allauth.idp.oidc import views as oidc
from allauth.idp.oidc.adapter import DefaultOIDCAdapter
from allauth.idp.oidc.models import Client, Token
from django.conf import settings
from django.core.exceptions import ValidationError
from django.http import Http404, HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from core import notifications
from core.two_factor import alert

SCOPES = ("openid", "profile")
LOCAL_HOSTS = {"localhost", "127.0.0.1"}


class VigilOIDCAdapter(DefaultOIDCAdapter):
    def generate_client_secret(self) -> str:
        """Sans « $ », « # » ni guillemets : le secret d'allauth serait déformé dans un fichier .env de Compose."""
        return secrets.token_urlsafe(48)

    def populate_server_metadata(self, data: dict[str, Any]) -> None:
        """N'annonce que ce qui est réellement ouvert."""
        data["grant_types_supported"] = [Client.GrantType.AUTHORIZATION_CODE.value]
        data["response_types_supported"] = [Client.ResponseType.CODE.value]
        data.pop("device_authorization_endpoint", None)
        data.pop("end_session_endpoint", None)


# --- Applications ----------------------------------------------------------------------------------------------


def clean_redirect_uris(text: str) -> str:
    """Une adresse de retour par ligne : HTTPS obligatoire, sauf sur la machine locale."""
    uris = [line.strip() for line in text.splitlines() if line.strip()]
    if not uris:
        raise ValidationError("Indique au moins une adresse de retour.")
    for uri in uris:
        try:
            parts = urlsplit(uri)
            host = parts.hostname
        except ValueError:
            host = None
        if not host or "*" in uri or "#" in uri or parts.username or parts.password:
            raise ValidationError(f"Adresse de retour invalide : {uri}")
        if parts.scheme != "https" and not (parts.scheme == "http" and host in LOCAL_HOSTS):
            raise ValidationError(f"HTTPS obligatoire (sauf localhost) : {uri}")
    return "\n".join(uris)


def save_application(client: Client) -> str | None:
    """Enregistre une application avec les seuls droits permis. Retourne son secret à la création, sinon None."""
    client.type = Client.Type.CONFIDENTIAL
    client.set_grant_types([Client.GrantType.AUTHORIZATION_CODE.value])
    client.set_response_types([Client.ResponseType.CODE.value])
    client.set_scopes(list(SCOPES))
    client.set_cors_origins([])
    client.allow_uri_wildcards = False
    client.skip_consent = True  # ce sont nos propres applications, ajoutées à la main : rien à demander à chaque fois
    if not client._state.adding:
        client.save()
        return None
    secret = renew_secret(client)
    alert(
        "🔗 Nouvelle application connectée",
        f"**{notifications.escape(client.name)}** peut maintenant utiliser la connexion Vigil. "
        "Si ce n'est pas toi : supprime-la dans Accès › Applications connectées et change le mot de passe.",
        color=0xF97316,
    )
    return secret


def renew_secret(client: Client) -> str:
    """Nouveau secret (l'ancien cesse aussitôt de fonctionner). Seule son empreinte est conservée."""
    secret = VigilOIDCAdapter().generate_client_secret()
    client.set_secret(secret)
    client.save()
    return secret


def purge_expired_tokens() -> int:
    return Token.objects.expired().delete()[0]


# --- Adresses publiques ----------------------------------------------------------------------------------------


def _enabled(view: Callable[..., HttpResponse]) -> Callable[..., HttpResponse]:
    @wraps(view)
    def wrapper(request: HttpRequest, *args, **kwargs) -> HttpResponse:
        if not settings.IDP_OIDC_PRIVATE_KEY:
            raise Http404
        return view(request, *args, **kwargs)

    return wrapper


def closed(request: HttpRequest) -> HttpResponse:
    """Fonctions d'allauth volontairement fermées (il a besoin que leurs adresses aient un nom)."""
    raise Http404


configuration = _enabled(oidc.configuration)
jwks = _enabled(oidc.jwks)
user_info = csrf_exempt(_enabled(oidc.user_info))
revoke = csrf_exempt(_enabled(oidc.revoke))


def _refuse(request: HttpRequest, reason: str) -> HttpResponse:
    """Refus affiché ici, sans renvoyer vers l'application : son adresse n'est pas encore digne de confiance."""
    return render(request, "core/sso_refused.html", {"reason": reason, "title": "Connexion refusée"}, status=400)


@_enabled
@require_GET
@never_cache
def authorize(request: HttpRequest) -> HttpResponse:
    """Page d'autorisation. allauth fait le reste des vérifications ; celles-ci sont plus strictes que les siennes."""
    params = request.GET
    client = Client.objects.filter(id=params.get("client_id", "")).first()
    if client is None:
        return _refuse(request, "Cette application n'est pas autorisée à utiliser la connexion Vigil.")
    if params.get("redirect_uri") not in client.get_redirect_uris():
        return _refuse(request, "L'adresse de retour ne correspond pas à celle enregistrée pour cette application.")
    if not params.get("code_challenge") or params.get("code_challenge_method") != "S256":
        return _refuse(request, "L'application n'utilise pas PKCE (S256), qui est obligatoire.")
    if "login" in params.get("prompt", "").split():
        return _refuse(request, "Vigil ne sait pas redemander le mot de passe pendant une session (prompt=login).")
    return oidc.authorization(request)


@csrf_exempt
@_enabled
@require_POST
def token(request: HttpRequest) -> HttpResponse:
    if request.POST.get("grant_type") != Client.GrantType.AUTHORIZATION_CODE:
        return JsonResponse({"error": "unsupported_grant_type"}, status=400)
    response = oidc.token(request)
    return _without_refresh_token(response) if response.status_code == 200 else response


def _without_refresh_token(response: HttpResponse) -> HttpResponse:
    """allauth délivre un jeton de renouvellement même à une application qui n'y a pas droit. Il ne servirait à rien
    (ce mode est fermé) : on le retire de la réponse et de la base."""
    data = json.loads(response.content)
    refresh = data.pop("refresh_token", None)
    data.pop("refresh_expires_in", None)
    if refresh:
        Token.objects.by_value(refresh).filter(type=Token.Type.REFRESH_TOKEN).delete()
    response.content = json.dumps(data)
    return response
