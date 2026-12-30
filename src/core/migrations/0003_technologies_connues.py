"""Technologies des projets existants, relevées dans leurs dépôts. Sans effet sur une base neuve."""

from django.db import migrations

TECHNOLOGIES = {
    "Cultrack": ["C#", ".NET", "ASP.NET", "TypeScript", "Docker"],
    "Cyna": ["C#", ".NET", "ASP.NET", "React", "TypeScript", "npm", "Vite", "Stripe", "Kotlin", "Android", "Docker"],
    "MasterPiano": ["React", "TypeScript", "npm", "Vite"],
    "Portfolio": ["TypeScript", "JavaScript", "npm"],
    "Vigil": ["Python", "Django", "PostgreSQL", "SvelteKit", "Svelte", "Docker", "Debian", "NGINX", "GitHub Actions"],
    "Zabbit": ["C#", ".NET", "Kotlin", "Android", "Zabbix"],
}


def fill(apps, schema_editor):
    Project = apps.get_model("core", "Project")
    for name, technologies in TECHNOLOGIES.items():
        Project.objects.filter(name=name, technologies=[]).update(technologies=technologies)


class Migration(migrations.Migration):
    dependencies = [("core", "0002_technologies_ia_inventaire")]
    operations = [migrations.RunPython(fill, migrations.RunPython.noop)]
