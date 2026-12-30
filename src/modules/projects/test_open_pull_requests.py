"""PR ouvertes : recopie de la recherche GitHub."""

from unittest import mock

from django.test import TestCase

from core.github import GitHubError

from .models import PullRequest, TrackedRepo
from .services import fetch_open_pull_requests, sync_pull_requests


def item(number: int, repo: str = "NizardV/demo", **extra) -> dict:
    return {
        "number": number,
        "repository_url": f"https://api.github.com/repos/{repo}",
        "title": f"PR {number}",
        "html_url": f"https://github.com/{repo}/pull/{number}",
        "user": {"login": "dependabot[bot]"},
        "draft": False,
        "created_at": "2026-12-01T10:00:00Z",
    } | extra


class SyncPullRequestsTests(TestCase):
    def setUp(self):
        TrackedRepo.objects.create(full_name="NizardV/demo")

    def test_la_liste_est_remplacee(self):
        self.assertEqual(sync_pull_requests([item(1), item(2)]), 2)
        self.assertEqual(sync_pull_requests([item(2, title="Nouveau titre")]), 1)
        self.assertEqual(PullRequest.objects.get().title, "Nouveau titre")

    def test_depot_inconnu_doublon_et_compte_supprime(self):
        self.assertEqual(sync_pull_requests([item(1, user=None), item(1, user=None), item(3, "NizardV/autre")]), 1)
        self.assertEqual(PullRequest.objects.get().author, "")


class FetchTests(TestCase):
    def test_toutes_les_pages_sont_lues(self):
        client = mock.Mock()
        client.get.side_effect = [
            {"total_count": 2, "items": [item(1)]},
            {"total_count": 2, "items": [item(2)]},
        ]
        self.assertEqual([i["number"] for i in fetch_open_pull_requests(client, "NizardV")], [1, 2])

    def test_reponse_incomplete_refusee(self):
        client = mock.Mock()
        client.get.return_value = {"total_count": 0, "incomplete_results": True, "items": []}
        with self.assertRaises(GitHubError):
            fetch_open_pull_requests(client, "NizardV")
