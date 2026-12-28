from datetime import timedelta
from uuid import uuid4

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from activities.models import Activity, ActivityStatus, Occurrence, OccurrenceStatus
from authorization.constants import SystemRoleCode
from authorization.services import grant_space_role, revoke_all_space_mandates
from journeys.models import Journey, JourneyStatus, WorkflowKind
from journeys.collaboration_models import JourneyArtifact, JourneyNote
from organizations.models import Organization
from recognition.models import RecognitionRedemption, RewardDefinition, RewardKind
from recognition.services import get_or_create_account


@override_settings(
    MAKOLO_MARK_AUDIO_TRANSCRIBER="",
    MAKOLO_PUBLIC_BASE_URL="https://makolo.example",
)
class MarkReceiptContinuationTests(TestCase):
    def setUp(self):
        self.profile = User.objects.create_user(
            username="mark-recipient", email="mark-recipient@example.test",
            password="example-test-only",
        )
        self.other = User.objects.create_user(
            username="mark-stranger", email="mark-stranger@example.test",
            password="example-test-only",
        )
        self.client = APIClient()
        self.client.force_authenticate(self.profile)
        activity = Activity.objects.create(
            title="Démarche de test", created_by=self.other,
            owner_profile=self.other, status=ActivityStatus.PUBLISHED,
        )
        Occurrence.objects.create(activity=activity, start_at=timezone.now() + timedelta(days=1),
                                  status=OccurrenceStatus.SCHEDULED)
        self.journey = Journey.objects.create(
            initiated_by=self.profile, beneficiary=self.profile, activity=activity,
            workflow=WorkflowKind.SERVICE, status=JourneyStatus.DRAFT,
        )
        self.foreign_journey = Journey.objects.create(
            initiated_by=self.other, beneficiary=self.other, activity=activity,
            workflow=WorkflowKind.SERVICE, status=JourneyStatus.DRAFT,
        )
        self.space = Organization.objects.create(
            name="Mark Space", slug="mark-space", created_by=self.profile,
        )
        grant_space_role(profile=self.profile, space=self.space,
                         role=SystemRoleCode.SPACE_OWNER, granted_by=self.profile)

    def intake(self, *, space=None):
        import json
        url = "https://makolo.example" + reverse(
            "discovery:possibility-detail",
            kwargs={"family": "activity", "item_id": self.journey.activity_id},
        )
        path = (
            f"/api/v1/organizations/workspaces/{space.slug}/mark/intake/"
            if space else "/api/v1/me/mark/intake/"
        )
        response = self.client.post(path, {
            "request_key": uuid4().hex, "text": "Mon texte privé",
            "links": json.dumps([url, "https://external.example/private"]),
            "files": [
                SimpleUploadedFile("notes.txt", b"Contenu de test", content_type="text/plain"),
                SimpleUploadedFile("voix.wav", b"RIFF\x04\x00\x00\x00WAVE", content_type="audio/wav")
            ],
        }, format="multipart")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertFalse(response.data["data"]["action_confirmed"])
        receipt_id = response.data["data"]["receipt_id"]
        return path + receipt_id + "/", response.data["data"]

    def test_receipt_inspection_and_download_without_provider(self):
        path, ordinary = self.intake()
        self.assertNotIn("inspection", ordinary)
        self.assertNotIn("Mon texte privé", str(ordinary))
        inspected = self.client.get(path, {"inspect": 1})
        self.assertEqual(inspected.status_code, 200, inspected.data)
        self.assertEqual(inspected["Cache-Control"], "private, no-store")
        self.assertFalse(inspected.data["data"]["action_confirmed"])
        inspection = inspected.data["data"]["inspection"]
        self.assertEqual(inspection["journeys"], [{"id": str(self.journey.pk), "label": "Démarche de test"}])
        file = next(item for item in inspection["items"] if item["filename"] == "notes.txt")
        self.assertEqual(file["text"], "Contenu de test")
        self.assertTrue(file["can_attach"])
        audio = next(item for item in inspection["items"] if item["filename"] == "voix.wav")
        self.assertNotIn("text", audio)
        self.assertFalse(audio["can_attach"])
        external = next(item for item in inspection["items"] if item.get("url", "").startswith("https://external"))
        self.assertIsNone(external["discovery"])
        exact = next(item for item in inspection["items"] if item.get("url", "").startswith("https://makolo"))
        self.assertEqual(exact["discovery"]["id"], str(self.journey.activity_id))
        self.assertEqual(self.client.get(exact["discovery"]["web"]).status_code, 200)
        download = self.client.get(path, {"download_capture": file["capture_id"]})
        self.assertEqual(download.status_code, 200)
        self.assertEqual(download["Cache-Control"], "private, no-store")
        self.assertEqual(b"".join(download.streaming_content), b"Contenu de test")

        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(path, {"inspect": 1}).status_code, 404)
        self.assertEqual(self.client.get(path, {"download_capture": file["capture_id"]}).status_code, 404)

    def test_attachment_requires_explicit_owned_destination_and_is_idempotent(self):
        path, ordinary = self.intake()
        file = next(item for item in ordinary["captures"] if item["filename"] == "notes.txt")
        self.assertFalse(JourneyArtifact.objects.filter(journey=self.journey).exists())
        params = {"action": "add_to_journey", "capture_id": file["capture_id"],
                  "journey_id": str(self.foreign_journey.pk)}
        self.assertEqual(self.client.post(path, params, format="json").status_code, 404)
        params["journey_id"] = str(self.journey.pk)
        first = self.client.post(path, params, format="json")
        self.assertEqual(first.status_code, 200, first.data)
        self.assertTrue(first.data["data"]["action_confirmed"])
        self.assertEqual(JourneyArtifact.objects.filter(journey=self.journey).count(), 1)
        again = self.client.post(path, params, format="json")
        self.assertEqual(again.status_code, 200, again.data)
        self.assertEqual(JourneyArtifact.objects.filter(journey=self.journey).count(), 1)
        inspection = self.client.get(path, {"inspect": 1}).data["data"]["inspection"]
        added = next(item for item in inspection["items"] if item["capture_id"] == file["capture_id"])
        self.assertEqual(added["journey_id"], str(self.journey.pk))
        self.assertFalse(added["can_attach"])
        other = self.client.post(path, {**params, "journey_id": str(self.foreign_journey.pk)}, format="json")
        self.assertEqual(other.status_code, 400)

    def test_collective_receipt_cannot_escape_to_personal_capture(self):
        path, ordinary = self.intake(space=self.space)
        inspected = self.client.get(path, {"inspect": 1})
        self.assertEqual(inspected.status_code, 200, inspected.data)
        self.assertEqual(inspected.data["data"]["inspection"]["journeys"], [])
        self.assertFalse(any(item["can_attach"] for item in inspected.data["data"]["inspection"]["items"]))
        capture_id = ordinary["captures"][0]["capture_id"]
        self.assertEqual(self.client.get("/api/v1/me/mark/intake/" + ordinary["receipt_id"] + "/", {"inspect": 1}).status_code, 404)
        self.client.force_authenticate(None)
        self.client.force_login(self.profile)
        self.assertEqual(self.client.get(reverse("sharing:inbound-detail", kwargs={"capture_id": capture_id})).status_code, 404)
        self.assertEqual(self.client.post(reverse("sharing:inbound-absorb", kwargs={"capture_id": capture_id}), {"journey_id": self.journey.pk}).status_code, 404)
        self.assertFalse(JourneyArtifact.objects.filter(journey=self.journey).exists())
        self.assertFalse(JourneyNote.objects.filter(journey=self.journey).exists())
        grant_space_role(profile=self.other, space=self.space, role=SystemRoleCode.SPACE_OWNER, granted_by=self.profile)
        revoke_all_space_mandates(profile=self.profile, space=self.space, actor=self.profile)
        self.client.force_authenticate(self.profile)
        self.assertIn(self.client.get(path, {"inspect": 1}).status_code, (403, 404))
        self.assertIn(self.client.get(path, {"download_capture": capture_id}).status_code, (403, 404))

    def test_space_document_absorption_is_owner_backed_and_idempotent(self):
        from sharing.inbound_models import InboundCapture, InboundCaptureStatus
        from space_assets.models import SpaceDocument, SpaceDocumentVisibility

        path, receipt = self.intake(space=self.space)
        inspection = self.client.get(path, {"inspect": 1}).data["data"]["inspection"]
        item = next(i for i in inspection["items"] if i["filename"] == "notes.txt")
        audio = next(i for i in inspection["items"] if i["mime_type"].startswith("audio/"))
        self.assertTrue(item["can_save_space_document"])
        self.assertFalse(item["can_attach"])
        self.assertFalse(audio["can_save_space_document"])
        self.assertFalse(SpaceDocument.objects.filter(space=self.space).exists())
        payload = {"action": "save_space_document", "capture_id": item["capture_id"]}
        rejected = self.client.post(path, {**payload, "capture_id": audio["capture_id"]}, format="json")
        self.assertEqual(rejected.status_code, 400)
        self.assertEqual(self.client.post(path, {**payload, "space": "other"}, format="json").status_code, 400)
        first = self.client.post(path, payload, format="json")
        self.assertEqual(first.status_code, 200, first.data)
        second = self.client.post(path, payload, format="json")
        self.assertEqual(second.status_code, 200, second.data)
        self.assertEqual(first.data["data"], second.data["data"])
        doc = SpaceDocument.objects.get(space=self.space)
        self.assertEqual(doc.visibility, SpaceDocumentVisibility.RESTRICTED)
        self.assertEqual(doc.created_by_id, self.profile.pk)
        self.assertEqual(doc.versions.count(), 1)
        version = doc.versions.get()
        with version.file.open("rb") as file:
            self.assertEqual(file.read(), b"Contenu de test")
        capture = InboundCapture.objects.get(pk=item["capture_id"])
        self.assertEqual(capture.status, InboundCaptureStatus.ABSORBED)
        self.assertEqual(capture.absorbed_space_document_id, doc.pk)
        self.assertFalse(capture.file)
        updated = self.client.get(path, {"inspect": 1}).data["data"]["inspection"]
        final = next(i for i in updated["items"] if i["capture_id"] == item["capture_id"])
        self.assertEqual(final["space_document_id"], str(doc.pk))
        self.assertFalse(final["can_save_space_document"])
        self.assertFalse(final.get("can_download", False))
        self.client.force_authenticate(None)
        self.client.force_login(self.profile)
        detail = self.client.get(final["space_document_web"])
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, "notes.txt")
        self.client.force_authenticate(self.other)
        self.assertIn(self.client.post(path, payload, format="json").status_code, (403, 404))
        grant_space_role(profile=self.other, space=self.space,
                         role=SystemRoleCode.SPACE_OWNER, granted_by=self.profile)
        # Even another authorized manager cannot inspect another actor's private staging.
        self.assertEqual(self.client.post(path, payload, format="json").status_code, 404)
        revoke_all_space_mandates(profile=self.profile, space=self.space, actor=self.profile)
        self.client.force_authenticate(self.profile)
        self.assertIn(self.client.post(path, payload, format="json").status_code, (403, 404))
        # The original receipt can expire without making a collective capture personal.
        capture.bundles.all().delete()
        self.client.force_authenticate(None)
        self.client.force_login(self.profile)
        self.assertEqual(self.client.get(reverse("sharing:inbound-detail", kwargs={"capture_id": capture.pk})).status_code, 404)
        self.assertEqual(SpaceDocument.objects.filter(space=self.space).count(), 1)

    def _reference_receipt(self, references, *, space=None):
        import json
        base = (f"/api/v1/organizations/workspaces/{space.slug}/mark/intake/"
                if space else "/api/v1/me/mark/intake/")
        response = self.client.post(base, {
            "request_key": uuid4().hex, "links": json.dumps(references),
        }, format="multipart")
        self.assertEqual(response.status_code, 201, response.data)
        result = response.data["data"]
        path = base + result["receipt_id"] + "/"
        inspected = self.client.get(path, {"inspect": 1})
        self.assertEqual(inspected.status_code, 200, inspected.data)
        return path, inspected.data["data"]["inspection"]["items"]

    def test_exact_owner_references_and_explicit_journey_dossier_link(self):
        from objectives.models import DossierJourneyLink, DossierLifecycle
        from objectives.services import create_dossier, create_project, set_dossier_lifecycle
        from sharing.inbound_models import InboundCapture, InboundCaptureStatus

        dossier = create_dossier(actor=self.profile, owner_profile=self.profile, title="Dossier personnel")
        closed = create_dossier(actor=self.profile, owner_profile=self.profile, title="Fermé")
        set_dossier_lifecycle(actor=self.profile, dossier=closed, lifecycle=DossierLifecycle.CANCELLED)
        project = create_project(actor=self.profile, owner_profile=self.profile, title="Projet personnel")
        other = create_dossier(actor=self.other, owner_profile=self.other, title="Dossier étranger")
        local = "https://makolo.example"
        def url(name, pk, field="pk"):
            return local + reverse(name, kwargs={field: pk})
        journey_url = url("core:participant-journey-detail", self.journey.pk)
        refs = [journey_url,
                url("objectives:dossier-detail", dossier.pk, "dossier_id"),
                url("objectives:project-detail", project.pk, "project_id"),
                url("core:participant-journey-detail", self.foreign_journey.pk),
                url("objectives:dossier-detail", other.pk, "dossier_id"),
                journey_url.replace("makolo.example", "foreign.example")]
        path, items = self._reference_receipt(refs)
        indexed = {item["url"]: item for item in items}
        self.assertEqual(indexed[refs[0]]["owner_reference"]["kind"], "journey")
        self.assertEqual(indexed[refs[1]]["owner_reference"]["kind"], "dossier")
        self.assertEqual(indexed[refs[2]]["owner_reference"]["kind"], "project")
        for reference in refs[3:]:
            self.assertNotIn("owner_reference", indexed[reference])
        self.assertFalse(DossierJourneyLink.objects.filter(journey=self.journey).exists())
        capture = indexed[refs[0]]
        self.assertEqual([d["id"] for d in capture["dossier_continuations"]["choices"]], [str(dossier.pk)])
        self.assertEqual(capture["dossier_continuations"]["linked"], [])
        payload = {"action": "link_journey_to_dossier", "capture_id": capture["capture_id"], "dossier_id": str(dossier.pk)}
        self.assertEqual(self.client.post(path, {**payload, "dossier_id": str(other.pk)}, format="json").status_code, 404)
        self.assertEqual(self.client.post(path, {**payload, "dossier_id": str(closed.pk)}, format="json").status_code, 400)
        self.assertEqual(self.client.post(path, {**payload, "capture_id": indexed[refs[3]]["capture_id"]}, format="json").status_code, 404)
        self.assertEqual(self.client.post(path, {**payload, "journey_id": str(self.foreign_journey.pk)}, format="json").status_code, 400)
        first = self.client.post(path, payload, format="json")
        second = self.client.post(path, payload, format="json")
        self.assertEqual(first.status_code, 200, first.data)
        self.assertEqual(second.data["data"], first.data["data"])
        link = DossierJourneyLink.objects.get(dossier=dossier, journey=self.journey, is_active=True)
        self.assertEqual(first.data["data"]["link_id"], str(link.pk))
        self.assertEqual(InboundCapture.objects.get(pk=capture["capture_id"]).status, InboundCaptureStatus.PENDING)
        self.assertFalse(JourneyNote.objects.filter(journey=self.journey).exists())
        again = self.client.get(path, {"inspect": 1}).data["data"]["inspection"]["items"]
        updated = next(i for i in again if i["capture_id"] == capture["capture_id"])
        self.assertEqual(updated["dossier_continuations"]["choices"], [])
        self.assertEqual(updated["dossier_continuations"]["linked"][0]["id"], str(dossier.pk))
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.post(path, payload, format="json").status_code, 404)

    def test_space_exact_objective_references_stay_in_selected_owner(self):
        from objectives.services import create_dossier, create_project
        dossier = create_dossier(actor=self.profile, owning_space=self.space, title="Dossier collectif")
        project = create_project(actor=self.profile, owning_space=self.space, title="Projet collectif")
        personal = create_dossier(actor=self.profile, owner_profile=self.profile, title="Dossier personnel")
        local = "https://makolo.example"
        refs = [
            local + reverse("objectives:dossier-detail", kwargs={"dossier_id": dossier.pk}),
            local + reverse("objectives:project-detail", kwargs={"project_id": project.pk}),
            local + reverse("objectives:dossier-detail", kwargs={"dossier_id": personal.pk}),
            local + reverse("core:participant-journey-detail", kwargs={"pk": self.journey.pk}),
        ]
        path, items = self._reference_receipt(refs, space=self.space)
        indexed = {item["url"]: item for item in items}
        for reference in refs[:2]:
            self.assertIn("context=space&space=mark-space", indexed[reference]["owner_reference"]["web"])
            self.assertNotIn("dossier_continuations", indexed[reference])
        for reference in refs[2:]:
            self.assertNotIn("owner_reference", indexed[reference])
        self.assertEqual(self.client.post(path, {
            "action": "link_journey_to_dossier", "capture_id": indexed[refs[3]]["capture_id"], "dossier_id": str(dossier.pk),
        }, format="json").status_code, 400)

    def test_malformed_mark_api_input_does_not_raise_500(self):
        path = reverse("personal-mark:mark")
        response = self.client.post(path, {"input": {"kind": "text", "value": ""}}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_recognition_confirmation_web_real_owner_and_retry(self):
        account = get_or_create_account(profile=self.profile)
        account.points_balance = 100
        account.lifetime_earned = 100
        account.save(update_fields=["points_balance", "lifetime_earned", "updated_at"])
        reward = RewardDefinition.objects.create(
            code="web-mark-reward", version=1, name="Récompense Web",
            kind=RewardKind.OTHER, points_cost=20, beneficiary_allowed=True,
            fulfillment={"owner_domain": "isolated-test"},
        )
        self.client.force_authenticate(None)
        self.client.force_login(self.profile)
        url = reverse("core:makolo-mark")
        params = {"intent": "Utilise cette récompense",
                  "selected_kind": "recognition_reward", "selected_id": str(reward.pk)}
        proposal = self.client.post(url, params)
        self.assertEqual(proposal.status_code, 200)
        self.assertContains(proposal, "Confirmer cette utilisation")
        self.assertFalse(RecognitionRedemption.objects.filter(owner_account=account).exists())
        params.update(confirm_code="redeem_recognition", confirm_target_id=str(reward.pk),
                      idempotency_key=uuid4().hex)
        self.assertEqual(self.client.post(url, params).status_code, 302)
        self.assertEqual(self.client.post(url, params).status_code, 302)
        self.assertEqual(RecognitionRedemption.objects.filter(owner_account=account).count(), 1)
        account.refresh_from_db()
        self.assertEqual(account.points_balance, 80)

    def test_space_beneficiary_journey_file_continuation(self):
        from services.models import ServiceDetails, ServiceKind
        from sharing.inbound_models import InboundCapture, InboundCaptureStatus
        from space_assets.models import SpaceDocument

        service = ServiceDetails.objects.create(activity=self.journey.activity,
                                                service_kind=ServiceKind.APPLICATION_SUPPORT)
        start = reverse("organizations_api:workspace-service-applicant-start",
                        kwargs={"slug": self.space.slug, "pk": service.pk})
        started = self.client.post(start, {"objective": "Demande collective"},
                                   format="json", HTTP_IDEMPOTENCY_KEY=uuid4().hex)
        self.assertEqual(started.status_code, 201, started.data)
        journey = Journey.objects.get(pk=started.data["journey"]["id"])
        other_space = Organization.objects.create(name="Autre Espace", slug="mark-foreign-space", created_by=self.profile)
        grant_space_role(profile=self.profile, space=other_space, role=SystemRoleCode.SPACE_OWNER,
                         granted_by=self.profile)
        foreign = Journey.objects.create(initiated_by=self.profile, beneficiary_space=other_space,
                                       activity=service.activity, workflow=WorkflowKind.SERVICE, status=JourneyStatus.DRAFT)
        path, _ = self.intake(space=self.space)
        inspection = self.client.get(path, {"inspect": 1}).data["data"]["inspection"]
        self.assertEqual(inspection["journeys"], [{"id": str(journey.pk), "label": journey.activity.title}])
        file = next(i for i in inspection["items"] if i["filename"] == "notes.txt")
        self.assertTrue(file["can_attach"])
        self.assertTrue(file["can_save_space_document"])
        for item in inspection["items"]:
            if item is not file:
                self.assertFalse(item["can_attach"])
        self.assertFalse(JourneyArtifact.objects.filter(journey=journey).exists())
        payload = {"action": "add_to_journey", "capture_id": file["capture_id"], "journey_id": str(journey.pk)}
        for rejected in [self.journey, self.foreign_journey, foreign]:
            self.assertEqual(self.client.post(path, {**payload, "journey_id": str(rejected.pk)},
                                              format="json").status_code, 404)
        text = next(i for i in inspection["items"] if i["kind"] == "text")
        self.assertEqual(self.client.post(path, {**payload, "capture_id": text["capture_id"]},
                                          format="json").status_code, 400)
        first = self.client.post(path, payload, format="json")
        self.assertEqual(first.status_code, 200, first.data)
        self.assertEqual(self.client.post(path, payload, format="json").data["data"], first.data["data"])
        artifact = JourneyArtifact.objects.get(journey=journey)
        self.assertEqual(first.data["data"]["artifact_id"], str(artifact.pk))
        self.assertEqual(artifact.sensitivity, "sensitive")
        with artifact.file.open("rb") as stream:
            self.assertEqual(stream.read(), b"Contenu de test")
        self.assertFalse(JourneyNote.objects.filter(journey=journey).exists())
        capture = InboundCapture.objects.get(pk=file["capture_id"])
        self.assertEqual(capture.status, InboundCaptureStatus.ABSORBED)
        self.assertFalse(capture.file)
        self.assertFalse(SpaceDocument.objects.filter(space=self.space).exists())
        item = next(i for i in self.client.get(path, {"inspect": 1}).data["data"]["inspection"]["items"]
                    if i["capture_id"] == file["capture_id"])
        self.assertEqual(item["space_journey_id"], str(journey.pk))
        self.assertFalse(item["can_save_space_document"])
        self.assertFalse(item["can_attach"])
        listing = reverse("organizations_api:workspace-beneficiary-artifacts",
                          kwargs={"slug": self.space.slug, "journey_id": journey.pk})
        owner_read = self.client.get(listing)
        self.assertEqual(owner_read.status_code, 200, owner_read.data)
        self.assertEqual([x["id"] for x in owner_read.data["artifacts"]], [str(artifact.pk)])
        # Owner forbids OTHER export; Mark does not bypass that rule.
        self.assertIsNone(owner_read.data["artifacts"][0]["links"]["download"])
        from django.test import Client
        web_client = Client()
        web_client.force_login(self.profile)
        web_url = reverse("organizations:space-beneficiary-journey",
                          kwargs={"slug": self.space.slug, "journey_id": journey.pk})
        self.assertEqual(item["space_journey_web"], web_url)
        page = web_client.get(web_url)
        self.assertContains(page, artifact.title)
        self.assertContains(page, "Demande collective")
        self.assertContains(page, "Revenir à Mark")
        self.assertNotContains(page, artifact.file.name)
        self.assertNotContains(page, owner_read.data["artifacts"][0]["id"] + "/download/")
        self.assertIn("no-store", page["Cache-Control"])
        JourneyArtifact.objects.create(
            journey=journey, uploaded_by=self.other, title="Pièce réservée au prestataire",
            file=artifact.file.name, size=artifact.size, mime_type=artifact.mime_type,
            content_hash=artifact.content_hash, sensitivity="restricted",
        )
        # The canonical T34B policy allows a current SPACE_MANAGE holder
        # to read restricted artifact metadata, but not an activity manager.
        self.assertContains(web_client.get(web_url), "Pièce réservée au prestataire")
        grant_space_role(profile=self.other, space=self.space, role=SystemRoleCode.ACTIVITY_MANAGER,
                         granted_by=self.profile)
        lower_authority = Client()
        lower_authority.force_login(self.other)
        self.assertContains(lower_authority.get(web_url), artifact.title)
        self.assertNotContains(lower_authority.get(web_url), "Pièce réservée au prestataire")
        revoke_all_space_mandates(profile=self.other, space=self.space, actor=self.profile)
        self.assertEqual(web_client.get(reverse(
            "organizations:space-beneficiary-journey",
            kwargs={"slug": other_space.slug, "journey_id": journey.pk})).status_code, 404)
        intruder = Client()
        intruder.force_login(self.other)
        self.assertEqual(intruder.get(web_url).status_code, 404)

        self.assertEqual(self.client.post(path, {"action": "save_space_document", "capture_id": file["capture_id"]},
                                          format="json").status_code, 400)
        grant_space_role(profile=self.other, space=self.space, role=SystemRoleCode.SPACE_OWNER,
                         granted_by=self.profile)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.post(path, payload, format="json").status_code, 404)
        revoke_all_space_mandates(profile=self.profile, space=self.space, actor=self.profile)
        self.client.force_authenticate(self.profile)
        self.assertIn(self.client.post(path, payload, format="json").status_code, (403, 404))
        self.assertEqual(web_client.get(web_url).status_code, 404)
        capture.bundles.all().delete()
        self.client.force_authenticate(None)
        self.client.force_login(self.profile)
        self.assertEqual(self.client.get(reverse("sharing:inbound-detail", kwargs={"capture_id": capture.pk})).status_code, 404)
