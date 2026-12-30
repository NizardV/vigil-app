"""API de l'interface (web/). Elle rassemble les modules par projet (ADR 0009).

`config` peut dépendre des modules ; eux ne se
connaissent pas. Toute route exige un compte de l'admin, et la 2FA est imposée en amont par `Require2FAMiddleware`.
Une route qui MODIFIE utilise `staff_write`, qui vérifie le jeton CSRF.
"""

from collections import defaultdict
from datetime import datetime, timedelta

from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from ninja import NinjaAPI, Schema
from ninja.decorators import decorate_view
from ninja.errors import HttpError

from config.api_auth import staff, staff_write
from config.api_watch import router as watch_router
from core.models import Project
from modules.projects import services as projects
from modules.security import services as security
from modules.system import services as system
from modules.system import uptime

HIGH = 3  # gravité haute ou critique
STALE_PR = timedelta(days=14)


api = NinjaAPI(title="Vigil", version="1", auth=staff, docs_url=None, openapi_url=None)
api.add_router("/watch", watch_router)


class Todo(Schema):
    kind: str  # site | security | system | pull_requests | repos
    urgent: bool
    title: str
    detail: str
    href: str


class Site(Schema):
    id: int
    name: str
    url: str
    is_up: bool
    since: datetime
    last_error: str


class ProjectRow(Schema):
    id: int
    name: str
    repos: list[str]
    sites: list[Site]
    sso: bool
    open_prs: int
    findings: int
    findings_high: int
    last_push: datetime | None


class LooseRepo(Schema):
    id: int
    name: str


class Overview(Schema):
    todo: list[Todo]
    projects: list[ProjectRow]
    loose_repos: list[LooseRepo]
    server_findings: int
    synced_at: datetime | None


class Pull(Schema):
    number: int
    title: str
    url: str
    author: str
    is_draft: bool
    opened_at: datetime


class Repo(Schema):
    name: str
    url: str
    language: str
    is_private: bool
    is_archived: bool
    verdict: str
    pushed_at: datetime | None
    pulls: list[Pull]


class FindingOut(Schema):
    id: int
    severity: int
    severity_label: str
    title: str
    target: str
    url: str
    first_seen: datetime
    note: str
    project_id: int | None
    project: str | None


class NewProject(Schema):
    name: str
    description: str = ""
    technologies: list[str] = []
    repos: list[int] = []


class NewSite(Schema):
    url: str
    name: str = ""
    project_id: int | None = None


class FindingChange(Schema):
    ignored: bool
    note: str = ""


class Created(Schema):
    id: int


class ProjectDetail(Schema):
    id: int
    name: str
    description: str
    sso: bool
    sites: list[Site]
    repos: list[Repo]
    findings: list[FindingOut]


def _projects():
    return Project.objects.prefetch_related("repos__pull_requests", "sites")


def _site(site) -> Site:
    return Site(
        id=site.pk, name=site.name, url=site.url, is_up=site.is_up, since=site.changed_at, last_error=site.last_error
    )


def _short(full_name: str) -> str:
    return full_name.split("/")[-1]


def _count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def _by_count(counts: dict[str, int]) -> str:
    """« Portfolio (2), cyna-web (1) », le plus concerné d'abord."""
    return ", ".join(f"{name} ({n})" for name, n in sorted(counts.items(), key=lambda item: (-item[1], item[0])))


def _finding(finding, owners: dict[str, Project]) -> FindingOut:
    repo = security.finding_repo(finding)
    project = owners.get(repo) if repo else None
    return FindingOut(
        id=finding.pk,
        severity=finding.severity,
        severity_label=finding.get_severity_display(),
        title=finding.title,
        target=_short(repo) if repo else f"Serveur {finding.target}",
        url=finding.url,
        first_seen=finding.first_seen,
        note=finding.note,
        project_id=project.pk if project else None,
        project=project.name if project else None,
    )


def _owners(all_projects) -> dict[str, Project]:
    return {repo.full_name: project for project in all_projects for repo in project.repos.all()}


def _todo(all_projects: list[Project], findings: list[FindingOut]) -> list[Todo]:
    todo = []
    for site in uptime.sites_down():
        href = f"/projets/{site.project_id}" if site.project_id else reverse("admin:system_sitestatus_changelist")
        title = f"{site.name} ne répond plus"
        todo.append(Todo(kind="site", urgent=True, title=title, detail=site.last_error, href=href))

    serious: dict[str, int] = defaultdict(int)
    for finding in findings:
        if finding.severity >= HIGH:
            serious[finding.target] += 1
    if serious:
        title = _count(sum(serious.values()), "constat de gravité haute", "constats de gravité haute")
        todo.append(
            Todo(kind="security", urgent=True, title=title, detail=_by_count(serious), href="/securite?gravite=3")
        )

    problems = system.collect_problems()
    if problems:
        title = _count(len(problems), "tâche de Vigil en difficulté", "tâches de Vigil en difficulté")
        detail = ", ".join(dict.fromkeys(p.task for p in problems))
        href = reverse("admin:procrastinate_procrastinatejob_changelist")
        todo.append(Todo(kind="system", urgent=False, title=title, detail=detail, href=href))

    stale: dict[str, int] = defaultdict(int)
    limit = timezone.now() - STALE_PR
    for project in all_projects:
        for repo in project.repos.all():
            for pull in repo.pull_requests.all():
                if pull.opened_at < limit:
                    stale[project.name] += 1
    if stale:
        title = _count(sum(stale.values()), "PR ouverte", "PR ouvertes") + f" depuis plus de {STALE_PR.days} jours"
        worst = max(all_projects, key=lambda p: stale.get(p.name, 0))
        todo.append(
            Todo(kind="pull_requests", urgent=False, title=title, detail=_by_count(stale), href=f"/projets/{worst.pk}")
        )

    loose = [_short(repo.full_name) for repo in projects.repos_to_attach()]
    if loose:
        href = reverse("admin:projects_trackedrepo_changelist") + "?rattachement=a_rattacher"
        title = _count(len(loose), "dépôt sans projet", "dépôts sans projet")
        todo.append(Todo(kind="repos", urgent=False, title=title, detail=", ".join(loose), href=href))
    return todo


@api.get("/overview", response=Overview)
@decorate_view(never_cache)
def overview(request):
    all_projects = list(_projects())
    owners = _owners(all_projects)
    findings = [_finding(f, owners) for f in security.open_findings()]
    rows = []
    for project in all_projects:
        repos = list(project.repos.all())
        own = [f for f in findings if f.project_id == project.pk]
        rows.append(
            ProjectRow(
                id=project.pk,
                name=project.name,
                repos=[_short(repo.full_name) for repo in repos],
                sites=[_site(site) for site in project.sites.all()],
                sso=project.sso_client_id is not None,
                open_prs=sum(len(repo.pull_requests.all()) for repo in repos),
                findings=len(own),
                findings_high=sum(f.severity >= HIGH for f in own),
                last_push=max((repo.pushed_at for repo in repos if repo.pushed_at), default=None),
            )
        )
    rows.sort(key=lambda row: row.last_push.timestamp() if row.last_push else 0, reverse=True)
    return Overview(
        todo=_todo(all_projects, findings),
        projects=rows,
        loose_repos=[LooseRepo(id=r.pk, name=_short(r.full_name)) for r in projects.repos_to_attach()],
        server_findings=sum(f.project_id is None and f.target.startswith("Serveur ") for f in findings),
        synced_at=projects.last_sync(),
    )


@api.get("/projects/{int:project_id}", response=ProjectDetail)
@decorate_view(never_cache)
def project_detail(request, project_id: int):
    project = get_object_or_404(_projects(), pk=project_id)
    owners = _owners([project])
    repos = [
        Repo(
            name=_short(repo.full_name),
            url=f"https://github.com/{repo.full_name}",
            language=repo.language,
            is_private=repo.is_private,
            is_archived=repo.is_archived,
            verdict=repo.verdict,
            pushed_at=repo.pushed_at,
            pulls=[
                Pull(
                    number=pull.number,
                    title=pull.title,
                    url=pull.url,
                    author=pull.author,
                    is_draft=pull.is_draft,
                    opened_at=pull.opened_at,
                )
                for pull in repo.pull_requests.all()
            ],
        )
        for repo in project.repos.all()
    ]
    return ProjectDetail(
        id=project.pk,
        name=project.name,
        description=project.description,
        sso=project.sso_client_id is not None,
        sites=[_site(site) for site in project.sites.all()],
        repos=repos,
        findings=[_finding(f, owners) for f in security.open_findings() if security.finding_repo(f) in owners],
    )


@api.get("/findings", response=list[FindingOut])
@decorate_view(never_cache)
def findings(request, ignored: bool = False):
    owners = _owners(_projects())
    return [_finding(f, owners) for f in (security.ignored_findings() if ignored else security.open_findings())]


@api.post("/projects", response=Created, auth=staff_write)
def add_project(request, data: NewProject):
    try:
        project = projects.add_project(data.name, data.description, data.technologies, data.repos)
    except projects.ProjectError as exc:
        raise HttpError(400, str(exc)) from None
    return Created(id=project.pk)


@api.post("/sites", response=Site, auth=staff_write)
def add_site(request, data: NewSite):
    project = get_object_or_404(Project, pk=data.project_id) if data.project_id else None
    try:
        return _site(uptime.add_site(data.url, data.name, project))
    except uptime.SiteError as exc:
        raise HttpError(400, str(exc)) from None


@api.delete("/sites/{int:site_id}", response={204: None}, auth=staff_write)
def delete_site(request, site_id: int):
    uptime.remove_site(site_id)
    return 204, None


@api.post("/findings/{int:finding_id}", response={204: None}, auth=staff_write)
def change_finding(request, finding_id: int, data: FindingChange):
    if not security.set_ignored(finding_id, data.ignored, data.note):
        raise HttpError(404, "Cette alerte n'est plus d'actualité : recharge la page.")
    return 204, None
