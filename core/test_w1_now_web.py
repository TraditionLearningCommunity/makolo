from django.test import SimpleTestCase

from core.home_views import _now_web_context
from core.api.personal_projections import _now_dimension, _now_response_type
from preparation.contextual_actions import ContextualActionability, ContextualDeadlineState


def _response(**overrides):
    response = {
        "surface": "now_me",
        "freshness": {"state": "fresh", "observed_at": "2026-10-06T11:35:00Z"},
        "selection": {"state": "ready", "reason": None},
        "actor_attention_state": "active",
        "items": [],
        "continuation": None,
        "terminal": {"state": "ok", "message": None},
    }
    response.update(overrides)
    return response


class NowWebPresentationTests(SimpleTestCase):
    def test_shared_server_fixture_preserves_S1_to_S5_parity(self):
        import json
        from pathlib import Path

        fixture_file = (
            Path(__file__).resolve().parent.parent
            / "mobile/test/fixtures/now_s1_s5_contract.json"
        )
        fixture = json.loads(fixture_file.read_text(encoding="utf-8"))
        expected = ("meaning", "media", "action", "waiting", "composition")
        actual = tuple(
            _now_web_context({**fixture, "items": [item]}).primary_attention.topology
            for item in fixture["items"]
        )
        self.assertEqual(actual, expected)

    def test_s3_web_owner_action_requires_exact_path_and_permission_contract(self):
        from uuid import uuid4
        from django.urls import reverse

        owner_id = uuid4()
        url = reverse(
            "recognition_api:redemption-decision",
            kwargs={"redemption_id": owner_id, "decision": "accept"},
        )
        item = {
            "id": "now:consent",
            "human_context": "Reconnaissance",
            "source": {"kind": "recognition_redemption", "id": str(owner_id)},
            "business_actions": [{
                "capability": "accept",
                "label": "Accepter",
                "href": url,
                "interaction_depth": "direct_now",
                "confirmation_required": True,
            }],
        }
        home = _now_web_context(_response(items=[item]))
        self.assertEqual(home.primary_attention.direct_actions[0]["url"], url)
        item["business_actions"][0]["href"] = "/api/v1/unrelated/"
        self.assertEqual(_now_web_context(_response(items=[item])).primary_attention.direct_actions, ())
        item["business_actions"][0]["href"] = url
        item["business_actions"][0]["confirmation_required"] = False
        self.assertEqual(_now_web_context(_response(items=[item])).primary_attention.direct_actions, ())

    def test_s3_ticket_actions_use_only_their_exact_owner_api_routes(self):
        from uuid import uuid4
        from django.urls import reverse

        owner_id = uuid4()
        for kind, capability, route in (
            ("waitlist", "accept", "ticket-waitlist-accept"),
            ("waitlist", "leave", "ticket-waitlist-leave"),
            ("ticket_transfer", "accept", "ticket-transfers-accept"),
            ("ticket_transfer", "decline", "ticket-transfers-decline"),
        ):
            with self.subTest(kind=kind, capability=capability):
                url = reverse(route, kwargs={"pk": owner_id})
                action = {
                    "capability": capability,
                    "href": url,
                    "interaction_depth": "direct_now",
                    "confirmation_required": True,
                }
                item = {
                    "id": "decision",
                    "source": {"kind": kind, "id": str(owner_id)},
                    "business_actions": [action],
                }
                view = _now_web_context(_response(items=[item])).primary_attention
                self.assertEqual(view.direct_actions[0]["url"], url)
                action["href"] = url + "?unsafe=1"
                view = _now_web_context(_response(items=[item])).primary_attention
                self.assertEqual(view.direct_actions, ())

    def test_s4_web_horizon_only_formats_owner_supplied_datetime(self):
        item = {
            "id": "now:wait",
            "human_context": "Démarche",
            "response": {"type": "wait"},
            "horizon": {
                "type": "temporal",
                "at": "2026-10-09T09:00:00Z",
                "state": "due_today",
            },
        }
        view = _now_web_context(_response(items=[item])).primary_attention
        self.assertTrue(view.horizon.startswith("Échéance : "))
        item["horizon"] = {"type": "temporal", "state": "unknown"}
        self.assertEqual(_now_web_context(_response(items=[item])).primary_attention.horizon, "")

    def test_s4_only_admits_current_owner_waiting(self):
        from types import SimpleNamespace

        def action(kind, context, deadline):
            return SimpleNamespace(
                kind=kind,
                identity=SimpleNamespace(context_type=context),
                actionability=ContextualActionability.WAITING,
                deadline_state=deadline,
            )

        due = action("readiness.waiting", "journey", ContextualDeadlineState.DUE_TODAY)
        future = action("readiness.waiting", "journey", ContextualDeadlineState.FUTURE)
        unrelated = action("readiness.waiting", "dossier", ContextualDeadlineState.DUE_TODAY)
        self.assertEqual(_now_dimension(due), "waiting")
        self.assertEqual(_now_response_type("waiting"), "wait")
        self.assertIsNone(_now_dimension(future))
        self.assertIsNone(_now_dimension(unrelated))

    def test_empty_items_do_not_create_a_calm_claim(self):
        home = _now_web_context(_response())

        self.assertFalse(home.all_clear)
        self.assertFalse(home.is_calm)
        self.assertFalse(home.is_unavailable)

    def test_calm_requires_explicit_server_attention_and_terminal_states(self):
        home = _now_web_context(
            _response(
                actor_attention_state="calm",
                selection={"state": "empty", "reason": "no_current_attention_needed"},
                terminal={"state": "empty", "message": "Tout est en ordre. ✓"},
            )
        )

        self.assertTrue(home.all_clear)
        self.assertEqual(home.terminal_message, "Tout est en ordre. ✓")

    def test_partial_items_preserve_server_order_and_semantics(self):
        home = _now_web_context(
            _response(
                selection={"state": "partial", "reason": "owner_temporarily_missing"},
                items=[
                    {
                        "id": "now:first",
                        "key": "legacy-first",
                        "human_context": "Visa Canada",
                        "state": "journey.step.required",
                        "state_meaning": "Le certificat doit être transmis.",
                        "why_now": {
                            "reason": "deadline.due_today",
                            "meaning": "La fenêtre ferme aujourd’hui.",
                        },
                        "consequence": {"effect": "La demande peut rester bloquée."},
                        "turn": {"type": "profile"},
                        "response": {"type": "act", "label": "Vérifier et envoyer"},
                        "links": {"web": "/journeys/visa/"},
                    },
                    {
                        "id": "now:second",
                        "key": "legacy-second",
                        "title": "Comprendre le changement",
                        "response": {"type": "understand", "label": "Voir le détail"},
                        "links": {"detail": "/changes/2/"},
                    },
                ],
            )
        )

        self.assertTrue(home.is_partial)
        self.assertEqual(home.primary_attention.identity, "now:first")
        self.assertEqual(home.primary_attention.why_now, "La fenêtre ferme aujourd’hui.")
        self.assertEqual(
            home.primary_attention.consequence,
            "La demande peut rester bloquée.",
        )
        self.assertEqual(home.primary_attention.action_label, "Vérifier et envoyer")
        self.assertEqual(home.primary_attention.url, "/journeys/visa/")
        self.assertEqual([item.identity for item in home.action_items], ["now:second"])
        self.assertIsNone(home.primary_action)

    def test_machine_codes_and_unknown_consequence_are_not_presented_as_copy(self):
        home = _now_web_context(
            _response(
                items=[
                    {
                        "id": "now:unknown-consequence",
                        "key": "legacy-unknown-consequence",
                        "title": "Préparation",
                        "state": "requirement.pending",
                        "state_meaning": "Une préparation reste nécessaire.",
                        "why_now": {
                            "reason": "requirement.current",
                            "meaning": "Cette préparation est requise maintenant.",
                        },
                        "consequence": {
                            "state": "unknown",
                            "effect": "Ce texte ne doit pas être présenté.",
                        },
                        "response": {"type": "understand", "label": "Comprendre"},
                    }
                ]
            )
        )

        self.assertEqual(home.primary_attention.state, "Une préparation reste nécessaire.")
        self.assertEqual(
            home.primary_attention.why_now,
            "Cette préparation est requise maintenant.",
        )
        self.assertEqual(home.primary_attention.consequence, "")

    def test_wait_is_explicit_and_never_inferred_from_state(self):
        pending = _now_web_context(
            _response(items=[{
                "id": "waiting", "title": "Demande", "state": "waiting",
                "state_meaning": "La demande est en cours.",
                "response": {"type": "wait"},
                "turn": {"label": "Fournisseur"},
                "horizon": {"text": "Jusqu'à sa réponse"},
            }])
        ).primary_attention
        self.assertEqual(pending.topology, "waiting")
        self.assertEqual(pending.horizon, "Jusqu'à sa réponse")
        no_contract = _now_web_context(
            _response(items=[{
                "id": "not-wait", "title": "Demande", "state": "waiting",
            }])
        ).primary_attention
        self.assertEqual(no_contract.topology, "meaning")

    def test_media_is_access_denied_by_default(self):
        from uuid import uuid4
        identifier = str(uuid4())
        path = f"/api/v1/me/now/media/journey-artifacts/{identifier}/"
        valid = {
            "resource_ref": f"journey_artifact:{identifier}", "url": path,
            "authorized": True, "kind": "pdf", "purpose": "understand",
            "label": "Document autorisé",
        }
        item = {
            "id": "media", "title": "Certificat", "state_meaning": "Disponible",
            "media_bindings": [
                {**valid, "authorized": False, "label": "Document privé"},
                {**valid, "resource_ref": "proof:visible", "label": "Autre référence"},
                valid,
            ],
        }
        view = _now_web_context(_response(items=[item])).primary_attention
        self.assertEqual(view.topology, "media")
        self.assertEqual(view.media_labels, ("Document autorisé",))
        self.assertEqual(len(view.inline_media), 1)
        # A forged binding must not upgrade an admitted secondary resource
        # merely because both entries happen to carry the same URL.
        item["media_bindings"] = [
            {**valid, "purpose": "prepare"},
            {**valid, "resource_ref": f"journey_artifact:{uuid4()}",
             "presentation_rank": "primary"},
        ]
        view = _now_web_context(_response(items=[item])).primary_attention
        self.assertEqual(view.topology, "meaning")
        self.assertEqual(len(view.inline_media), 1)

    def test_relation_without_owner_consequence_cannot_dominate(self):
        item = {
            "id": "relation", "title": "Conflit",
            "state_meaning": "Deux engagements",
            "relation_members": [{"id": "a"}, {"id": "b"}],
            "relations": [{"summary": "Même heure", "kind": "conflict",
                           "member_ids": ["a", "b"]}],
            "response": {"type": "decide"},
        }
        view = _now_web_context(_response(items=[item])).primary_attention
        self.assertEqual(view.topology, "meaning")
        item["why_now"] = {"meaning": "Ils commencent ensemble"}
        item["consequence"] = {"effect": "Une présence simultanée est impossible"}
        view = _now_web_context(_response(items=[item])).primary_attention
        self.assertEqual(view.topology, "composition")
        item["relations"][0]["member_ids"] = ["a", "external"]
        view = _now_web_context(_response(items=[item])).primary_attention
        self.assertEqual(view.topology, "meaning")

    def test_inline_reader_is_first_party_and_owner_authorized_only(self):
        from uuid import uuid4

        artifact_id = str(uuid4())
        safe = f"/api/v1/me/now/media/journey-artifacts/{artifact_id}/"
        item = {
            "id": "now:media",
            "title": "Pièce liée à la démarche",
            "media_bindings": [
                {"resource_ref": f"journey_artifact:{artifact_id}", "authorized": False,
                 "kind": "pdf", "url": safe},
                {"resource_ref": f"journey_artifact:{artifact_id}", "authorized": True,
                 "kind": "image", "url": "https://external.invalid/private.jpg"},
                {"resource_ref": f"journey_artifact:{artifact_id}", "authorized": True,
                 "kind": "pdf", "url": "/api/v1/me/now/media/journey-artifacts/../"},
                {"resource_ref": f"journey_artifact:{uuid4()}", "authorized": True,
                 "kind": "pdf", "url": safe, "label": "Autre dossier"},
                {"resource_ref": f"journey_artifact:{artifact_id}", "authorized": True,
                 "kind": "pdf", "url": safe, "label": "Document autorisé"},
            ],
        }
        view = _now_web_context(_response(items=[item])).primary_attention
        self.assertEqual(
            view.inline_media,
            ({"url": safe, "download_url": safe, "kind": "pdf", "label": "Document autorisé"},),
        )

    def test_inline_document_only_accepts_bounded_text_preview(self):
        from uuid import uuid4

        identifier = str(uuid4())
        path = f"/api/v1/me/now/media/journey-artifacts/{identifier}/"
        item = {
            "id": "now:doc",
            "title": "Document",
            "media_bindings": [
                {"resource_ref": f"journey_artifact:{identifier}", "authorized": True,
                 "kind": "document", "url": path + "?view=text",
                 "download_url": path},
                {"resource_ref": f"journey_artifact:{identifier}", "authorized": True,
                 "kind": "document", "url": path + "?view=admin"},
            ],
        }
        view = _now_web_context(_response(items=[item])).primary_attention
        self.assertEqual(len(view.inline_media), 1)
        self.assertEqual(view.inline_media[0]["url"], path + "?view=text")
        self.assertEqual(view.inline_media[0]["download_url"], path)

    def test_missing_selection_is_unavailable_instead_of_calm(self):
        home = _now_web_context({"items": []})

        self.assertTrue(home.is_unavailable)
        self.assertFalse(home.all_clear)

    def test_stale_is_kept_distinct_from_server_partial(self):
        home = _now_web_context(
            _response(freshness={"state": "stale", "observed_at": None})
        )

        self.assertTrue(home.is_stale)
        self.assertFalse(home.is_partial)
