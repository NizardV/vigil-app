"""Regroupe les dépôts déjà suivis en projets. Sans effet sur une base neuve : seuls les dépôts présents sont rattachés."""

from django.db import migrations

PROJECTS = {
    "Cyna": ["Cyna", "cyna-api", "cyna-web", "cyna-app", "cyna-infra"],
    "Portfolio": ["Portfolio"],
    "Cultrack": ["cultrack"],
    "MasterPiano": ["MasterPiano"],
    "Vigil": ["vigil-app"],
    "Zabbit": ["Zabbit"],
}


def group_repos(apps, schema_editor):
    Project = apps.get_model("core", "Project")
    TrackedRepo = apps.get_model("projects", "TrackedRepo")
    Client = apps.get_model("allauth_idp_oidc", "Client")
    for name, repos in PROJECTS.items():
        tracked = TrackedRepo.objects.filter(full_name__in=[f"NizardV/{repo}" for repo in repos])
        if not tracked.exists():
            continue
        project, _ = Project.objects.get_or_create(name=name)
        tracked.update(project=project)
        client = Client.objects.filter(name__iexact=name).first()
        if client:
            project.sso_client = client
            project.save(update_fields=["sso_client"])


class Migration(migrations.Migration):
    dependencies = [("projects", "0004_rattachement")]
    operations = [migrations.RunPython(group_repos, migrations.RunPython.noop)]
