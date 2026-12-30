import io
import json
from unittest import mock

from django.test import TestCase, override_settings

from core import ai_budget
from core.llm import GeminiClient, LLMBudgetError
from core.models import AIUsage


@override_settings(AI_DAILY_BUDGET=0.01, AI_INPUT_PRICE=0.30, AI_OUTPUT_PRICE=2.50)
class BudgetTests(TestCase):
    def call(self):
        body = {
            "candidates": [{"content": {"parts": [{"text": "ok"}]}}],
            "usageMetadata": {"promptTokenCount": 10_000, "candidatesTokenCount": 2_000, "thoughtsTokenCount": 1_000},
        }
        client = GeminiClient("cle", "gemini-test", budget=ai_budget)
        with mock.patch("urllib.request.urlopen", return_value=io.BytesIO(json.dumps(body).encode())) as sent:
            try:
                client.generate(system="s", user="u")
            finally:
                self.sent = sent.called

    def test_la_depense_est_comptee_puis_plafonnee(self):
        self.call()  # 0,003 $ lus + 0,0075 $ écrits (réflexion comprise)
        self.assertAlmostEqual(ai_budget.spent_today(), 0.0105)
        with self.assertRaises(LLMBudgetError):
            self.call()
        self.assertFalse(self.sent)  # aucun appel n'est parti
        self.assertEqual(AIUsage.objects.get().calls, 1)
