from django.contrib import admin
from django.urls import include, path

from config.api import api
from config.views import web_app
from core import two_factor
from core.views import health

urlpatterns = [
    # Interface (web/) : même page pour chaque adresse, le routage se fait dans le navigateur.
    path("", web_app, name="home"),
    path("projets/<int:project_id>", web_app),
    path("securite", web_app),
    path("veille", web_app),
    path("veille/thematiques", web_app),
    path("veille/sujets/<int:story_id>", web_app),
    path("api/", api.urls),
    # Second facteur (ADR 0007) : avant admin/ pour ne pas être capturé par l'admin.
    path("admin/2fa/", two_factor.verify, name="two_factor_verify"),
    path("admin/2fa/setup/", two_factor.setup, name="two_factor_setup"),
    path("admin/2fa/passkeys/", two_factor.passkeys, name="two_factor_passkeys"),
    # API des passkeys (django-otp-webauthn) : l'enregistrement exige une session déjà validée par la 2FA.
    path("webauthn/", include("django_otp_webauthn.urls", namespace="otp_webauthn")),
    path("admin/", admin.site.urls),
    path("", include("core.sso_urls")),  # connexion des projets personnels (ADR 0008)
    path("health/", health, name="health"),
    path("projects/", include("modules.projects.urls")),
    path("watch/", include("modules.watch.urls")),
]
