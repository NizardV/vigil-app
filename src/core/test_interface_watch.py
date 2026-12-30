"""API de la page Veille : accès, jeton CSRF, contenu et modifications."""

import json

from django.apps import apps
from django.contrib.auth.models import User
from django.test import Client, TestCase

from core.testing import login_verified


class WatchApiTests(TestCase):
    def setUp(self):
        login_verified(self.client, User.objects.create_superuser("root", password="x" * 16))
        self.Theme, self.Source, self.Article, self.Analysis, self.Story = (
            apps.get_model("watch", n) for n in ("Theme", "Source", "Article", "Analysis", "Story")
        )
        self.theme = self.Theme.objects.create(name="Mer", slug="mer")
        self.source = self.Source.objects.create(theme=self.theme, name="Blog", url="https://b.example/f.xml")
        self.article = self.add(1)

    def add(self, n, **kw):
        article = self.Article.objects.create(source=self.source, title=f"A{n}", url=f"https://b.example/{n}", **kw)
        self.Analysis.objects.create(article=article, title_fr=f"Titre {n}", summary="S", relevance_score=8)
        return article

    def send(self, path, data=None, method="post", client=None):
        call = getattr(client or self.client, method)
        return call(f"/api/watch{path}", json.dumps(data or {}), content_type="application/json")

    def items(self, query=""):
        return self.client.get(f"/api/watch{query}").json()["items"]

    def test_acces_reserve(self):
        for path in ("", "/themes", "/stories/1"):
            self.assertEqual(Client().get(f"/api/watch{path}").status_code, 401)
        self.assertEqual(self.send("/themes", {"name": "Escalade"}, client=Client()).status_code, 401)
        other = Client()
        login_verified(other, User.objects.create_user("autre", password="x" * 16))
        self.assertEqual(self.send("/themes", {"name": "Escalade"}, client=other).status_code, 401)

    def test_modification_sans_jeton_csrf_refusee(self):
        strict = Client(enforce_csrf_checks=True)
        strict.cookies = self.client.cookies
        routes = (
            ("/themes", "post"),
            (f"/themes/{self.theme.pk}", "post"),
            (f"/themes/{self.theme.pk}", "delete"),
            (f"/themes/{self.theme.pk}/sources", "post"),
            (f"/sources/{self.source.pk}", "delete"),
            (f"/articles/{self.article.pk}", "post"),
            ("/stories/1", "post"),
        )
        for path, method in routes:
            with self.subTest(path=path, method=method):
                self.assertEqual(self.send(path, method=method, client=strict).status_code, 403)
        self.assertTrue(self.Source.objects.filter(pk=self.source.pk).exists())

    def test_page(self):
        (item,) = self.items()
        self.assertEqual((item["title"], item["source"], item["reason"]), ("Titre 1", "Blog", "Dans ta thématique Mer"))
        self.assertEqual(self.items("?theme=999999"), [])

    def test_mettre_de_cote_noter_ouvrir(self):
        path = f"/articles/{self.article.pk}"
        self.assertEqual(self.send(path, {"saved": True, "opened": True}).status_code, 204)
        self.assertEqual(len(self.items("?saved=true")), 1)
        self.send(path, {"rating": -1})
        self.assertEqual(self.items(), [])
        self.assertEqual(len(self.items("?saved=true")), 1)  # un avis ne retire pas ce qui est mis de côté
        self.send(path, {"rating": None})
        self.assertEqual(len(self.items()), 1)
        self.assertEqual(self.send(path, {"rating": 5}).status_code, 422)

    def test_sujet(self):
        story = self.Story.objects.create(title="Sujet", summary="S")
        for n in (2, 3):
            self.add(n, story=story)
        data = self.client.get(f"/api/watch/stories/{story.pk}").json()
        self.assertEqual((data["sources"], len(data["items"]), data["server"]), (1, 2, None))
        self.assertEqual(self.send(f"/stories/{story.pk}", {"followed": True}).status_code, 204)
        self.assertTrue(self.client.get("/api/watch").json()["stories"][0]["followed"])
        self.assertEqual(self.client.get("/api/watch/stories/999999").status_code, 404)

    def test_thematiques(self):
        self.send(f"/themes/{self.theme.pk}", {"followed": False})
        self.assertEqual(self.items(), [])
        created = self.send("/themes", {"name": "Escalade"}).json()
        self.assertTrue(created["followed"] and created["custom"])
        error = self.send("/themes", {"name": "escalade"})
        self.assertEqual((error.status_code, "existe déjà" in error.json()["detail"]), (400, True))
        self.assertEqual(self.send(f"/themes/{created['id']}", method="delete").status_code, 204)
        self.assertEqual(self.send(f"/themes/{self.theme.pk}", method="delete").status_code, 400)
        self.assertEqual(self.send(f"/sources/{self.source.pk}", method="delete").status_code, 204)
