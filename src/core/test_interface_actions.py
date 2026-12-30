"""Actions directes de l'interface : ajouter un projet, surveiller un site, ignorer une alerte."""

import json
from unittest import mock

from django.apps import apps
from django.contrib.auth.models import User
from django.test import Client, TestCase

from core.models import Project
from core.netfetch import FetchError
from core.testing import login_verified


class ActionTests(TestCase):
    def setUp(self):
        login_verified(self.client, User.objects.create_superuser("root", password="x" * 16))
        self.Repo, self.Site, self.Finding = (
            apps.get_model(*m) for m in (("projects", "TrackedRepo"), ("system", "SiteStatus"), ("security", "Finding"))
        )
        self.finding = self.Finding.objects.create(
            fingerprint="1", source="vps", target="OVH", check_name="c", severity=2, title="t"
        )

    def send(self, path, data=None, method="post", client=None):
        call = getattr(client or self.client, method)
        return call(f"/api{path}", json.dumps(data or {}), content_type="application/json")

    def test_acces_reserve_et_jeton_csrf(self):
        site = self.Site.objects.create(name="S", url="https://s.example.org")
        strict = Client(enforce_csrf_checks=True)
        strict.cookies = self.client.cookies
        other = Client()
        login_verified(other, User.objects.create_user("autre", password="x" * 16))
        routes = (
            ("/projects", {"name": "Nouveau"}, "post"),
            ("/sites", {"url": "https://a.example.org"}, "post"),
            (f"/sites/{site.pk}", {}, "delete"),
            (f"/findings/{self.finding.pk}", {"ignored": True}, "post"),
        )
        for path, data, method in routes:
            for client, status in ((Client(), 401), (other, 401), (strict, 403)):
                with self.subTest(path=path, status=status):
                    self.assertEqual(self.send(path, data, method, client).status_code, status)
        self.finding.refresh_from_db()
        self.assertEqual((self.finding.status, self.Site.objects.count()), ("open", 1))
        self.assertFalse(Project.objects.exists())

    def test_ajouter_un_projet(self):
        repo = self.Repo.objects.create(full_name="NizardV/outil", language="Go")
        self.assertEqual(self.client.get("/api/overview").json()["loose_repos"], [{"id": repo.pk, "name": "outil"}])
        response = self.send("/projects", {"name": "  Mon   outil ", "repos": [repo.pk]})
        project = Project.objects.get(pk=response.json()["id"])
        self.assertEqual((project.name, project.technologies), ("Mon outil", ["Go"]))
        self.assertEqual(list(project.repos.all()), [repo])
        self.assertEqual(self.client.get("/api/overview").json()["loose_repos"], [])

    def test_projet_refuse_sans_rien_creer(self):
        taken = self.Repo.objects.create(full_name="NizardV/pris", project=Project.objects.create(name="Cyna"))
        for data in (
            {"name": " x "},
            {"name": "y" * 101},
            {"name": "CYNA"},
            {"name": "Autre", "repos": [taken.pk]},
            {"name": "Autre", "repos": [999999]},
        ):
            with self.subTest(data=data):
                self.assertEqual(self.send("/projects", data).status_code, 400)
        self.assertEqual(Project.objects.count(), 1)

    def test_technologies_saisies(self):
        self.send("/projects", {"name": "Site", "technologies": [" Django ", "", "Django", "Svelte"]})
        self.assertEqual(Project.objects.get().technologies, ["Django", "Svelte"])

    def test_surveiller_puis_arreter(self):
        project = Project.objects.create(name="Cyna")
        with mock.patch("core.netfetch.fetch_public", return_value=b"ok") as fetch:
            site = self.send("/sites", {"url": "a.example.org/", "project_id": project.pk}).json()
            fetch.assert_called_once()
            self.assertEqual((site["name"], site["url"]), ("a.example.org", "https://a.example.org/"))
            again = self.send("/sites", {"url": "https://a.example.org", "name": "Autre"})
            self.assertIn("déjà surveillé", again.json()["detail"])
            same_name = self.send("/sites", {"url": "https://b.example.org", "name": "A.example.org"})
            self.assertEqual(same_name.status_code, 400)
        self.assertEqual(len(self.client.get(f"/api/projects/{project.pk}").json()["sites"]), 1)
        self.assertEqual(self.send(f"/sites/{site['id']}", method="delete").status_code, 204)
        self.assertFalse(self.Site.objects.exists())

    def test_site_refuse(self):
        for url in ("", "x", "https://", "http://[", "https://" + "a" * 300 + ".fr", "http://127.0.0.1/", "ftp://a.fr"):
            with self.subTest(url=url):
                self.assertEqual(self.send("/sites", {"url": url}).status_code, 400)
        with mock.patch("core.netfetch.fetch_public", side_effect=FetchError("le serveur a répondu 503")):
            self.assertIn("503", self.send("/sites", {"url": "https://a.example.org"}).json()["detail"])
        self.assertEqual(self.send("/sites", {"url": "https://a.fr", "project_id": 999999}).status_code, 404)
        self.assertFalse(self.Site.objects.exists())

    def test_ignorer_puis_remettre(self):
        path = f"/findings/{self.finding.pk}"
        self.assertEqual(self.send(path, {"ignored": True, "note": " voulu "}).status_code, 204)
        self.assertEqual(self.client.get("/api/findings").json(), [])
        self.assertEqual([f["note"] for f in self.client.get("/api/findings?ignored=true").json()], ["voulu"])
        self.assertEqual(self.client.get("/api/overview").json()["server_findings"], 0)
        self.send(path, {"ignored": False})
        self.assertEqual(len(self.client.get("/api/findings").json()), 1)

    def test_alerte_deja_resolue_non_modifiee(self):
        self.Finding.objects.update(status="resolved")
        self.assertEqual(self.send(f"/findings/{self.finding.pk}", {"ignored": True}).status_code, 404)
        self.assertEqual(self.Finding.objects.get().status, "resolved")
