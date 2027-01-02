"""Authenticated sharing owner receipts for multi-input Mark."""
import json
import io
import zipfile
from uuid import uuid4
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import OperationalError, connection
from django.db.models.fields.files import FieldFile
from django.test import TestCase, TransactionTestCase
from rest_framework.test import APIRequestFactory, force_authenticate

from sharing.inbound_bundle_services import receive_inbound_bundle
from sharing.inbound_models import InboundCapture, InboundCaptureBundle
from core.api.mark_intake_views import (
    PersonalMarkIntakeAPIView, PersonalMarkReceiptAPIView,
    SpaceMarkIntakeAPIView, SpaceMarkReceiptAPIView,
)
from organizations.models import Organization
from authorization.constants import SystemRoleCode
from authorization.services import grant_space_role


def pdf():
    return SimpleUploadedFile(
        "facture.pdf", b"%PDF-1.4\nrecu\n", content_type="application/pdf",
    )


def audio():
    return SimpleUploadedFile(
        "voix.m4a", b"\x00\x00\x00\x18ftypM4A " + b"\x00" * 64,
        content_type="audio/mp4",
    )


def browser_audio():
    # Browser MediaRecorder WebM + Opus starts with the EBML magic marker.
    return SimpleUploadedFile(
        "Audio-Mark-2026.webm", bytes.fromhex("1a45dfa3") + b"\x00" * 128,
        content_type="audio/webm",
    )



def photo(index):
    return SimpleUploadedFile(
        f"photo-{index}.jpg", bytes((0xff, 0xd8, 0xff)) + bytes([index]) * 64,
        content_type="image/jpeg",
    )


def text_document():
    return SimpleUploadedFile(
        "note.txt", b"Voici ma demande.", content_type="text/plain",
    )


def docx():
    payload = io.BytesIO()
    with zipfile.ZipFile(payload, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("word/document.xml", "<document/>")
    return SimpleUploadedFile(
        "lettre.docx", payload.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )

class MarkInboundBundleTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(
            username="mark-intake-user", email="mark-intake@test.local", password="test",
        )
        self.other = User.objects.create_user(
            username="mark-intake-other", email="mark-other@test.local", password="test",
        )
        self.factory = APIRequestFactory()
        self.collection = PersonalMarkIntakeAPIView.as_view()

    def _post(self, *, key=None, files=None, text="", links=None, actor=None):
        key = key or uuid4().hex
        request = self.factory.post(
            "/api/v1/me/mark/intake/",
            data={
                "request_key": key,
                "text": text,
                "links": json.dumps(links or []),
                "context": json.dumps({}),
                "files": list(files or []),
            },
            format="multipart",
        )
        force_authenticate(request, user=actor or self.user)
        return self.collection(request)

    def test_media_only_and_mixed_receive_real_private_captures(self):
        first = self._post(files=[audio()])
        self.assertEqual(first.status_code, 201)
        self.assertEqual(first.data["data"]["state"], "received")
        self.assertEqual(first.data["data"]["file_count"], 1)
        self.assertFalse(first.data["data"]["action_confirmed"])
        bundle = InboundCaptureBundle.objects.get(pk=first.data["data"]["receipt_id"])
        self.assertEqual(bundle.created_by, self.user)
        self.assertEqual(bundle.captures.count(), 1)
        self.assertEqual(bundle.captures.first().mime_type, "audio/mp4")

        mixed = self._post(
            text="Préparer ma demande", files=[pdf(), audio()],
            links=["https://example.org/une-page"],
        )
        self.assertEqual(mixed.status_code, 201)
        self.assertEqual(mixed.data["data"]["file_count"], 2)
        self.assertEqual(mixed.data["data"]["capture_count"], 4)
        self.assertEqual(InboundCaptureBundle.objects.count(), 2)

    def test_browser_media_recorder_webm_is_received_without_transcription(self):
        reply = self._post(files=[browser_audio()])
        self.assertEqual(reply.status_code, 201)
        self.assertEqual(reply.data["data"]["capture_count"], 1)
        self.assertEqual(reply.data["data"]["file_count"], 1)
        self.assertEqual(reply.data["data"]["processing_state"], "staged")
        self.assertFalse(reply.data["data"]["interpretation_confirmed"])
        self.assertFalse(reply.data["data"]["action_confirmed"])
        stored = InboundCapture.objects.get(
            pk=reply.data["data"]["captures"][0]["capture_id"],
        )
        self.assertEqual(stored.mime_type, "audio/webm")
        self.assertTrue(stored.file.name)
        self.assertEqual(stored.original_filename, "Audio-Mark-2026.webm")

    def test_five_photos_without_text_receive_one_complete_bundle(self):
        key = uuid4().hex
        first = self._post(key=key, files=[photo(n) for n in range(5)])
        self.assertEqual(first.status_code, 201)
        self.assertEqual(first.data["data"]["file_count"], 5)
        self.assertEqual(first.data["data"]["capture_count"], 5)
        self.assertFalse(first.data["data"]["action_confirmed"])
        retried = self._post(key=key, files=[photo(n) for n in range(5)])
        self.assertEqual(retried.status_code, 200)
        self.assertEqual(
            first.data["data"]["receipt_id"], retried.data["data"]["receipt_id"],
        )
        self.assertEqual(InboundCapture.objects.count(), 5)
        self.assertEqual(InboundCaptureBundle.objects.count(), 1)

    def test_docx_pdf_txt_and_image_audio_combinations(self):
        docs = self._post(files=[docx(), pdf(), text_document()])
        self.assertEqual(docs.status_code, 201)
        self.assertEqual(docs.data["data"]["file_count"], 3)
        mixed = self._post(
            text="Préparer la réservation",
            files=[photo(1), audio()],
            links=["https://example.org/inscription"],
        )
        self.assertEqual(mixed.status_code, 201)
        self.assertEqual(mixed.data["data"]["capture_count"], 4)
        self.assertCountEqual(
            [item["kind"] for item in mixed.data["data"]["captures"]],
            ["text", "url", "file", "file"],
        )
        self.assertEqual(mixed.data["data"]["file_count"], 2)
        self.assertEqual(InboundCaptureBundle.objects.count(), 2)

    def test_receipt_exposes_exact_private_staged_manifest_not_media_contents(self):
        result = self._post(
            text="Contenu personnel privé",
            files=[photo(2), audio()],
            links=["https://example.org/private-intention"],
        )
        self.assertEqual(result.status_code, 201)
        data = result.data["data"]
        self.assertEqual(data["capture_count"], 4)
        self.assertEqual(data["file_count"], 2)
        self.assertEqual(data["processing_state"], "staged")
        self.assertFalse(data["interpretation_confirmed"])
        self.assertFalse(data["action_confirmed"])
        self.assertCountEqual(
            [item["kind"] for item in data["captures"]],
            ["text", "url", "file", "file"],
        )
        files = [item for item in data["captures"] if item["kind"] == "file"]
        self.assertCountEqual(
            [item["filename"] for item in files],
            ["photo-2.jpg", "voix.m4a"],
        )
        self.assertTrue(all(item["status"] == "pending" for item in data["captures"]))
        self.assertTrue(all(item["capture_id"] for item in data["captures"]))
        serialized = json.dumps(data)
        self.assertNotIn("Contenu personnel privé", serialized)
        self.assertNotIn("example.org/private-intention", serialized)
        self.assertNotIn("sharing/inbound/", serialized)
        self.assertNotIn("download_url", serialized)

        request = self.factory.get(
            f"/api/v1/me/mark/intake/{data['receipt_id']}/",
        )
        force_authenticate(request, user=self.user)
        recovered = PersonalMarkReceiptAPIView.as_view()(
            request, receipt_id=data["receipt_id"],
        )
        self.assertEqual(recovered.status_code, 200)
        self.assertEqual(recovered.data["data"]["captures"], data["captures"])

    def test_recent_receipts_are_bounded_and_scoped_to_actor(self):
        for number in range(11):
            self.assertEqual(self._post(text=f"Requête {number}").status_code, 201)
        other = self._post(text="Autre Profil", actor=self.other)
        self.assertEqual(other.status_code, 201)
        request = self.factory.get("/api/v1/me/mark/intake/", {"recent": "1"})
        force_authenticate(request, user=self.user)
        response = self.collection(request)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["data"]["receipts"]), 10)
        self.assertTrue(response.data["data"]["has_more"])
        self.assertNotIn(
            other.data["data"]["receipt_id"],
            [row["receipt_id"] for row in response.data["data"]["receipts"]],
        )
        self.assertFalse(any(
            row["action_confirmed"] for row in response.data["data"]["receipts"]
        ))
        self.assertEqual(response["Cache-Control"], "private, no-store")

        request = self.factory.get("/api/v1/me/mark/intake/", {"recent": "1"})
        force_authenticate(request, user=self.other)
        response = self.collection(request)
        self.assertEqual(len(response.data["data"]["receipts"]), 1)
        self.assertFalse(response.data["data"]["has_more"])

    def test_retry_returns_same_receipt_and_rejects_changed_body(self):
        key = uuid4().hex
        first = self._post(key=key, files=[pdf()])
        second = self._post(key=key, files=[pdf()])
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.data["data"]["receipt_id"], second.data["data"]["receipt_id"])
        self.assertEqual(InboundCapture.objects.count(), 1)
        changed = self._post(key=key, files=[audio()])
        self.assertEqual(changed.status_code, 400)
        self.assertEqual(InboundCapture.objects.count(), 1)

    def test_unauthorized_and_foreign_receipts_do_not_leak(self):
        made = self._post(files=[pdf()])
        receipt_id = made.data["data"]["receipt_id"]
        get_view = PersonalMarkReceiptAPIView.as_view()
        request = self.factory.get(f"/api/v1/me/mark/intake/{receipt_id}/")
        force_authenticate(request, user=self.other)
        denied = get_view(request, receipt_id=receipt_id)
        self.assertEqual(denied.status_code, 404)

        request = self.factory.get("/api/v1/me/mark/intake/")
        force_authenticate(request, user=self.other)
        denied = self.collection(request)
        self.assertEqual(denied.status_code, 400)  # Missing request key.

    def test_receipt_lookup_by_stable_key(self):
        key = uuid4().hex
        made = self._post(key=key, files=[pdf()])
        request = self.factory.get(
            "/api/v1/me/mark/intake/", {"request_key": key},
        )
        force_authenticate(request, user=self.user)
        found = self.collection(request)
        self.assertEqual(found.data["data"]["receipt_id"], made.data["data"]["receipt_id"])

    def test_invalid_or_too_many_files_do_not_create_partial_receipt(self):
        result = self._post(files=[pdf(), SimpleUploadedFile(
            "bad.exe", b"malware", content_type="application/octet-stream",
        )])
        self.assertEqual(result.status_code, 400)
        self.assertFalse(InboundCaptureBundle.objects.exists())
        self.assertFalse(InboundCapture.objects.exists())
        result = self._post(files=[pdf() for _ in range(11)])
        self.assertEqual(result.status_code, 400)
        self.assertFalse(InboundCaptureBundle.objects.exists())

    def test_context_spoofing_and_private_links_are_rejected(self):
        self.assertEqual(
            self._post(links=["http://127.0.0.1/private"]).status_code,
            400,
        )
        request = self.factory.post("/api/v1/me/mark/intake/", data={
            "request_key": uuid4().hex,
            "text": "Une demande",
            "profile_id": "another-user",
        }, format="multipart")
        force_authenticate(request, user=self.user)
        self.assertEqual(self.collection(request).status_code, 400)
        self.assertFalse(InboundCaptureBundle.objects.exists())

    def test_space_receipt_requires_explicit_manage_authority(self):
        space = Organization.objects.create(
            name="Collectif de production", slug="collectif-mark-test",
            created_by=self.user,
        )
        grant_space_role(
            profile=self.user, space=space,
            role=SystemRoleCode.SPACE_OWNER, granted_by=self.user,
        )
        path = f"/api/v1/organizations/workspaces/{space.slug}/mark/intake/"
        view = SpaceMarkIntakeAPIView.as_view()
        request = self.factory.post(
            path, data={
                "request_key": uuid4().hex,
                "text": "",
                "links": "[]",
                "context": "{}",
                "files": [pdf()],
            }, format="multipart",
        )
        force_authenticate(request, user=self.user)
        response = view(request, slug=space.slug)
        self.assertEqual(response.status_code, 201)
        receipt_id = response.data["data"]["receipt_id"]
        bundle = InboundCaptureBundle.objects.get(pk=receipt_id)
        self.assertEqual(bundle.space, space)
        self.assertFalse(response.data["data"]["action_confirmed"])

        recent_request = self.factory.get(path, {"recent": "1"})
        force_authenticate(recent_request, user=self.user)
        recent = view(recent_request, slug=space.slug)
        self.assertEqual(recent.status_code, 200)
        self.assertEqual(
            [row["receipt_id"] for row in recent.data["data"]["receipts"]],
            [receipt_id],
        )
        personal_request = self.factory.get(
            "/api/v1/me/mark/intake/", {"recent": "1"},
        )
        force_authenticate(personal_request, user=self.user)
        personal = self.collection(personal_request)
        self.assertEqual(personal.data["data"]["receipts"], [])

        foreign_recent = self.factory.get(path, {"recent": "1"})
        force_authenticate(foreign_recent, user=self.other)
        denied_recent = view(foreign_recent, slug=space.slug)
        self.assertIn(denied_recent.status_code, (403, 404))

        foreign = self.factory.post(
            path, data={
                "request_key": uuid4().hex,
                "text": "Contenu privé",
            }, format="multipart",
        )
        force_authenticate(foreign, user=self.other)
        denied = view(foreign, slug=space.slug)
        self.assertIn(denied.status_code, (403, 404))

        lookup = SpaceMarkReceiptAPIView.as_view()
        foreign_lookup = self.factory.get(path + receipt_id + "/")
        force_authenticate(foreign_lookup, user=self.other)
        denied = lookup(foreign_lookup, slug=space.slug, receipt_id=receipt_id)
        self.assertIn(denied.status_code, (403, 404))

    def test_owner_service_normalizes_omitted_links_but_rejects_invalid_types(self):
        key = uuid4().hex
        first, created = receive_inbound_bundle(
            actor=self.user, request_key=key, text="Mon document",
        )
        self.assertTrue(created)
        self.assertEqual(first.links, [])
        repeated, created = receive_inbound_bundle(
            actor=self.user, request_key=key, text="Mon document", links=[],
        )
        self.assertFalse(created)
        self.assertEqual(first.pk, repeated.pk)
        for invalid in ("", {}, (), 0, [123]):
            with self.subTest(invalid=invalid), self.assertRaises(ValidationError):
                receive_inbound_bundle(
                    actor=self.user, request_key=uuid4().hex,
                    text="Mon document", links=invalid,
                )
        self.assertEqual(InboundCaptureBundle.objects.count(), 1)

    def test_empty_request_is_not_a_receipt(self):
        self.assertEqual(self._post().status_code, 400)
        self.assertFalse(InboundCaptureBundle.objects.exists())


class MarkInboundBundleTransactionTests(TransactionTestCase):
    """Real commits: file staging must not prolong SQLite write locks."""

    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="mark-intake-transaction", password="test",
        )

    def test_media_is_staged_before_the_database_transaction(self):
        save = FieldFile.save
        writes = []

        def checked_save(field, *args, **kwargs):
            self.assertFalse(connection.in_atomic_block)
            result = save(field, *args, **kwargs)
            writes.append((field.storage, field.name))
            return result

        with patch.object(FieldFile, "save", checked_save):
            receipt, created = receive_inbound_bundle(
                actor=self.user, request_key=uuid4().hex, files=[pdf(), audio()],
            )
        self.assertTrue(created)
        self.assertEqual(receipt.captures.count(), 2)
        self.assertEqual(len(writes), 2)
        self.assertTrue(all(storage.exists(name) for storage, name in writes))

    def test_transient_sqlite_writer_lock_retries_without_restaging(self):
        if connection.vendor != "sqlite":
            self.skipTest("SQLite-specific writer lock; PostgreSQL concurrency is tested independently.")
        save = InboundCaptureBundle.save
        attempts = 0

        def transient_lock(instance, *args, **kwargs):
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise OperationalError("database is locked")
            return save(instance, *args, **kwargs)

        with patch.object(InboundCaptureBundle, "save", transient_lock):
            receipt, created = receive_inbound_bundle(
                actor=self.user, request_key=uuid4().hex, files=[pdf()],
            )
        self.assertTrue(created)
        self.assertEqual(attempts, 2)
        self.assertEqual(InboundCapture.objects.count(), 1)
        self.assertEqual(receipt.captures.count(), 1)

    def test_permanent_database_lock_removes_uncommitted_private_file(self):
        save = FieldFile.save
        staged = []

        def collect_save(field, *args, **kwargs):
            result = save(field, *args, **kwargs)
            staged.append((field.storage, field.name))
            return result

        with patch.object(FieldFile, "save", collect_save), patch.object(
            InboundCaptureBundle, "save",
            side_effect=OperationalError("database is locked"),
        ):
            with self.assertRaises(OperationalError):
                receive_inbound_bundle(
                    actor=self.user, request_key=uuid4().hex, files=[pdf()],
                )
        self.assertEqual(len(staged), 1)
        self.assertFalse(staged[0][0].exists(staged[0][1]))
        self.assertFalse(InboundCaptureBundle.objects.exists())
        self.assertFalse(InboundCapture.objects.exists())
