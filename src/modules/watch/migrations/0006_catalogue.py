"""Catalogue de thématiques. Seules celles d'origine sont suivies ; les autres attendent d'être cochées.

Sources vérifiées le 2026-12-30. Une chaîne YouTube est désignée par son identifiant, qui ne change pas.
"""

from django.db import migrations

LE_MONDE = "https://www.lemonde.fr/{}/rss_full.xml"
YOUTUBE = "https://www.youtube.com/channel/{}"
NEWS = "https://news.google.com/rss/search?q={}&hl=fr&gl=FR&ceid=FR:fr"

EXISTING = {"cybersecurite": "Informatique", "technologique": "Informatique", "juridique": "Société"}
CATALOGUE = {
    "Informatique": {
        "Cybersécurité": [
            ("CERT-FR : alertes", "https://www.cert.ssi.gouv.fr/alerte/feed/"),
            ("BleepingComputer", "https://www.bleepingcomputer.com/feed/"),
            ("The Hacker News", "https://feeds.feedburner.com/TheHackersNews"),
        ],
        "Technologique": [
            ("Next", "https://next.ink/feed/"),
            ("LWN.net", "https://lwn.net/headlines/rss"),
            ("InfoQ", "https://feed.infoq.com/"),
        ],
        "Intelligence artificielle": [
            ("Hugging Face", "https://huggingface.co/blog/feed.xml"),
            ("Underscore_", YOUTUBE.format("UCWedHS9qKebauVIK2J7383g")),
            ("Google Actualités", NEWS.format("%22intelligence%20artificielle%22")),
        ],
        "Développement web": [
            ("Smashing Magazine", "https://www.smashingmagazine.com/feed/"),
            ("Grafikart", YOUTUBE.format("UCj_iGliGCkLcHSZ8eqVNPDQ")),
            ("Fireship", YOUTUBE.format("UCsBjURrPoezykLs9EqgamOA")),
        ],
        "Serveurs et DevOps": [
            ("cocadmin", YOUTUBE.format("UCVRJ6D343dX-x730MRP8tNw")),
            ("xavki", YOUTUBE.format("UCs_AZuYXi6NA9tkdbhjItHQ")),
            ("Cookie connecté", YOUTUBE.format("UC5cs06DgLFeyLIF_II7lWCQ")),
        ],
        "Numérique au quotidien": [("Numerama", "https://www.numerama.com/feed/")],
    },
    "Sciences": {
        "Sciences": [
            ("Sciences et Avenir", "https://www.sciencesetavenir.fr/rss.xml"),
            ("Le Monde : sciences", LE_MONDE.format("sciences")),
            ("ScienceEtonnante", YOUTUBE.format("UCaNlbnghtwlsGF-KzAFThqA")),
            ("Veritasium", YOUTUBE.format("UCHnyfMqiRRG1u-2MsSQLbXA")),
            ("Kurzgesagt", YOUTUBE.format("UCsXVk37bltHxD1rDPwtNM8Q")),
        ],
        "Espace": [
            ("NASA", "https://www.nasa.gov/feed/"),
            ("NASA (vidéos)", YOUTUBE.format("UCLA_DiR1FfKNvjuUpBHmylQ")),
            ("Google Actualités", NEWS.format("astronomie%20OR%20%22exploration%20spatiale%22")),
        ],
        "Climat et environnement": [
            ("Le Monde : planète", LE_MONDE.format("planete")),
            ("Le Réveilleur", YOUTUBE.format("UC1EacOJoqsKaYxaDomTCTEQ")),
        ],
        "Santé": [
            ("Le Monde : santé", LE_MONDE.format("sante")),
            ("Santé Magazine", "https://www.santemagazine.fr/feeds/rss"),
        ],
    },
    "Société": {
        "Juridique": [("CNIL : actualités", "https://www.cnil.fr/fr/rss.xml")],
        "Monde et géopolitique": [
            ("Le Monde : international", LE_MONDE.format("international")),
            ("France 24", "https://www.france24.com/fr/rss"),
            ("Courrier international", "https://www.courrierinternational.com/feed/all/rss.xml"),
            ("Le Dessous des Cartes", YOUTUBE.format("UCHGMBrXUzClgjEzBMei-Jdw")),
        ],
        "Économie": [
            ("Le Monde : économie", LE_MONDE.format("economie")),
            ("La Tribune", "https://www.latribune.fr/feed.xml"),
        ],
        "Start-up": [("Maddyness", "https://www.maddyness.com/feed/")],
        "Idées et débats": [("The Conversation", "https://theconversation.com/fr/articles.atom")],
        "Histoire": [
            ("Nota Bene", YOUTUBE.format("UCP46_MXP_WG_auH88FnfS1A")),
            ("Google Actualités", NEWS.format("arch%C3%A9ologie%20OR%20%22d%C3%A9couverte%20historique%22")),
        ],
    },
    "Culture": {
        "Cinéma et séries": [
            ("Écran Large", "https://www.ecranlarge.com/rss"),
            ("AlloCiné", "https://www.allocine.fr/rss/news.xml"),
            ("Le Monde : cinéma", LE_MONDE.format("cinema")),
        ],
        "Jeux vidéo": [
            ("Gamekult", "https://www.gamekult.com/feed.xml"),
            ("ActuGaming", "https://www.actugaming.net/feed/"),
        ],
        "Musique": [
            ("Tsugi", "https://www.tsugi.fr/feed/"),
            ("Pitchfork", "https://pitchfork.com/feed/feed-news/rss"),
            ("Le Monde : musiques", LE_MONDE.format("musiques")),
        ],
        "Livres": [("Le Monde : livres", LE_MONDE.format("livres"))],
        "Manga et anime": [("Manga News", "https://www.manga-news.com/index.php/feed/news")],
        "Documentaires": [("ARTE", YOUTUBE.format("UCwI-JbGNsojunnHbFAc0M4Q"))],
    },
    "Loisirs": {
        "Sport": [
            ("Le Monde : sport", LE_MONDE.format("sport")),
            ("franceinfo : sports", "https://www.franceinfo.fr/sports.rss"),
        ],
        "Football": [("L'Équipe : football", "https://dwh.lequipe.fr/api/edito/rss?path=/Football/")],
        "Cuisine": [
            ("750g TV", YOUTUBE.format("UCqyFMDwtDiOxBi4QOsXp-fQ")),
            ("Google Actualités", NEWS.format("gastronomie")),
        ],
        "Photo": [("Phototrend", "https://phototrend.fr/feed/")],
        "Voyage": [("Google Actualités", NEWS.format("voyage%20destination"))],
        "Voiture électrique": [("Bevolt", "https://www.automobile-propre.com/feed/")],
    },
}


def fill(apps, schema_editor):
    from django.utils.text import slugify

    Theme = apps.get_model("watch", "Theme")
    Source = apps.get_model("watch", "Source")
    for slug, category in EXISTING.items():
        Theme.objects.filter(slug=slug).update(category=category)
    for category, themes in CATALOGUE.items():
        for name, sources in themes.items():
            theme, created = Theme.objects.get_or_create(
                name=name, defaults={"slug": slugify(name), "category": category, "followed": False}
            )
            if created:
                Source.objects.bulk_create(Source(theme=theme, name=label, url=url) for label, url in sources)


class Migration(migrations.Migration):
    dependencies = [("watch", "0005_sujets_et_thematiques")]
    operations = [migrations.RunPython(fill, migrations.RunPython.noop)]
