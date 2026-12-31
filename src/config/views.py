"""Page de l'interface : réservée aux comptes de l'admin (la 2FA est imposée par `Require2FAMiddleware`)."""

from django.conf import settings
from django.contrib.admin.views.decorators import staff_member_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_safe


@never_cache  # la page cite les fichiers compilés du moment : elle doit suivre chaque déploiement
@staff_member_required
@ensure_csrf_cookie  # l'interface relit ce cookie pour signer ses modifications
@require_safe
def web_app(request: HttpRequest, **_params: int) -> HttpResponse:
    page = settings.WEB_ROOT / "app.html"
    if not page.is_file():
        return redirect("admin:index")
    return HttpResponse(page.read_bytes())
