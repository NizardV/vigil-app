"""Projets : rattachement des dépôts, renommages et disparitions vus par la synchronisation."""

from importlib import import_module

from django.apps import apps
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.models import Project
from core.testing import login_verified

from .admin import to_attach_badge
from .models import TrackedRepo
from .services import MISSING_GRACE, create_projects, repos_to_attach, sync_repos


def raw(number: int, name: str, **extra) -> dict:
    return {
        "id": number,
        "full_name": f"NizardV/{name}",
        "private": False,
        "archived": False,
        "open_issues_count": 0,
        "pushed_at": "2026-12-01T10:00:00Z",
    } | extra


def names(queryset) -> set[str]:
    return {repo.full_name.split("/")[-1] for repo in queryset}


class SyncTests(TestCase):
    def test_depot_renomme_garde_son_projet(self):
        sync_repos([raw(1, "avant")])
        project = Project.objects.create(name="P")
        TrackedRepo.objects.update(project=project)
        sync_repos([raw(1, "apres")])
        repo = TrackedRepo.objects.get()
        self.assertEqual((repo.full_name, repo.project), ("NizardV/apres", project))

    def test_ligne_sans_identifiant_retrouvee_par_son_nom(self):
        """Première synchro après la migration : les lignes existantes n'ont pas encore d'identifiant GitHub."""
        project = Project.objects.create(name="P")
        TrackedRepo.objects.create(full_name="NizardV/demo", project=project)
        sync_repos([raw(1, "demo")])
        repo = TrackedRepo.objects.get()
        self.assertEqual((repo.github_id, repo.project), (1, project))

    def test_renommage_vers_le_nom_d_un_depot_supprime(self):
        sync_repos([raw(1, "a"), raw(2, "b")])
        sync_repos([raw(1, "b")])
        self.assertEqual(TrackedRepo.objects.get().github_id, 1)

    def test_depot_disparu_marque_puis_retire_apres_le_delai(self):
        sync_repos([raw(1, "reste"), raw(2, "disparu")])
        sync_repos([raw(1, "reste")])
        gone = TrackedRepo.objects.get(github_id=2)
        self.assertIsNotNone(gone.missing_since)
        self.assertEqual(gone.verdict, TrackedRepo.Verdict.INTROUVABLE)
        TrackedRepo.objects.filter(pk=gone.pk).update(missing_since=timezone.now() - MISSING_GRACE)
        sync_repos([raw(1, "reste")])
        self.assertEqual(names(TrackedRepo.objects.all()), {"reste"})

    def test_ligne_fantome_sans_identifiant_marquee(self):
        TrackedRepo.objects.create(full_name="NizardV/fantome")
        sync_repos([raw(1, "reste")])
        self.assertIsNotNone(TrackedRepo.objects.get(full_name="NizardV/fantome").missing_since)

    def test_depot_revenu_n_est_plus_marque(self):
        sync_repos([raw(1, "a"), raw(2, "b")])
        sync_repos([raw(1, "a")])
        sync_repos([raw(1, "a"), raw(2, "b")])
        self.assertFalse(TrackedRepo.objects.filter(missing_since__isnull=False).exists())

    def test_reponse_vide_ne_touche_a_rien(self):
        sync_repos([raw(1, "a")])
        self.assertEqual(sync_repos([]), 0)
        self.assertIsNone(TrackedRepo.objects.get().missing_since)


class AttachTests(TestCase):
    def setUp(self):
        sync_repos([raw(1, "nouveau", description="Un dépôt"), raw(2, "archive", archived=True), raw(3, "ecarte")])
        TrackedRepo.objects.filter(github_id=3).update(dismissed=True)

    def test_seuls_les_depots_utiles_sont_proposes(self):
        self.assertEqual(names(repos_to_attach()), {"nouveau"})
        self.assertEqual(to_attach_badge(None), "1")

    def test_creer_un_projet_depuis_un_depot(self):
        self.assertEqual(create_projects(TrackedRepo.objects.filter(github_id=1)), 1)
        project = Project.objects.get()
        self.assertEqual((project.name, project.description), ("nouveau", "Un dépôt"))
        self.assertEqual(create_projects(TrackedRepo.objects.filter(github_id=1)), 0)  # déjà rattaché
        self.assertIsNone(to_attach_badge(None))

    def test_supprimer_un_projet_garde_les_depots(self):
        create_projects(TrackedRepo.objects.filter(github_id=1))
        Project.objects.all().delete()
        self.assertEqual(TrackedRepo.objects.count(), 3)


class AdminTests(TestCase):
    def setUp(self):
        login_verified(self.client, User.objects.create_superuser("root", "root@example.com", "x" * 16))
        sync_repos([raw(1, "un"), raw(2, "deux", archived=True)])
        self.url = reverse("admin:projects_trackedrepo_changelist")

    def action(self, name):
        pks = list(TrackedRepo.objects.values_list("pk", flat=True))
        return self.client.post(self.url, {"action": name, "_selected_action": pks}, follow=True)

    def test_filtre_a_rattacher(self):
        response = self.client.get(self.url, {"rattachement": "a_rattacher"})
        self.assertEqual(names(response.context["cl"].queryset), {"un"})

    def test_action_creer_des_projets(self):
        self.assertContains(self.action("creer_projets"), "2 dépôt(s) rattaché(s)")
        self.assertEqual(Project.objects.count(), 2)

    def test_action_ne_plus_proposer(self):
        self.assertContains(self.action("ecarter"), "2 dépôt(s) écarté(s)")
        self.assertFalse(repos_to_attach().exists())

    def test_pages_de_modification(self):
        create_projects(TrackedRepo.objects.all())
        for obj in (Project.objects.first(), TrackedRepo.objects.first()):
            url = reverse(f"admin:{obj._meta.app_label}_{obj._meta.model_name}_change", args=[obj.pk])
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)


class InitialProjectsMigrationTests(TestCase):
    group_repos = staticmethod(import_module("modules.projects.migrations.0005_projets_initiaux").group_repos)

    def test_base_neuve_inchangee(self):
        self.group_repos(apps, None)
        self.assertFalse(Project.objects.exists())

    def test_depots_existants_regroupes(self):
        sync_repos([raw(1, "cyna-api"), raw(2, "cyna-web"), raw(3, "autre")])
        self.group_repos(apps, None)
        self.assertEqual(names(Project.objects.get().repos.all()), {"cyna-api", "cyna-web"})
