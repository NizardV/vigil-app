"""Sujets du moment, suggestions, notifications et thématiques."""

from datetime import UTC, datetime, timedelta
from unittest import mock

from django.test import TestCase, override_settings
from django.utils import timezone

from core import inventory
from core.llm import LLMContentError
from core.models import Project

from . import feeds, notify, services, stories, suggestions
from .models import Analysis, Article, Feedback, Source, Story, Theme
from .test_analysis import FakeLLM

NOON = datetime(2026, 12, 30, 11, 0, tzinfo=UTC)  # midi à Paris


class Base(TestCase):
    def setUp(self):
        self.now = timezone.now()
        self.count = 0
        self.theme = Theme.objects.create(name="Tech perso", slug="tech-perso", discord_channel_id="1" * 18)
        self.sources = [
            Source.objects.create(theme=self.theme, name=f"S{n}", url=f"https://s{n}.example/f.xml") for n in range(3)
        ]

    def article(self, source=0, *, score=7.0, tags=(), packages=(), hours=1, **kw):
        self.count += 1
        source = self.sources[source] if isinstance(source, int) else source
        when = self.now - timedelta(hours=hours)
        article = Article.objects.create(
            source=source,
            title=f"Article {self.count}",
            url=f"https://x.example/{self.count}",
            published_at=when,
            fetched_at=when,
            processed=True,
            **kw,
        )
        Analysis.objects.create(
            article=article,
            title_fr=f"Titre {self.count}",
            summary="Résumé",
            relevance_score=score,
            tags=list(tags),
            linux_packages=list(packages),
            created_at=self.now,
        )
        return article

    def story(self, sources=3, *, packages=(), **kw):
        story = Story.objects.create(title="Sujet", summary="Résumé", updated_at=self.now, **kw)
        for n in range(sources):
            self.article(n, story=story, packages=packages)
        return story


class GroupTests(Base):
    def group(self, answer):
        return stories.group(FakeLLM(answer), now=self.now)

    def test_nouveau_sujet(self):
        a, b, c = self.article(0), self.article(1), self.article(2)
        result = self.group({"stories": [{"story": None, "title": "T", "summary": "S", "items": [a.pk, b.pk]}]})
        self.assertEqual(result, {"created": 1, "attached": 2})
        c.refresh_from_db()
        self.assertIsNone(c.story)

    def test_ajout_a_un_sujet_existant(self):
        story = self.story(2)
        new = self.article(2)
        self.group({"stories": [{"story": story.pk, "title": "Autre", "summary": "Suite", "items": [new.pk]}]})
        story.refresh_from_db()
        self.assertEqual((story.title, story.summary, story.articles.count()), ("Sujet", "Suite", 3))

    def test_reponses_douteuses_ignorees(self):
        a, b = self.article(0), self.article(1)
        group = {"story": None, "title": "T", "summary": "S"}
        for bad in (
            None,
            "x",
            [None],
            [{**group, "items": [a.pk]}],  # un seul article
            [{**group, "items": [a.pk, 999999]}],  # numéro inventé
            [{**group, "items": [a.pk, b.pk], "title": ""}],
            [{**group, "items": "tout"}],
        ):
            with self.subTest(bad=bad):
                self.assertEqual(self.group({"stories": bad})["created"], 0)

    def test_un_article_n_a_qu_un_sujet(self):
        a, b, c = self.article(0), self.article(1), self.article(2)
        groups = [{"story": None, "title": t, "items": i} for t, i in (("A", [a.pk, b.pk]), ("B", [b.pk, c.pk]))]
        self.assertEqual(self.group({"stories": groups})["created"], 1)

    def test_pas_d_appel_sans_nouveaute(self):
        self.article(0)
        Analysis.objects.update(created_at=self.now - timedelta(hours=3))
        llm = FakeLLM()
        stories.group(llm, now=self.now)
        self.assertEqual(llm.calls, [])

    def test_reponse_illisible_sans_consequence(self):
        self.article(0)
        self.assertEqual(self.group(LLMContentError("illisible")), {"created": 0, "attached": 0})


class ForYouTests(Base):
    def titles(self, **kw):
        return [s.article.title for s in suggestions.for_you(self.now, **kw)]

    def test_filtres(self):
        self.article(0)
        self.article(0, score=3)
        self.article(0, hours=24 * 9)
        disliked = self.article(0)
        services.rate(disliked, -1)
        off = Theme.objects.create(name="Voile", slug="voile", followed=False)
        self.article(Source.objects.create(theme=off, url="https://v.example/f.xml"))
        self.assertEqual(self.titles(), ["Article 1"])
        services.rate(disliked, None)
        self.assertEqual(len(self.titles()), 2)

    def test_un_clic_change_l_ordre(self):
        self.article(0, tags=["football"], score=7.4)
        self.article(0, tags=["espace"], score=7.0)
        example = self.article(0, tags=["espace"], hours=24 * 30)
        self.assertEqual(self.titles(), ["Article 1", "Article 2"])
        services.rate(example, 1)
        best = suggestions.for_you(self.now)[0]
        self.assertEqual((best.article.title, best.kind), ("Article 2", "taste"))

    def test_raison_liee_a_un_projet(self):
        Project.objects.create(name="Vigil", technologies=["Django"])
        self.article(0, tags=["django"])
        self.assertEqual(suggestions.for_you(self.now)[0].reason, "Concerne Django, utilisé par Vigil")

    def test_les_thematiques_alternent(self):
        other = Source.objects.create(theme=Theme.objects.create(name="Mer", slug="mer"), url="https://m.example/f.xml")
        for _ in range(4):
            self.article(0, score=8)
        self.article(other, score=7)
        self.assertIn("Article 5", self.titles()[:3])

    def test_decouverte_d_une_thematique_peu_consultee(self):
        other = Source.objects.create(theme=Theme.objects.create(name="Mer", slug="mer"), url="https://m.example/f.xml")
        for _ in range(12):
            self.article(0, score=10)
        for _ in range(5):
            self.article(0, hours=24 * 30, opened_at=self.now)
        self.article(other, score=5)
        found = [s for s in suggestions.for_you(self.now) if s.kind == "discovery"]
        self.assertEqual([s.article.source.theme.name for s in found][:1], ["Mer"])

    def test_article_d_un_sujet_absent_des_suggestions(self):
        self.story(3)
        self.assertEqual(self.titles(), [])
        self.assertEqual(len(suggestions.top_stories(self.now)), 1)

    def test_sujet_masque_quand_ses_thematiques_sont_decochees(self):
        self.story(3)
        Theme.objects.filter(pk=self.theme.pk).update(followed=False)
        self.assertEqual(suggestions.top_stories(self.now), [])


@override_settings(DISCORD_BOT_TOKEN="jeton", VIGIL_URL="https://vigil.example")  # noqa: S106
class NotifyTests(Base):
    def setUp(self):
        super().setUp()
        self.now = NOON
        self.sent = []

    def notify(self, now=None):
        return notify.notify(now or self.now, send_bot=lambda *args: self.sent.append(args))

    def test_message_court_avec_un_lien(self):
        story = self.story(3)
        self.assertEqual(self.notify(), 1)
        channel, payload, _ = self.sent[0]
        self.assertEqual(channel, "1" * 18)
        self.assertEqual(
            payload["components"][0]["components"][0]["url"], f"https://vigil.example/veille/sujets/{story.pk}"
        )
        self.assertNotIn("x.example", str(payload))  # Discord ne reçoit pas les articles
        self.assertEqual(self.notify(), 0)  # jamais deux fois

    def test_deux_par_jour_et_pas_la_nuit(self):
        for _ in range(4):
            self.story(3)
        self.assertEqual(self.notify(NOON.replace(hour=2)), 0)
        self.assertEqual(self.notify(), 2)
        self.assertEqual(self.notify(NOON + timedelta(hours=2)), 0)

    def test_sujet_trop_peu_repris(self):
        self.story(2)
        self.assertEqual(self.notify(), 0)

    def test_faille_installee_signalee_meme_la_nuit(self):
        self.story(1, packages=["anacron"])
        night = NOON.replace(hour=2)
        self.assertEqual(self.notify(night), 0)  # aucun relevé : on ne sait pas
        inventory.save_packages("OVH", {"anacron": "2.3-50"})
        self.assertEqual(self.notify(night), 1)
        self.assertIn("Installé sur ton serveur : anacron", self.sent[0][1]["content"])

    def test_suite_d_un_sujet_suivi(self):
        story = self.story(2)
        services.follow_story(story, True)
        Story.objects.filter(pk=story.pk).update(notified_at=NOON - timedelta(hours=20), updated_at=NOON)
        self.assertEqual(self.notify(), 1)
        self.assertEqual(self.notify(NOON + timedelta(hours=1)), 0)

    def test_sans_salon_rien_n_est_marque(self):
        Theme.objects.update(discord_channel_id="")
        with override_settings(DISCORD_WEBHOOKS={}):
            self.assertEqual(self.notify(), 0)
        self.story(3)
        with override_settings(DISCORD_WEBHOOKS={}):
            self.assertEqual(self.notify(), 0)
        self.assertIsNone(Story.objects.get().notified_at)


class ServerNoteTests(Base):
    def test_note(self):
        story = self.story(1, packages=["anacron"])
        self.assertIsNone(services.server_note(story))  # aucun relevé
        inventory.save_packages("OVH", {"bash": "5.2"})
        self.assertEqual(
            services.server_note(story), {"concerned": False, "text": "anacron n'est pas installé sur ton serveur."}
        )
        inventory.save_packages("OVH", {"anacron": "2.3-50"})
        self.assertTrue(services.server_note(story)["concerned"])

    def test_releve_perime_ne_prouve_rien(self):
        inventory.save_packages("OVH", {"bash": "5.2"})
        with mock.patch("core.inventory.timezone.now", return_value=timezone.now() + timedelta(days=4)):
            self.assertIsNone(inventory.lookup(["anacron"]))


class ThemeTests(Base):
    def test_catalogue_varie_et_non_impose(self):
        catalogue = Theme.objects.exclude(pk=self.theme.pk)
        self.assertGreater(catalogue.count(), 20)
        self.assertFalse(catalogue.filter(followed=True).exists())
        self.assertGreaterEqual(catalogue.values("category").distinct().count(), 5)
        self.assertFalse(catalogue.filter(sources=None).exists())

    def test_ajout_libre(self):
        theme = services.add_theme("  Escalade  en \x00salle ")
        self.assertEqual((theme.name, theme.followed, theme.custom), ("Escalade en salle", True, True))
        self.assertIn("q=Escalade%20en%20salle", theme.sources.get().feed_url)
        for bad in ("", "x", "y" * 61, "escalade en SALLE"):
            with self.subTest(bad=bad), self.assertRaises(services.WatchError):
                services.add_theme(bad)

    def test_nom_sans_lettre_latine(self):
        self.assertEqual([services.add_theme(n).slug for n in ("漫画", "音楽")], ["theme", "theme-2"])

    def test_suppression_reservee_aux_ajouts(self):
        services.delete_theme(services.add_theme("Escalade"))
        with self.assertRaises(services.WatchError):
            services.delete_theme(self.theme)

    def test_cocher_deux_fois_de_suite_ne_plante_pas(self):
        services.follow_theme(self.theme, True)
        services.follow_theme(self.theme, True)

    def test_avis_web_remplace_celui_de_discord(self):
        article = self.article()
        services.record_feedback(article.pk, 1, "discord:1")
        services.rate(article, -1)
        self.assertEqual(list(Feedback.objects.values_list("rating", "author")), [(-1, "web")])


RSS = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>Mon blog</title><item>
<title>A</title><link>https://b.example/a</link><enclosure url="https://b.example/a.jpg" type="image/jpeg"/>
</item></channel></rss>"""
PAGE = b'<html><head><link href="/flux.xml" rel="alternate" type="application/rss+xml"></head></html>'


class SourceTests(Base):
    def add(self, url, pages):
        with mock.patch.object(feeds, "check_source", lambda s: CHECK(s, fetch=lambda u: pages[u])):
            return services.add_source(self.theme, url)

    def test_adresse_d_un_site(self):
        source = self.add("b.example", {"https://b.example": PAGE, "https://b.example/flux.xml": RSS})
        self.assertEqual((source.name, source.feed_url), ("Mon blog", "https://b.example/flux.xml"))
        with self.assertRaises(services.WatchError):
            self.add("https://b.example/flux.xml", {"https://b.example/flux.xml": RSS})

    def test_site_sans_flux(self):
        with self.assertRaises(services.WatchError):
            self.add("https://b.example", {"https://b.example": b"<html></html>"})

    def test_adresses_refusees(self):
        for bad in ("", "javascript://x", "ftp://b.example/f.xml", "https://" + "x" * 600):
            with self.subTest(bad=bad), self.assertRaises(services.WatchError):
                services.add_source(self.theme, bad)

    def test_chaine_youtube_la_bonne(self):
        """La page cite d'abord une autre chaîne : c'est le lien canonique qui compte."""
        other, right = "UC" + "a" * 22, "UC" + "b" * 22
        page = (f'"channelId":"{other}" <link rel="canonical" href="https://www.youtube.com/channel/{right}">').encode()
        source = Source(theme=self.theme, url="https://www.youtube.com/@arte")
        self.assertIn(right, feeds.resolve_feed(source, fetch=lambda url: page))

    def test_image_https_uniquement(self):
        self.assertEqual(feeds.parse_entries(RSS)[0]["image_url"], "https://b.example/a.jpg")
        self.assertEqual(
            feeds.parse_entries(RSS.replace(b"https://b.example/a.jpg", b"http://b/a"))[0]["image_url"], ""
        )

    def test_source_bavarde_plafonnee_par_jour(self):
        source = self.sources[0]
        source.feed_url = source.url
        for _ in range(feeds.MAX_PER_DAY):
            self.article(source)
        self.assertEqual(feeds.fetch_source(source, fetch=lambda url: RSS, now=self.now), 0)


CHECK = feeds.check_source
