"""Adresses du serveur de connexion (ADR 0008).

Les noms `idp:oidc:…` sont ceux qu'allauth attend. Ses propres adresses ne sont pas incluses : elles ouvriraient la
connexion par appareil et la déconnexion à distance, dont Vigil ne se sert pas.
"""

from django.urls import include, path

from core import sso

_oidc = [
    path(".well-known/openid-configuration", sso.configuration, name="configuration"),
    path(".well-known/jwks.json", sso.jwks, name="jwks"),
    path("identity/o/authorize", sso.authorize, name="authorization"),
    path("identity/o/api/token", sso.token, name="token"),
    path("identity/o/api/userinfo", sso.user_info, name="userinfo"),
    path("identity/o/api/revoke", sso.revoke, name="revoke"),
    path("identity/o/logout", sso.closed, name="logout"),
    path("identity/o/device", sso.closed, name="device_authorization"),
    path("identity/o/api/device/code", sso.closed, name="device_code"),
]

app_name = "idp"
urlpatterns = [path("", include((_oidc, "oidc")))]
