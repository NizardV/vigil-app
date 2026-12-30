"""Paquets installés sur le serveur, relevés par l'audit. Dans `core` : écrits par `security`, lus par la veille."""

from datetime import timedelta

from django.utils import timezone

from .models import ServerInventory

MAX_AGE = timedelta(days=3)  # au-delà, le relevé ne prouve plus rien


def save_packages(server: str, packages: dict[str, str]) -> None:
    ServerInventory.objects.update_or_create(
        server=server, defaults={"packages": packages, "collected_at": timezone.now()}
    )


def lookup(names: list[str]) -> dict[str, str] | None:
    """{paquet: version} parmi `names`, ou None si aucun relevé récent : on ne sait pas, ce n'est pas « absent »."""
    inventories = ServerInventory.objects.filter(collected_at__gte=timezone.now() - MAX_AGE)
    packages = {name: version for inventory in inventories for name, version in inventory.packages.items()}
    if not packages:
        return None
    return {name: packages[name] for name in names if name in packages}
