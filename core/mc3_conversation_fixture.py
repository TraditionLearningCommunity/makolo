"""Synthetic MC3 restoration fixture for Conversation-owned attachments."""
import hashlib
import json
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, override_settings
from django.urls import reverse

from activities.models import Activity
from authorization.constants import SystemRoleCode
from authorization.services import grant_activity_role
from conversations.audience_models import ConversationAudienceRuleKind, ConversationAudienceRuleOperation
from conversations.audience_services import add_audience_rule, create_audience_set
from conversations.core_models import ConversationContextKind
from conversations.media_models import ConversationAttachmentKind, ConversationPointAttachment
from conversations.media_services import create_point_attachment
from conversations.models import ConversationParticipation
from conversations.point_models import (
    ConversationPointKind, ConversationPointResponseMode, ConversationResponseVisibility,
)
from conversations.point_services import create_point, submit_point_response
from conversations.services import activate_participation, ensure_context_conversation, leave_conversation
from journeys.storage import PrivateArtifactStorage
from organizations.models import Organization


def _metadata(item):
    return {
        "id": str(item.pk), "store": "private_media", "name": item.file.name,
        "sha256": item.content_hash, "size": item.size,
        "point": str(item.point_id), "conversation": str(item.point.conversation_id),
        "uploader": str(item.uploaded_by_id), "published_by": str(item.point.published_by_id),
        "kind": item.kind, "original_name": item.original_name, "mime": item.mime_type,
        "caption": item.caption, "created_at": item.created_at.isoformat(),
        "point_lifecycle": item.point.lifecycle,
        "audience": str(item.point.visibility_audience_id),
        "response_visibility": item.point.response_visibility,
        "response": str(item.response_id or ""),
        "response_actor": str(item.response.actor_id) if item.response_id else "",
        "response_status": item.response.status if item.response_id else "",
        "exchange": str(item.exchange_entry_id or ""), "option": str(item.option_id or ""),
    }


def _read(actor, route, item):
    client = Client()
    client.force_login(get_user_model().objects.get(username=actor))
    response = client.get(reverse(route, kwargs={"attachment_pk": item.pk}))
    try:
        return (
            response.status_code, response.get("Cache-Control"),
            response.get("Content-Type"), response.get("X-Content-Type-Options"),
            b"".join(response.streaming_content) if response.streaming else None,
        )
    finally:
        response.close()


def verify_conversation_manifest(manifest_path, root):
    root = Path(root).resolve()
    assert settings.IS_TEST
    assert Path(settings.MEDIA_ROOT).resolve() == root / "media"
    entries = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    assert len(entries) == 2
    for row in entries:
        item = ConversationPointAttachment.objects.select_related(
            "point", "response",
        ).get(pk=row["id"])
        expected_metadata = {k: v for k, v in row.items() if k not in {"allowed", "refused", "participations"}}
        assert _metadata(item) == expected_metadata
        assert dict(ConversationParticipation.objects.filter(
            conversation_id=item.point.conversation_id,
        ).values_list("profile__username", "status")) == row["participations"]
        assert not (root / "media" / item.file.name).exists()
        assert Path(item.file.storage.path(item.file.name)).resolve() == (
            root / row["store"] / row["name"]
        ).resolve()
        try:
            item.file.url
        except ValueError:
            pass
        else:
            raise AssertionError("A private Conversation attachment has a direct storage URL.")
        with item.file.open("rb") as stream:
            body = stream.read()
        assert len(body) == row["size"]
        assert hashlib.sha256(body).hexdigest() == row["sha256"]
        for route in ("conversations:attachment", "conversations:attachment-inline"):
            for actor in row["allowed"]:
                assert _read(actor, route, item) == (200, "private, no-store", "text/plain", "nosniff", body)
            for actor in row["refused"]:
                code, _, _, _, downloaded = _read(actor, route, item)
                assert code == 404 and downloaded is None
    actual = {
        file.relative_to(root / "private_media").as_posix()
        for file in (root / "private_media").rglob("*") if file.is_file()
    }
    assert actual == {row["name"] for row in entries}
    assert Client().get("/api/v1/readiness/").json() == {"status": "ready"}
    return len(entries)


@contextmanager
def synthetic_conversation_fixture(test, source, manifest_path):
    with override_settings(MEDIA_ROOT=source / "media"):
        storage = PrivateArtifactStorage()
        test.assertEqual(Path(storage.location), source / "private_media")
        with patch.object(ConversationPointAttachment._meta.get_field("file"), "storage", storage):
            user = get_user_model()
            owner, respondent, reader, departed, outsider = [
                user.objects.create_user(username="mc3-conv-" + role, email=role + "@example.test")
                for role in ("owner", "respondent", "reader", "departed", "outsider")
            ]
            space = Organization.objects.create(name="Synthetic MC3 Conversation", created_by=owner)
            activity = Activity.objects.create(space=space, created_by=owner, title="Synthetic coordination")
            grant_activity_role(
                profile=owner, activity=activity, role_code=SystemRoleCode.ACTIVITY_LOCAL_MANAGER,
                granted_by=owner, source="mc3-conversation-lab",
            )
            conversation = ensure_context_conversation(
                actor=owner, kind=ConversationContextKind.ACTIVITY, activity=activity,
            )
            audience = create_audience_set(actor=owner, conversation=conversation, label="Synthetic audience")
            for profile in (respondent, reader, departed):
                activate_participation(actor=owner, conversation=conversation, profile=profile)
                add_audience_rule(
                    actor=owner, audience_set=audience,
                    operation=ConversationAudienceRuleOperation.INCLUDE,
                    kind=ConversationAudienceRuleKind.EXPLICIT_PROFILE, profile=profile,
                )
            point = create_point(
                actor=owner, conversation=conversation, kind=ConversationPointKind.QUESTION,
                response_mode=ConversationPointResponseMode.FILE, title="Synthetic question",
                visibility_audience=audience,
                response_visibility=ConversationResponseVisibility.RESPONDENT_AND_AUTHORITIES,
            )
            def upload(label):
                return SimpleUploadedFile(label + ".txt", ("MC3 synthetic " + label).encode(), content_type="text/plain")
            shared = create_point_attachment(
                actor=owner, point=point, uploaded_file=upload("point"),
                kind=ConversationAttachmentKind.FILE,
            )
            response = submit_point_response(actor=respondent, point=point)
            private = create_point_attachment(
                actor=respondent, point=point, response=response,
                uploaded_file=upload("response"), kind=ConversationAttachmentKind.FILE,
            )
            # Establish actual access before withdrawal, not merely a presumed right.
            for route in ("conversations:attachment", "conversations:attachment-inline"):
                test.assertEqual(_read(departed.username, route, shared)[0], 200)
                test.assertEqual(_read(departed.username, route, private)[0], 404)
            # A previously participating profile leaves by its owner service.
            leave_conversation(actor=departed, conversation=conversation)
            participations = dict(ConversationParticipation.objects.filter(
                conversation=conversation,
            ).values_list("profile__username", "status"))
            test.assertEqual(participations[departed.username], "left")
            test.assertEqual(participations[respondent.username], "active")
            test.assertEqual(participations[reader.username], "active")
            manifest = [
                {**_metadata(shared), "allowed": [owner.username, respondent.username, reader.username],
                 "refused": [departed.username, outsider.username], "participations": participations},
                {**_metadata(private), "allowed": [owner.username, respondent.username],
                 "refused": [reader.username, departed.username, outsider.username], "participations": participations},
            ]
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            test.assertEqual(verify_conversation_manifest(manifest_path, source), 2)
            yield manifest
