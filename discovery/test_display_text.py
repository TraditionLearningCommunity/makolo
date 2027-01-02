from django.template.loader import render_to_string
from django.test import SimpleTestCase, RequestFactory

from .display_text import opportunity_display_text
from .views import _web_discovery_card


class DiscoveryDisplayTextTests(SimpleTestCase):
    def test_repeated_heading_only_is_removed_without_editing_owner_facts(self):
        data = {
            "identity": {
                "family": "service_activity",
                "candidate_key": "service_activity:example",
                "resource": {"kind": "activity", "id": "example"},
                "occurrence": None,
            },
            "representation": {
                "title": "Atelier de formation",
                "summary": "Atelier de formation : Session ouverte.",
                "kind": "service",
            },
            "detail": {"description": "Atelier de formation\nSession ouverte. Matériel fourni."},
            "owner": {"display_name": "Organisateur"},
            "saved": {"state": "not_saved"},
            "capabilities": ["view"],
            "links": {"web": "/atelier/", "detail": "/api/detail/"},
        }
        card = _web_discovery_card(data)
        self.assertEqual(card.title, "Atelier de formation")
        self.assertEqual(card.summary, "Session ouverte.")
        self.assertEqual(card.description, "Session ouverte. Matériel fourni.")
        self.assertEqual(data["representation"]["summary"], "Atelier de formation : Session ouverte.")
        self.assertEqual(data["detail"]["description"], "Atelier de formation\nSession ouverte. Matériel fourni.")

    def test_heading_prefix_in_real_sentence_is_preserved_and_distinct_facts_retained(self):
        self.assertEqual(
            opportunity_display_text("Atelier", "Atelier de peinture demain.", "Matériel fourni."),
            ("Atelier de peinture demain.", "Atelier de peinture demain.\n\nMatériel fourni."),
        )
        self.assertEqual(opportunity_display_text("Atelier", "Atelier", "Atelier"), ("", ""))
        self.assertEqual(opportunity_display_text("Atelier", "", "Une session utile."), ("Une session utile.", "Une session utile."))

    def test_long_summary_without_detail_remains_available_when_expanded(self):
        text = "Une information publique. " * 20
        summary, detail = opportunity_display_text("Atelier", text, "")
        self.assertEqual(summary, text.strip())
        self.assertEqual(detail, summary)
        card = {
            "title": "Atelier",
            "candidate_key": "service_activity:example",
            "summary": summary,
            "description": detail,
            "url": "/atelier/",
            "representation": {"kind": "service"},
        }
        html = render_to_string("discovery/_universal_card.html", {"card": card, "request": RequestFactory().get("/")})
        self.assertIn("group-open:block", html)
        self.assertEqual(html.count(text.strip()), 2)
        self.assertIn("Voir plus", html)

    def test_authorized_web_action_visibly_names_owner_action_on_compact_view(self):
        card = {
            "title": "Atelier",
            "actions": {"primary": {"enabled": True, "url": "/owner/start/", "label": "Commencer", "icon": "play"}},
        }
        html = render_to_string("discovery/_action_bar.html", {"card": card})
        self.assertIn('href="/owner/start/"', html)
        self.assertIn('<span class="min-w-0 break-words">Commencer</span>', html)
        self.assertNotIn('<span class="sr-only sm:not-sr-only">Commencer</span>', html)
        self.assertNotIn("/owner/start/", render_to_string("discovery/_action_bar.html", {"card": card, "discovery_space": True}))
