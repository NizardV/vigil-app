"""Rattache les sites déjà surveillés à leur projet et ajoute ceux qui manquaient. Sans effet sur une base neuve."""

from django.db import migrations

SITES = {
    "Portfolio": ("Portfolio", "https://nizard.dev"),
    "Cyna (site)": ("Cyna", "https://cyna.nizard.dev"),
    "Cyna (API)": ("Cyna", "https://api.cyna.nizard.dev/health"),
    "Cultrack": ("Cultrack", "https://cultrack.nizard.dev"),
    "MasterPiano": ("MasterPiano", "https://piano.nizard.dev"),
}


def link_sites(apps, schema_editor):
    Project = apps.get_model("core", "Project")
    SiteStatus = apps.get_model("system", "SiteStatus")
    if not SiteStatus.objects.exists():
        return
    for name, (project_name, url) in SITES.items():
        project, _ = Project.objects.get_or_create(name=project_name)
        site, _ = SiteStatus.objects.get_or_create(name=name, defaults={"url": url})
        site.project = project
        site.save(update_fields=["project"])


class Migration(migrations.Migration):
    dependencies = [("system", "0004_sites_en_base")]
    operations = [migrations.RunPython(link_sites, migrations.RunPython.noop)]
