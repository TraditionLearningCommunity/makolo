"""MC3 synthetic restoration fixture for the Journey Artifact owner."""
import hashlib
import json
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, override_settings
from django.urls import reverse
from django.utils import timezone

from activities.models import Activity, Occurrence
from authorization.constants import SystemRoleCode
from authorization.services import grant_activity_role
from journeys.collaboration_models import (
    JourneyArtifact, JourneyArtifactKind, JourneyArtifactSensitivity, JourneyArtifactStatus,
    JourneyAssignment, JourneyAssignmentResponsibility, JourneyAssignmentStatus, JourneyStepKind,
)
from journeys.collaboration_services import (
    artifact_for_download, assign_journey, create_artifact, create_artifact_version,
    create_step, end_journey_assignment,
)
from journeys.models import Journey, JourneyStatus, WorkflowKind
from journeys.storage import PrivateArtifactStorage
from organizations.models import Organization


def _metadata(item):
    return {
        "id": str(item.pk), "store": "private_media", "name": item.file.name,
        "sha256": item.content_hash, "size": item.size, "mime": item.mime_type,
        "journey": str(item.journey_id), "step": str(item.step_id),
        "beneficiary": str(item.journey.beneficiary_id), "activity": str(item.journey.activity_id),
        "uploader": str(item.uploaded_by_id), "title": item.title, "kind": item.kind,
        "version": item.version, "supersedes": str(item.supersedes_id or ""),
        "status": item.status, "sensitivity": item.sensitivity,
        "uploaded_at": item.uploaded_at.isoformat(),
    }


def _read_export(profile, item, confirm=False):
    client = Client()
    client.force_login(profile)
    url = reverse("journeys:artifact-download", kwargs={"artifact_id": item.pk})
    response = client.get(url, {"confirm": "1"} if confirm else {})
    try:
        return (
            response.status_code, response.get("Cache-Control"),
            response.get("X-Content-Type-Options"),
            b"".join(response.streaming_content) if response.streaming else None,
        )
    finally:
        response.close()


def verify_journey_artifact_manifest(manifest_path, root):
    root = Path(root).resolve()
    assert settings.IS_TEST
    assert Path(settings.MEDIA_ROOT).resolve() == root / "media"
    entries = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    assert len(entries) == 3
    user = get_user_model()
    beneficiary = user.objects.get(username="mc3-art-beneficiary")
    manager = user.objects.get(username="mc3-art-manager")
    ended = user.objects.get(username="mc3-art-ended")
    outsider = user.objects.get(username="mc3-art-outsider")
    for row in entries:
        item = JourneyArtifact.objects.select_related("journey", "step").get(pk=row["id"])
        assert _metadata(item) == row
        assert dict(JourneyAssignment.objects.filter(journey=item.journey).values_list(
            "profile__username", "status",
        )) == {manager.username: JourneyAssignmentStatus.ACTIVE, ended.username: JourneyAssignmentStatus.ENDED}
        assert not (root / "media" / item.file.name).exists()
        assert Path(item.file.storage.path(item.file.name)).resolve() == (
            root / row["store"] / row["name"]
        ).resolve()
        try:
            item.file.url
        except ValueError:
            pass
        else:
            raise AssertionError("Journey Artifact private storage has a URL.")
        with item.file.open("rb") as stream:
            body = stream.read()
        assert len(body) == row["size"] and hashlib.sha256(body).hexdigest() == row["sha256"]
        # Case consultation authority is not equivalent to export authority.
        for actor in (beneficiary, manager):
            assert artifact_for_download(actor=actor, artifact_id=item.pk).pk == item.pk
        for actor in (ended, outsider):
            try:
                artifact_for_download(actor=actor, artifact_id=item.pk)
            except PermissionDenied:
                pass
            else:
                raise AssertionError("Case authority was unexpectedly retained.")
        for actor in (manager, ended, outsider):
            code, _, _, downloaded = _read_export(actor, item, confirm=True)
            assert code == 403 and downloaded is None
        if item.status == JourneyArtifactStatus.SUPERSEDED or item.sensitivity == JourneyArtifactSensitivity.RESTRICTED:
            code, _, _, downloaded = _read_export(beneficiary, item, confirm=True)
            assert code == 403 and downloaded is None
        else:
            # Real warning first, then explicit confirmation. No assumed export permission.
            code, _, _, downloaded = _read_export(beneficiary, item)
            assert code == 200 and downloaded is None
            assert _read_export(beneficiary, item, confirm=True) == (200, "private, no-store", "nosniff", body)
    actual = {p.relative_to(root / "private_media").as_posix()
              for p in (root / "private_media").rglob("*") if p.is_file()}
    assert actual == {row["name"] for row in entries}
    assert Client().get("/api/v1/readiness/").json() == {"status": "ready"}
    return len(entries)


@contextmanager
def synthetic_journey_artifact_fixture(test, source, manifest_path):
    with override_settings(MEDIA_ROOT=source / "media"):
        storage = PrivateArtifactStorage()
        test.assertEqual(Path(storage.location), source / "private_media")
        with patch.object(JourneyArtifact._meta.get_field("file"), "storage", storage):
            user = get_user_model()
            owner, beneficiary, manager, ended, outsider = [
                user.objects.create_user(username="mc3-art-" + role, email=role + "@example.test")
                for role in ("owner", "beneficiary", "manager", "ended", "outsider")
            ]
            space = Organization.objects.create(name="Synthetic MC3 Journey", created_by=owner)
            activity = Activity.objects.create(space=space, created_by=owner, title="Synthetic case")
            for profile in (owner, manager, ended):
                grant_activity_role(
                    profile=profile, activity=activity, role_code=SystemRoleCode.ACTIVITY_LOCAL_MANAGER,
                    granted_by=owner, source="mc3-artifact-lab",
                )
            occurrence = Occurrence.objects.create(
                activity=activity, label="Synthetic date",
                start_at=timezone.now() + timedelta(days=4),
            )
            journey = Journey.objects.create(
                initiated_by=beneficiary, beneficiary=beneficiary, activity=activity,
                occurrence=occurrence, workflow=WorkflowKind.RESERVATION,
                status=JourneyStatus.CONFIRMED,
            )
            active = assign_journey(
                journey=journey, profile=manager, responsibility=JourneyAssignmentResponsibility.LEAD,
                assigned_by=owner, is_primary=True,
            )
            former = assign_journey(
                journey=journey, profile=ended, responsibility=JourneyAssignmentResponsibility.SUPPORT,
                assigned_by=owner,
            )
            step = create_step(journey=journey, title="Synthetic documents", kind=JourneyStepKind.DOCUMENT, created_by=manager)

            def upload(label):
                return SimpleUploadedFile("fixture.pdf", ("%PDF-1.4\nMC3 synthetic " + label + "\n%%EOF\n").encode(), content_type="application/pdf")

            first = create_artifact(
                journey=journey, step=step, uploaded_file=upload("initial"),
                uploaded_by=beneficiary, kind=JourneyArtifactKind.CV, title="Synthetic CV",
            )
            current = create_artifact_version(artifact=first, uploaded_file=upload("current"), uploaded_by=beneficiary)
            restricted = create_artifact(
                journey=journey, step=step, uploaded_file=upload("restricted"),
                uploaded_by=beneficiary, kind=JourneyArtifactKind.CERTIFICATE,
                title="Synthetic restricted document", sensitivity=JourneyArtifactSensitivity.RESTRICTED,
            )
            first.refresh_from_db()
            test.assertEqual(first.status, JourneyArtifactStatus.SUPERSEDED)
            test.assertEqual(current.supersedes_id, first.pk)
            test.assertEqual(current.version, 2)
            test.assertEqual(active.status, JourneyAssignmentStatus.ACTIVE)
            test.assertEqual(artifact_for_download(actor=ended, artifact_id=current.pk).pk, current.pk)
            end_journey_assignment(assignment=former, actor=owner)
            manifest = [_metadata(item) for item in (first, current, restricted)]
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            test.assertEqual(verify_journey_artifact_manifest(manifest_path, source), 3)
            yield manifest
