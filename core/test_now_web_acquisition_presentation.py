from django.template.loader import render_to_string
from django.test import SimpleTestCase

from core.home_views import _now_web_context


class NowAcquisitionPresentationTests(SimpleTestCase):
    def home(self, *, coverage, state="more", items=()):
        return _now_web_context({
            "items": list(items),
            "actor_attention_state": "unknown" if not items else "active",
            "selection": {"state": "partial" if coverage != "complete" else "ready"},
            "freshness": {"state": "fresh"},
            "terminal": {"state": "ok"},
            "coverage_state": coverage,
            "coverage_scope": {"kind":"owner_traversal", "started_at":"2026-12-31T12:00:00Z"},
            "continuation": {"state": state, "token": "opaque-next" if state == "more" else None},
        })

    def test_empty_partial_window_keeps_continuation(self):
        home = self.home(coverage="partial")
        fragment = render_to_string("core/_now_page_fragment.html", {"home": home})
        footer = render_to_string("core/_now_continuation_footer.html", {"home": home})
        self.assertIn('data-next-token="opaque-next"', fragment)
        self.assertIn('data-coverage="partial"', fragment)
        self.assertIn('data-state="more"', footer)
        self.assertNotIn("Vous avez tout vu.", footer)
        self.assertFalse(home.all_clear)

    def test_finish_message_requires_complete_coverage(self):
        item = {"id": "real-id", "human_context": "Situation"}
        for coverage in ("partial", "unknown", "complete"):
            home = self.home(coverage=coverage, state="end", items=[item])
            footer = render_to_string("core/_now_continuation_footer.html", {"home": home})
            self.assertEqual("Vous avez tout vu." in footer, coverage == "complete")

    def test_partial_coverage_cannot_claim_calm_even_with_stale_empty_metadata(self):
        home = _now_web_context({
            "items": [], "actor_attention_state": "calm",
            "selection": {"state": "empty"}, "terminal": {"state": "empty"},
            "freshness": {"state": "fresh"}, "coverage_state": "partial",
            "continuation": {"state": "end", "token": None},
        })
        self.assertFalse(home.all_clear)
