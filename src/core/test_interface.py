"""Interface et son API : accès réservé, données rassemblées par projet."""

import tempfile
from datetime import timedelta
from pathlib import Path

from django.apps import apps
from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.utils import timezone

from core.models import Project
from core.testing import login_verified

ROUTES = ("/api/overview", "/api/findings", "/api/projects/1")


class AccessTests(TestCase):
    def test_sans_connexion(self):
        for url in ROUTES:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 401)

    def test_mot_de_passe_seul_insuffisant(self):
        self.client.force_login(User.objects.create_superuser("root", password="x" * 16))
        for url in (*ROUTES, "/"):
            with self.subTest(url=url):
                self.assertRedirects(
                    self.client.get(url),
                    f"/admin/2fa/setup/?next={url.replace('/', '%2F')}",
                    fetch_redirect_response=False,
                )

    def test_compte_hors_admin_refuse(self):
        login_verified(self.client, User.objects.create_user("autre", password="x" * 16))
        for url in ROUTES:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 401)
        self.assertEqual(self.client.get("/").status_code, 302)

    def test_documentation_de_l_api_fermee(self):
        login_verified(self.client, User.objects.create_superuser("root", password="x" * 16))
        for url in ("/api/docs", "/api/openapi.json"):
            self.assertEqual(self.client.get(url).status_code, 404)


class PageTests(TestCase):
    def setUp(self):
        login_verified(self.client, User.objects.create_superuser("root", password="x" * 16))

    def test_page_servie_pour_chaque_adresse(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "app.html").write_text("<p>Vigil</p>", encoding="utf-8")
            with override_settings(WEB_ROOT=Path(folder)):
                for url in ("/", "/projets/3", "/securite", "/veille", "/veille/thematiques", "/veille/sujets/3"):
                    with self.subTest(url=url):
                        response = self.client.get(url)
                        self.assertContains(response, "Vigil")
                        self.assertIn("no-store", response["Cache-Control"])

    def test_interface_non_compilee_renvoie_vers_l_admin(self):
        with override_settings(WEB_ROOT=Path("absent")):
            self.assertRedirects(self.client.get("/"), "/admin/", fetch_redirect_response=False)


class DataTests(TestCase):
    """`core` n'importe aucun module (règle 2) : les modèles viennent du registre de Django."""

    def setUp(self):
        login_verified(self.client, User.objects.create_superuser("root", password="x" * 16))
        self.now = timezone.now()
        self.project = Project.objects.create(name="Cyna")
        repo = apps.get_model("projects", "TrackedRepo")
        self.api = repo.objects.create(full_name="NizardV/cyna_api", project=self.project, pushed_at=self.now)
        repo.objects.create(full_name="NizardV/nouveau")
        pull = apps.get_model("projects", "PullRequest")
        for number, days in ((1, 30), (2, 1)):
            pull.objects.create(
                repo=self.api,
                number=number,
                title=f"PR {number}",
                url="https://github.com/x",
                opened_at=self.now - timedelta(days=days),
            )
        self.finding("github", "NizardV/cyna_api", 3)
        self.finding("sonarcloud", "NizardV_cyna_api", 1)
        self.finding("vps", "OVH", 1)
        self.finding("github", "NizardV/cyna_api", 4, status="ignored")

    def finding(self, source, target, severity, status="open"):
        finding = apps.get_model("security", "Finding")
        finding.objects.create(
            fingerprint=str(finding.objects.count()),
            source=source,
            target=target,
            check_name="c",
            severity=severity,
            title="t",
            status=status,
        )

    def site(self, **extra):
        apps.get_model("system", "SiteStatus").objects.create(name="API", url="https://a.example.org", **extra)

    def todo(self):
        return {item["kind"]: item for item in self.client.get("/api/overview").json()["todo"]}

    def test_ligne_du_projet(self):
        data = self.client.get("/api/overview").json()
        (row,) = data["projects"]
        self.assertEqual((row["name"], row["open_prs"], row["findings"], row["findings_high"]), ("Cyna", 2, 2, 1))
        self.assertEqual(data["server_findings"], 1)

    def test_a_traiter(self):
        todo = self.todo()
        self.assertEqual(set(todo), {"security", "pull_requests", "repos"})
        self.assertEqual(todo["security"]["title"], "1 constat de gravité haute")
        self.assertEqual(todo["pull_requests"]["title"], "1 PR ouverte depuis plus de 14 jours")
        self.assertEqual(todo["repos"]["detail"], "nouveau")

    def test_site_en_panne_signale_meme_sans_projet(self):
        self.site(is_up=False, last_error="503")
        self.assertEqual(self.todo()["site"]["title"], "API ne répond plus")

    def test_detail_du_projet(self):
        self.site(project=self.project)
        data = self.client.get(f"/api/projects/{self.project.pk}").json()
        self.assertEqual([p["number"] for p in data["repos"][0]["pulls"]], [1, 2])  # la plus ancienne d'abord
        self.assertEqual(len(data["findings"]), 2)
        self.assertEqual(data["sites"][0]["name"], "API")
        self.assertEqual(self.client.get("/api/projects/999999").status_code, 404)

    def test_constats(self):
        data = self.client.get("/api/findings").json()
        self.assertEqual([f["severity"] for f in data], [3, 1, 1])  # les ignorés sont exclus
        self.assertEqual({f["project"] for f in data}, {"Cyna", None})
