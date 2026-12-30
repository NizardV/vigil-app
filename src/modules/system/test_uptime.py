"""Disponibilité des sites surveillés : alerte après deux échecs d'affilée, puis au retour."""

from datetime import timedelta
from importlib import import_module
from io import StringIO
from unittest import mock

from django.apps import apps
from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from core.netfetch import FetchError
from core.testing import login_verified

from .models import SiteStatus
from .uptime import check_sites

WEBHOOKS = {"system": "https://discord.com/api/webhooks/1/secret"}


def up(url, **kwargs):
    return b"Healthy"


def down(url, **kwargs):
    raise FetchError("le serveur a répondu 503")


@override_settings(DISCORD_WEBHOOKS=WEBHOOKS)
class UptimeTests(TestCase):
    def setUp(self):
        self.send = mock.Mock()
        SiteStatus.objects.create(name="Cyna (API)", url="https://api.example.org/health")

    def run_check(self, fetch, now=None):
        return check_sites(fetch=fetch, send=self.send, now=now)

    def test_site_en_ligne_sans_alerte(self):
        result = self.run_check(up)
        self.assertEqual((result["checked"], result["down"]), (1, []))
        self.assertTrue(SiteStatus.objects.get().is_up)
        self.send.assert_not_called()

    def test_un_echec_isole_n_alerte_pas(self):
        self.run_check(down)
        self.send.assert_not_called()
        self.assertTrue(SiteStatus.objects.get().is_up)

    def test_deux_echecs_alertent_une_seule_fois(self):
        for _ in range(4):
            self.run_check(down)
        self.send.assert_called_once()
        embed = self.send.call_args.args[1]["embeds"][0]
        self.assertIn("ne répond plus", embed["title"])
        self.assertIn("503", embed["description"])
        self.assertFalse(SiteStatus.objects.get().is_up)

    def test_retour_signale_avec_la_duree(self):
        start = timezone.now()
        self.run_check(down, now=start)
        self.run_check(down, now=start)
        self.run_check(up, now=start + timedelta(minutes=45))
        embed = self.send.call_args.args[1]["embeds"][0]
        self.assertIn("répond de nouveau", embed["title"])
        self.assertIn("45 min", embed["description"])
        status = SiteStatus.objects.get()
        self.assertEqual((status.is_up, status.consecutive_failures), (True, 0))

    def test_alerte_non_envoyee_retentee_au_passage_suivant(self):
        from core.notifications import NotificationError

        self.send.side_effect = NotificationError("Discord indisponible")
        self.run_check(down)
        self.run_check(down)
        self.assertTrue(SiteStatus.objects.get().is_up)  # rien n'est marqué
        self.send.side_effect = None
        self.run_check(down)
        self.assertFalse(SiteStatus.objects.get().is_up)

    def test_erreur_reseau_comptee_comme_panne(self):
        def refused(url, **kwargs):
            raise ConnectionRefusedError("refusé")

        self.run_check(refused)
        self.assertIn("ConnectionRefusedError", SiteStatus.objects.get().last_error)

    @override_settings(DISCORD_WEBHOOKS={})
    def test_sans_webhook_rien_n_est_marque(self):
        self.run_check(down)
        self.run_check(down)
        self.assertTrue(SiteStatus.objects.get().is_up)

    def test_aucun_site(self):
        SiteStatus.objects.all().delete()
        self.assertEqual(self.run_check(up)["checked"], 0)

    def test_modification_pendant_la_verification_conservee(self):
        def edited_meanwhile(url, **kwargs):
            SiteStatus.objects.update(url="https://nouvelle.example.org")
            return b"ok"

        self.run_check(edited_meanwhile)
        self.assertEqual(SiteStatus.objects.get().url, "https://nouvelle.example.org")

    def test_suppression_pendant_la_verification(self):
        def deleted_meanwhile(url, **kwargs):
            SiteStatus.objects.all().delete()
            return b"ok"

        self.run_check(deleted_meanwhile)
        self.assertFalse(SiteStatus.objects.exists())  # la vérification ne recrée pas le site

    def test_ajout_et_modification_dans_l_admin(self):
        login_verified(self.client, User.objects.create_superuser("root", "root@example.com", "x" * 16))
        data = {"name": "Nouveau", "url": "https://nouveau.example.org", "project": ""}
        self.client.post(reverse("admin:system_sitestatus_add"), data)
        site = SiteStatus.objects.get(name="Nouveau")
        edit = reverse("admin:system_sitestatus_change", args=[site.pk])
        self.assertEqual(self.client.get(edit).status_code, 200)
        self.client.post(edit, data | {"url": "https://autre.example.org"})
        site.refresh_from_db()
        self.assertEqual(site.url, "https://autre.example.org")

    def test_migration_rattache_et_complete_les_sites(self):
        link_sites = import_module("modules.system.migrations.0005_sites_initiaux").link_sites
        link_sites(apps, None)
        self.assertEqual(SiteStatus.objects.count(), 5)
        site = SiteStatus.objects.get(name="Cyna (API)")
        self.assertEqual((site.project.name, site.url), ("Cyna", "https://api.example.org/health"))  # adresse gardée
        SiteStatus.objects.all().delete()
        link_sites(apps, None)
        self.assertFalse(SiteStatus.objects.exists())  # base neuve : rien n'est ajouté

    def test_commande(self):
        out = StringIO()
        with mock.patch("core.netfetch.fetch_public", up):
            call_command("check_sites", stdout=out)
        self.assertIn("1 site(s) vérifié(s)", out.getvalue())

    def test_tache_enregistree(self):
        from procrastinate.contrib.django import app

        app.perform_import_paths()
        self.assertIn("system.uptime_check", app.tasks)
