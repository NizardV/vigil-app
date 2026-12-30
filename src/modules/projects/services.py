"""Logique métier du module projects (seule porte d'entrée pour les autres modules)."""

from datetime import UTC, datetime, timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Max, QuerySet
from django.utils import timezone

from core.github import GitHubClient, GitHubError
from core.models import Project

from .models import PullRequest, TrackedRepo

INACTIVITY_DAYS = 90
MISSING_GRACE = timedelta(days=7)  # un dépôt absent de GitHub est gardé ce délai avant d'être retiré


def fetch_repos(owner: str, token: str = "") -> list[dict]:
    """Récupère les repos non-fork d'un compte (via le client GitHub partagé de `core`)."""
    return GitHubClient(token).list_owner_repos(owner)


def _parse_date(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value.replace("Z", "+00:00")) if value else None


def _find(raw: dict) -> TrackedRepo:
    """Ligne du dépôt : par identifiant GitHub d'abord (un dépôt renommé garde son projet), sinon par nom."""
    same_name = TrackedRepo.objects.filter(full_name=raw["full_name"]).first()
    same_id = TrackedRepo.objects.filter(github_id=raw["id"]).first()
    if same_id and same_name and same_id != same_name:
        same_name.delete()  # l'ancien porteur de ce nom n'existe plus : le nom appartient maintenant à same_id
    return same_id or same_name or TrackedRepo()


@transaction.atomic
def sync_repos(raw_repos: list[dict]) -> int:
    """Insère ou met à jour les repos, puis écarte ceux que GitHub ne renvoie plus ; renvoie le nombre traité."""
    if not raw_repos:
        return 0  # réponse vide = anomalie (jeton, panne) : ne surtout pas conclure que tout a disparu
    for r in raw_repos:
        repo = _find(r)
        repo.github_id = r["id"]
        repo.full_name = r["full_name"]
        repo.description = r.get("description") or ""
        repo.language = r.get("language") or ""
        repo.is_private = r["private"]
        repo.is_archived = r["archived"]
        repo.open_issues = r["open_issues_count"]
        repo.pushed_at = _parse_date(r.get("pushed_at"))
        repo.missing_since = None
        repo.save()
    _retire_missing({r["id"] for r in raw_repos})
    return len(raw_repos)


def _retire_missing(seen: set[int]) -> None:
    """Marque les dépôts absents de GitHub, et ne les supprime qu'après `MISSING_GRACE`.

    Le délai compte : un jeton qui perd l'accès aux dépôts privés les fait disparaître de la liste sans erreur, et une
    suppression immédiate ferait perdre leur rattachement aux projets.
    """
    now = timezone.now()
    missing = TrackedRepo.objects.exclude(github_id__in=seen, github_id__isnull=False)
    missing.filter(missing_since__isnull=True).update(missing_since=now)
    missing.filter(missing_since__lte=now - MISSING_GRACE).delete()


def compute_verdict(repo: TrackedRepo) -> str:
    if repo.missing_since:
        return TrackedRepo.Verdict.INTROUVABLE
    if repo.is_archived:
        return TrackedRepo.Verdict.A_ARCHIVER
    if repo.pushed_at is None:
        return TrackedRepo.Verdict.A_RELANCER
    age = datetime.now(UTC) - repo.pushed_at
    return TrackedRepo.Verdict.A_RELANCER if age > timedelta(days=INACTIVITY_DAYS) else TrackedRepo.Verdict.ACTIF


def repos_to_attach() -> QuerySet[TrackedRepo]:
    """Dépôts à proposer : présents sur GitHub, non archivés, sans projet et pas écartés à la main."""
    return TrackedRepo.objects.filter(
        project__isnull=True, dismissed=False, is_archived=False, missing_since__isnull=True
    )


def last_sync() -> datetime | None:
    return TrackedRepo.objects.filter(missing_since__isnull=True).aggregate(at=Max("synced_at"))["at"]


def create_projects(repos: QuerySet[TrackedRepo]) -> int:
    """Rattache chaque dépôt sans projet à un projet du même nom (créé au besoin) ; renvoie le nombre rattaché."""
    count = 0
    for repo in repos.filter(project__isnull=True):
        name = repo.full_name.split("/")[-1]
        repo.project, _ = Project.objects.get_or_create(name=name, defaults={"description": repo.description})
        repo.dismissed = False
        repo.save(update_fields=["project", "dismissed"])
        count += 1
    return count


class ProjectError(Exception):
    """Demande refusée. Le message est destiné à l'écran."""


@transaction.atomic
def add_project(name: str, description: str, technologies: list[str], repo_ids: list[int]) -> Project:
    """Crée un projet et lui rattache des dépôts libres. Sans technologies saisies : les langages de ces dépôts."""
    name = " ".join(name.replace("\x00", "").split())
    if not 2 <= len(name) <= 100:
        raise ProjectError("Le nom doit faire entre 2 et 100 caractères.")
    if Project.objects.filter(name__iexact=name).exists():
        raise ProjectError(f"Le projet « {name} » existe déjà.")
    repos = list(repos_to_attach().filter(pk__in=repo_ids))
    if len(repos) != len(set(repo_ids)):
        raise ProjectError("Un des dépôts est déjà rattaché à un projet : recharge la page.")
    wanted = [t.replace("\x00", "").strip()[:40] for t in technologies] or [repo.language for repo in repos]
    project = Project.objects.create(
        name=name,
        description=description.replace("\x00", "").strip()[:2000],
        technologies=list(dict.fromkeys(t for t in wanted if t))[:30],
    )
    TrackedRepo.objects.filter(pk__in=[repo.pk for repo in repos]).update(project=project)
    return project


def fetch_open_pull_requests(client: GitHubClient, owner: str) -> list[dict]:
    """PR ouvertes de tous les dépôts non archivés, en une recherche (1 000 au plus, limite de GitHub)."""
    query = f"is:pr is:open archived:false user:{owner}"
    items: list[dict] = []
    for page in range(1, 11):
        found = client.get("/search/issues", {"q": query, "per_page": 100, "page": page})
        if found.get("incomplete_results"):
            raise GitHubError(0, "recherche des PR incomplète")  # sinon des PR ouvertes disparaîtraient à tort
        items += found["items"]
        if len(items) >= found["total_count"] or not found["items"]:
            break
    return items


@transaction.atomic
def sync_pull_requests(raw: list[dict]) -> int:
    """Remplace la liste des PR ouvertes ; renvoie le nombre enregistré."""
    repos = {repo.full_name: repo for repo in TrackedRepo.objects.all()}
    pulls = {}
    for item in raw:
        repo = repos.get(item["repository_url"].split("/repos/", 1)[1])
        if repo:  # clé : la recherche peut renvoyer deux fois une PR si la liste bouge entre deux pages
            pulls[repo.pk, item["number"]] = PullRequest(
                repo=repo,
                number=item["number"],
                title=item["title"][:300],
                url=item["html_url"],
                author=(item.get("user") or {}).get("login", ""),
                is_draft=item.get("draft") or False,
                opened_at=_parse_date(item["created_at"]),
            )
    PullRequest.objects.all().delete()
    PullRequest.objects.bulk_create(pulls.values())
    return len(pulls)


def run_sync() -> int:
    count = sync_repos(fetch_repos(settings.GITHUB_OWNER, settings.GITHUB_TOKEN))
    sync_pull_requests(fetch_open_pull_requests(GitHubClient(settings.GITHUB_TOKEN), settings.GITHUB_OWNER))
    return count
