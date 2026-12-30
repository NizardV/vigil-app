"""Accès à l'API de l'interface : compte de l'admin pour lire, jeton CSRF en plus pour modifier."""

from django.http import HttpRequest
from ninja.errors import HttpError
from ninja.utils import check_csrf


def staff(request: HttpRequest):
    user = request.user
    return user if user.is_authenticated and user.is_staff else None


def staff_write(request: HttpRequest):
    if check_csrf(request):
        raise HttpError(403, "Session expirée : recharge la page.")
    return staff(request)
