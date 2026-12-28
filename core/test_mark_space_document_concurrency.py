"""PostgreSQL integration of repeated collective Mark confirmation."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection, close_old_connections
from django.test import TransactionTestCase

from authorization.constants import SystemRoleCode
from authorization.services import grant_space_role
from organizations.models import Organization
from sharing.document_services import absorb_capture_into_space_document
from sharing.inbound_bundle_services import receive_inbound_bundle
from sharing.inbound_models import InboundCapture, InboundCaptureStatus
from space_assets.models import SpaceDocument, SpaceDocumentVersion


class MarkSpaceDocumentConcurrencyTests(TransactionTestCase):
    """Two confirmations against the same original owner receipt."""

    def test_racing_explicit_confirmations_keep_one_document(self):
        if connection.vendor != "postgresql":
            self.skipTest("Requires actual PostgreSQL row locking.")
        actor = get_user_model().objects.create_user(
            username="mark-racing-owner", password="synthetic-recipe-only",
        )
        space = Organization.objects.create(
            name="Space Mark concurrency", slug="mark-racing-space", created_by=actor,
        )
        grant_space_role(
            profile=actor, space=space, role=SystemRoleCode.SPACE_OWNER,
            granted_by=actor,
        )
        contents = b"Document de recette concurrente"
        receipt, created = receive_inbound_bundle(
            actor=actor, space=space, request_key=uuid4().hex,
            files=[SimpleUploadedFile("proof.txt", contents, content_type="text/plain")],
        )
        self.assertTrue(created)
        capture = receipt.captures.get()
        barrier = Barrier(2)
        self.assertEqual(SpaceDocument.objects.filter(space=space).count(), 0)

        def submit():
            close_old_connections()
            try:
                local_actor = get_user_model().objects.get(pk=actor.pk)
                local_space = Organization.objects.get(pk=space.pk)
                barrier.wait(timeout=10)
                document = absorb_capture_into_space_document(
                    actor=local_actor, space=local_space, receipt_id=receipt.pk,
                    capture_id=capture.pk,
                )
                return document.pk
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=2) as workers:
            a, b = [workers.submit(submit) for _ in range(2)]
            self.assertEqual(a.result(timeout=30), b.result(timeout=30))
        capture.refresh_from_db()
        self.assertEqual(capture.status, InboundCaptureStatus.ABSORBED)
        self.assertFalse(capture.file)
        self.assertEqual(SpaceDocument.objects.filter(space=space).count(), 1)
        self.assertEqual(SpaceDocumentVersion.objects.filter(document__space=space).count(), 1)
        self.assertEqual(InboundCapture.objects.filter(pk=capture.pk).count(), 1)
        version = SpaceDocumentVersion.objects.get(document_id=capture.absorbed_space_document_id)
        with version.file.open("rb") as stored:
            self.assertEqual(stored.read(), contents)
