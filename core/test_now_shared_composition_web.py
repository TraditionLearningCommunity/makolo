"""NOW-M3–M6 rendering: a situation can compose independent motifs."""
from django.template.loader import render_to_string
from django.test import SimpleTestCase
from types import SimpleNamespace


class SharedNowCompositionTests(SimpleTestCase):
    def item(self, **overrides):
        item = dict(
            identity="combined-now", context_label="Déplacement",
            topology="media", response_type="wait", state="Démarche ouverte",
            turn="Réponse du prestataire", horizon="Demain",
            why_now="Départ prochain", consequence="Préparation nécessaire",
            relation_summaries=("Deux créneaux",),
            relation_members=({"label": "Premier"}, {"label": "Second"}),
            inline_media=(
                {"kind": "image", "url": "/image/", "label": "Photo"},
                {"kind": "audio", "url": "/audio/", "label": "Audio"},
                {"kind": "pdf", "url": "/pdf/", "label": "Document"},
            ),
            url="/owner/", action_label="Ouvrir la démarche",
        )
        item.update(overrides)
        return SimpleNamespace(**item)

    def test_media_wait_and_composition_are_not_mutually_exclusive(self):
        html = render_to_string("core/_now_stream_items.html", {"items": [self.item()]})
        for text in (
            'data-now-image', '<audio', 'href="/pdf/"', 'Réponse du prestataire',
            'Demain', 'Deux créneaux', 'Premier', 'Second',
            'aria-label="Approfondir : Déplacement"', 'href="/owner/"',
            'data-now-response="wait"',
        ):
            self.assertIn(text, html)
        self.assertEqual(html.count('class="mk-now-n2-trigger mk-action-button mk-disclosure-trigger"'), 1)
        self.assertIn('aria-controls="now-n2-focus" aria-expanded="false"', html)
        self.assertEqual(html.count('data-now-image aria-label'), 1)
        self.assertNotIn("Lire dans Makolo", html)

    def test_plain_meaning_does_not_get_artificial_media_or_buttons(self):
        item = self.item(topology="meaning", response_type="", url=None,
                         inline_media=(), relation_summaries=(), relation_members=(),
                         why_now="", consequence="", horizon="", turn="")
        html = render_to_string("core/_now_stream_items.html", {"items": [item]})
        self.assertIn("Démarche ouverte", html)
        self.assertNotIn("data-now-image", html)
        self.assertNotIn("data-now-focus-trigger", html)
        self.assertNotIn("mk-disclosure-trigger", html)
        self.assertNotIn("mk-now-business-actions", html)
        self.assertNotIn("mk-now-unit__monitor", html)

    def test_domain_actions_preserve_distinct_destinations(self):
        item = self.item(response_type="act", domain_actions=(
            {"url": "/first/", "label": "Préparer"},
            {"url": "/second/", "label": "Contrôler"},
        ))
        html = render_to_string("core/_now_stream_items.html", {"items": [item]})
        self.assertIn('href="/first/"', html)
        self.assertIn('href="/second/"', html)
        self.assertNotIn('href="/owner/"', html)
