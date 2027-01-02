from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from activities.models import Activity
from journeys.collaboration_models import JourneyStep, JourneyArtifactSensitivity
from journeys.collaboration_services import create_artifact
from journeys.models import Journey, JourneyStatus, WorkflowKind

BODY = "Notes privées de recette : <img src=x onerror=alert(1)> — texte, pas HTML."


def _valid_pdf():
    """Small actual one-page PDF; no external assets or dependencies."""
    stream = b"BT /F1 18 Tf 32 100 Td (Recette Now) Tj ET\n"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 240 160] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"endstream",
    ]
    data = b"%PDF-1.4\n"
    offsets = [0]
    for number, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data += str(number).encode() + b" 0 obj\n" + obj + b"\nendobj\n"
    xref = len(data)
    data += b"xref\n0 6\n0000000000 65535 f \n"
    for offset in offsets[1:]:
        data += f"{offset:010d} 00000 n \n".encode()
    return data + f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()



class NowMediaEntryTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username="media-owner", email="media-owner@example.test",
                                             password="Local-Media-Test-Only")
        self.other = User.objects.create_user(username="media-other", email="media-other@example.test",
                                              password="Local-Media-Test-Only")
        activity = Activity.objects.create(created_by=self.user, owner_profile=self.user, title="Préparer le dossier")
        self.journey = Journey.objects.create(
            initiated_by=self.user, beneficiary=self.user, activity=activity,
            workflow=WorkflowKind.REGISTRATION, status=JourneyStatus.APPROVED,
        )
        self.step = JourneyStep.objects.create(
            journey=self.journey, title="Vérifier le document", position=10,
            is_required=True, due_at=timezone.now() + timedelta(minutes=30), created_by=self.user,
        )
        self.doc = create_artifact(journey=self.journey, step=self.step, uploaded_by=self.user,
            kind="other", title="Document de préparation",
            uploaded_file=SimpleUploadedFile("notes.txt", BODY.encode(), content_type="text/plain"))
        self.pdf = create_artifact(journey=self.journey, step=self.step, uploaded_by=self.user,
            kind="other", title="PDF de préparation",
            uploaded_file=SimpleUploadedFile("note.pdf", _valid_pdf(), content_type="application/pdf"))
        self.restricted = create_artifact(journey=self.journey, step=self.step, uploaded_by=self.user,
            kind="other", title="SECRET RESTREINT",
            sensitivity=JourneyArtifactSensitivity.RESTRICTED,
            uploaded_file=SimpleUploadedFile("secret.txt", b"RESTREINT", content_type="text/plain"))

    def path(self, artifact):
        return reverse("personal-projections:now-journey-artifact-media", kwargs={"artifact_id": artifact.pk})

    def test_actual_now_projection_reader_and_private_owner_gate(self):
        self.client.force_login(self.user)
        data = self.client.get(reverse("personal-projections:now")).json()["data"]
        bindings = [binding for item in data["items"] for binding in item.get("media_bindings", ())]
        refs = {binding["resource_ref"] for binding in bindings}
        self.assertIn(f"journey_artifact:{self.doc.pk}", refs)
        self.assertIn(f"journey_artifact:{self.pdf.pk}", refs)
        self.assertNotIn(f"journey_artifact:{self.restricted.pk}", refs)
        page = self.client.get(reverse("core:participant-home"))
        self.assertContains(page, f'data-now-text-preview="{self.path(self.doc)}?view=text"')
        self.assertContains(page, f'href="{self.path(self.pdf)}"')
        self.assertNotContains(page, "<iframe")
        self.assertNotContains(page, "SECRET RESTREINT")
        self.assertIn("frame-src 'none'", page["Content-Security-Policy"])
        self.assertEqual(page["X-Frame-Options"], "DENY")
        doc = self.client.get(self.path(self.doc), {"view": "text"}, HTTP_ACCEPT="*/*")
        self.assertEqual(doc.status_code, 200)
        self.assertEqual(doc.content.decode(), BODY)
        self.assertEqual(doc["Cache-Control"], "private, no-store")
        self.assertEqual(doc["Content-Type"], "text/plain; charset=utf-8")
        pdf = self.client.get(self.path(self.pdf))
        self.assertEqual(pdf.status_code, 200)
        self.assertEqual(pdf["Content-Disposition"], "inline")
        self.assertEqual(b"".join(pdf.streaming_content), _valid_pdf())
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.path(self.doc), {"view": "text"}, HTTP_ACCEPT="*/*").status_code, 404)
        self.assertEqual(self.client.get(self.path(self.pdf)).status_code, 404)
