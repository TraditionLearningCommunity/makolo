from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import UserProfile
from activities.models import Activity, ActivityStatus, ActivityVisibility
from authorization.constants import SystemRoleCode
from authorization.services import grant_space_role
from journeys.models import Journey, JourneyStatus, WorkflowKind
from organizations.models import Organization, Team, TeamMembership, TeamMembershipStatus
from topics.models import ActivityTopic, ProfileInterest, Topic
from sharing.passport import build_profile_passport
from trust.credential_models import Credential, CredentialStatus, CredentialType
from trust.models import Proof, ProofStatus, ProofType


User = get_user_model()
PASSWORD = "Strong-G6-Password-2026!"


class G6PassportFixtureMixin:
    def build_fixture(self):
        self.amina = User.objects.create_user(
            username="g6-amina",
            email="amina.g6@example.test",
            password=PASSWORD,
            first_name="Amina",
            last_name="B.",
            bio="Bio publique Amina",
            phone="+243999111222",
            website="https://amina.example.test",
        )
        self.amina_profile = UserProfile.objects.create(
            user=self.amina,
            city="Lubumbashi",
            country="RDC",
            address="Adresse privée G6",
            latitude=-11.66,
            longitude=27.48,
            public_profile=True,
            searchable=True,
        )
        self.patrick = User.objects.create_user(
            username="g6-patrick",
            email="patrick.g6@example.test",
            password=PASSWORD,
        )
        UserProfile.objects.create(user=self.patrick, public_profile=True)
        self.space_owner = User.objects.create_user(
            username="g6-space-owner",
            email="owner.g6@example.test",
            password=PASSWORD,
        )
        UserProfile.objects.create(user=self.space_owner, public_profile=False)
        self.outsider = User.objects.create_user(
            username="g6-outsider",
            email="outsider.g6@example.test",
            password=PASSWORD,
        )
        UserProfile.objects.create(user=self.outsider, public_profile=False)

        self.tech = Topic.objects.create(code="g6-tech", label="Technologie")
        self.health = Topic.objects.create(code="g6-health", label="Santé")
        ProfileInterest.objects.create(profile=self.amina, topic=self.tech, is_public=True)
        ProfileInterest.objects.create(profile=self.amina, topic=self.health, is_public=False)

        self.owned_public = Activity.objects.create(
            owner_profile=self.amina,
            created_by=self.amina,
            title="Atelier Python G6",
            status=ActivityStatus.PUBLISHED,
            visibility=ActivityVisibility.PUBLIC,
        )
        self.owned_private = Activity.objects.create(
            owner_profile=self.amina,
            created_by=self.amina,
            title="Atelier santé privé G6",
            status=ActivityStatus.PUBLISHED,
            visibility=ActivityVisibility.PRIVATE,
        )
        ActivityTopic.objects.create(activity=self.owned_public, topic=self.tech)
        ActivityTopic.objects.create(activity=self.owned_private, topic=self.health)

        self.space = Organization.objects.create(
            name="Tech Hub Lubumbashi G6",
            slug="tech-hub-lubumbashi-g6",
            description="Espace public G6",
            website="https://hub.example.test",
            contact_email="secret-hub@example.test",
            contact_phone="+243888000111",
            city="Lubumbashi",
            country="RDC",
            public_profile=True,
            created_by=self.space_owner,
        )
        grant_space_role(
            profile=self.space_owner,
            space=self.space,
            role=SystemRoleCode.SPACE_OWNER,
            source="g6-passport-test",
        )
        self.space_public_activity = Activity.objects.create(
            space=self.space,
            created_by=self.space_owner,
            title="Conférence IA Lubumbashi 2026",
            status=ActivityStatus.PUBLISHED,
            visibility=ActivityVisibility.PUBLIC,
        )
        self.space_private_activity = Activity.objects.create(
            space=self.space,
            created_by=self.space_owner,
            title="Réunion interne privée G6",
            status=ActivityStatus.PUBLISHED,
            visibility=ActivityVisibility.PRIVATE,
        )
        ActivityTopic.objects.create(activity=self.space_public_activity, topic=self.tech)
        ActivityTopic.objects.create(activity=self.space_private_activity, topic=self.health)

        self.journey = Journey.objects.create(
            initiated_by=self.amina,
            beneficiary=self.amina,
            activity=self.space_public_activity,
            workflow=WorkflowKind.REGISTRATION,
            status=JourneyStatus.FULFILLED,
            fulfilled_at=timezone.now(),
        )
        self.public_proof = Proof.objects.create(
            subject_profile=self.amina,
            journey=self.journey,
            proof_type=ProofType.PARTICIPATION_CONFIRMED,
            status=ProofStatus.ACTIVE,
            is_public=True,
            issued_by=self.space_owner,
        )
        self.private_proof = Proof.objects.create(
            subject_profile=self.amina,
            journey=self.journey,
            proof_type=ProofType.JOURNEY_COMPLETED,
            status=ProofStatus.ACTIVE,
            is_public=False,
            issued_by=self.space_owner,
        )
        self.valid_credential = Credential.objects.create(
            subject_profile=self.amina,
            issuer_space=self.space,
            issued_by=self.space_owner,
            activity=self.space_public_activity,
            journey=self.journey,
            credential_type=CredentialType.PARTICIPATION,
            title="Attestation participation G6",
        )
        self.revoked_credential = Credential.objects.create(
            subject_profile=self.amina,
            issuer_space=self.space,
            issued_by=self.space_owner,
            activity=self.space_public_activity,
            credential_type=CredentialType.ATTESTATION,
            title="Ancienne attestation révoquée G6",
            status=CredentialStatus.REVOKED,
            revoked_by=self.space_owner,
            revoked_at=timezone.now(),
            revoke_reason="Corrigée",
        )
        self.patrick_credential = Credential.objects.create(
            subject_profile=self.patrick,
            issuer_space=self.space,
            issued_by=self.space_owner,
            activity=self.space_public_activity,
            credential_type=CredentialType.ATTESTATION,
            title="Credential privé de Patrick G6",
        )


class G6ProfilePassportTests(G6PassportFixtureMixin, TestCase):
    def setUp(self):
        self.build_fixture()
        self.public_url = reverse("sharing:passport-profile", kwargs={"profile_id": self.amina.pk})

    def test_public_profile_passport_exposes_only_public_authorized_facts(self):
        response = self.client.get(self.public_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Bio publique Amina")
        self.assertContains(response, "Technologie")
        self.assertContains(response, "Atelier Python G6")
        self.assertContains(response, "Participation confirmée")
        self.assertContains(response, "Attestation participation G6")
        self.assertContains(response, "Délivrée par Tech Hub Lubumbashi G6")
        self.assertNotContains(response, "Santé")
        self.assertNotContains(response, "Atelier santé privé G6")
        self.assertNotContains(response, "Journey accomplie")
        self.assertNotContains(response, "Ancienne attestation révoquée G6")
        for private_value in (
            self.amina.email,
            self.amina.phone,
            "Adresse privée G6",
            "-11.66",
            "27.48",
        ):
            self.assertNotContains(response, private_value)

    def test_private_profile_is_not_public_but_owner_can_open_complete_passport(self):
        self.amina_profile.public_profile = False
        self.amina_profile.save(update_fields=["public_profile", "updated_at"])
        self.assertEqual(self.client.get(self.public_url).status_code, 404)
        self.client.force_login(self.amina)
        response = self.client.get(reverse("sharing:passport-me"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Complet")
        self.assertContains(response, "Santé")
        self.assertContains(response, "Atelier santé privé G6")

    def test_complete_variant_is_reserved_to_profile_owner(self):
        self.client.force_login(self.outsider)
        denied = self.client.get(self.public_url, {"variant": "complete"})
        self.assertEqual(denied.status_code, 403)
        self.client.force_login(self.amina)
        allowed = self.client.get(self.public_url, {"variant": "complete"})
        self.assertEqual(allowed.status_code, 200)
        self.assertContains(allowed, "Atelier santé privé G6")

    def test_revoked_credential_is_not_presented_as_valid_and_trust_remains_authority(self):
        public_response = self.client.get(self.public_url)
        self.assertNotContains(public_response, self.revoked_credential.title)
        verify_url = reverse(
            "trust:credential-verify",
            kwargs={"public_id": self.revoked_credential.public_id},
        )
        verification = self.client.get(verify_url)
        self.assertContains(verification, "Titre révoqué", status_code=200)
        self.assertContains(verification, "Ce titre a été révoqué.")

        self.client.force_login(self.amina)
        complete = self.client.get(self.public_url, {"variant": "complete"})
        self.assertContains(complete, self.revoked_credential.title)
        self.assertContains(complete, "Révoquée")

    def test_owner_collective_affiliations_and_mandates_are_not_public(self):
        team = Team.objects.create(organization=self.space, name="Équipe privée G6")
        TeamMembership.objects.create(
            team=team, user=self.amina, status=TeamMembershipStatus.ACTIVE,
        )
        public = self.client.get(self.public_url)
        self.assertNotContains(public, "Équipe privée G6")
        self.assertNotContains(public, "Mandats actifs")

        self.client.force_login(self.amina)
        complete = self.client.get(reverse("sharing:passport-me"))
        self.assertContains(complete, "Équipes et Espaces")
        self.assertContains(complete, "Équipe privée G6")
        self.assertContains(complete, self.space.name)

        custom = self.client.get(
            reverse("sharing:passport-me"),
            {"variant": "custom", "include": "bio"},
        )
        self.assertNotContains(custom, "Équipe privée G6")

        self.client.force_login(self.space_owner)
        owner_complete = self.client.get(reverse("sharing:passport-me"))
        self.assertContains(owner_complete, "Mandats actifs")
        self.assertContains(owner_complete, self.space.name)

    def test_owner_collective_affiliations_are_in_complete_snapshot_only(self):
        team = Team.objects.create(organization=self.space, name="Équipe snapshot G6")
        TeamMembership.objects.create(
            team=team, user=self.amina, status=TeamMembershipStatus.ACTIVE,
        )
        self.client.force_login(self.amina)
        complete = self.client.get(
            reverse("sharing:passport-me"), {"document": "1"},
        )
        self.assertEqual(complete.status_code, 200)
        self.assertIn(
            {"team": "Équipe snapshot G6", "space": self.space.name},
            complete.context["passport_snapshot"].payload["team_affiliations"],
        )

        public = self.client.get(self.public_url, {"document": "1"})
        self.assertEqual(public.status_code, 200)
        self.assertEqual(
            public.context["passport_snapshot"].payload["team_affiliations"], [],
        )
        self.assertEqual(
            public.context["passport_snapshot"].payload["active_space_mandates"], [],
        )

    def test_custom_selection_rejects_foreign_credential_idor(self):
        self.client.force_login(self.amina)
        response = self.client.get(
            reverse("sharing:passport-me"),
            {
                "variant": "custom",
                "credential": str(self.patrick_credential.pk),
                "include": "bio",
            },
        )
        self.assertEqual(response.status_code, 403)

    def test_thematic_variant_uses_only_real_topic_links(self):
        self.client.force_login(self.amina)
        response = self.client.get(
            reverse("sharing:passport-me"),
            {"variant": "thematic", "topic": self.tech.code},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Technologie")
        self.assertContains(response, "Atelier Python G6")
        self.assertContains(response, "Attestation participation G6")
        self.assertNotContains(response, "Atelier santé privé G6")

    def test_custom_selection_includes_only_server_validated_items(self):
        self.client.force_login(self.amina)
        response = self.client.get(
            reverse("sharing:passport-me"),
            {
                "variant": "custom",
                "include": ["bio", "interests"],
                "activity": str(self.owned_public.pk),
                "proof": str(self.public_proof.pk),
                "credential": str(self.valid_credential.pk),
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Bio publique Amina")
        self.assertContains(response, "Atelier Python G6")
        self.assertContains(response, "Participation confirmée")
        self.assertContains(response, "Attestation participation G6")
        self.assertNotContains(response, "Atelier santé privé G6")

    def test_personalized_preview_excludes_unselected_facts_and_can_be_edited(self):
        self.client.force_login(self.amina)
        options = {
            "variant": "custom",
            "include": ["bio"],
            "activity": str(self.owned_public.pk),
        }
        preview = self.client.get(reverse("sharing:passport-me"), options)
        self.assertEqual(preview.status_code, 200)
        self.assertContains(preview, "Atelier Python G6")
        self.assertNotContains(preview, "Atelier santé privé G6")
        self.assertNotContains(preview, "Attestation participation G6")
        self.assertContains(preview, "Modifier la sélection")
        self.assertIsNone(preview.context["selection_catalog"])
        self.assertEqual(preview["Cache-Control"], "private, no-store")

        editing = self.client.get(
            reverse("sharing:passport-me"), {**options, "edit": "1"},
        )
        self.assertEqual(editing.status_code, 200)
        self.assertIsNotNone(editing.context["selection_catalog"])
        self.assertIn(str(self.owned_public.pk), editing.context["selected_activity_ids"])
        self.assertIn("bio", editing.context["selected_sections"])
        self.assertContains(editing, 'value="bio" checked')
        self.assertContains(
            editing, f'value="{self.owned_public.pk}" checked',
        )
        self.assertContains(editing, "Atelier santé privé G6")

        exported = self.client.get(
            reverse("sharing:passport-me"), {**options, "document": "1", "edit": "1"},
        )
        self.assertEqual(exported.status_code, 200)
        payload = exported.context["passport_snapshot"].payload
        self.assertEqual(
            [item["title"] for item in payload["activities"]],
            ["Atelier Python G6"],
        )
        self.assertEqual(payload["credentials"], [])
        self.assertEqual(payload["identity"]["owner_details"], {})

    def test_personalized_default_preserves_public_facts(self):
        self.client.force_login(self.amina)
        response = self.client.get(
            reverse("sharing:passport-me"),
            {"variant": "custom", "document": "1"},
        )
        self.assertEqual(response.status_code, 200)
        payload = response.context["passport_snapshot"].payload
        public = build_profile_passport(self.amina, variant="public")
        self.assertEqual(payload["identity"]["bio"], public.identity["bio"])
        self.assertEqual(payload["identity"]["links"], list(public.identity["links"]))
        self.assertEqual(
            {row["id"] for row in payload["activities"]},
            {str(row.pk) for row in public.activities},
        )
        self.assertNotIn("phone", payload["identity"])

    def test_personalized_explicit_empty_selection_removes_optional_facts(self):
        self.client.force_login(self.amina)
        response = self.client.get(
            reverse("sharing:passport-me"),
            {"variant": "custom", "include": "identity", "document": "1"},
        )
        self.assertEqual(response.status_code, 200)
        payload = response.context["passport_snapshot"].payload
        self.assertEqual(payload["identity"]["bio"], "")
        self.assertEqual(payload["identity"]["links"], [])
        self.assertEqual(payload["activities"], [])


    def test_custom_keeps_public_identity_but_explicit_private_photo_requires_opt_in(self):
        self.amina.metadata = {"avatar_url": "/media/passport-selected-portrait.png"}
        self.amina.save(update_fields=["metadata", "updated_at"])
        self.client.force_login(self.amina)

        minimal = self.client.get(
            reverse("sharing:passport-me"),
            {"variant": "custom", "include": ["bio"]},
        )
        self.assertEqual(minimal.status_code, 200)
        self.assertEqual(
            minimal.context["projection"].identity["avatar_url"], "",
        )
        self.assertEqual(minimal.context["projection"].identity["bio"], self.amina.bio)

        selected = self.client.get(
            reverse("sharing:passport-me"),
            {"variant": "custom", "include": ["avatar"]},
        )
        self.assertEqual(selected.status_code, 200)
        self.assertEqual(
            selected.context["projection"].identity["avatar_url"],
            "/media/passport-selected-portrait.png",
        )
        self.assertEqual(selected.context["projection"].identity["bio"], "")

        public = self.client.get(self.public_url)
        self.assertEqual(public.status_code, 200)
        self.assertEqual(
            public.context["projection"].identity["avatar_url"],
            "/media/passport-selected-portrait.png",
        )

    def test_private_portrait_stays_out_of_implicit_custom_identity(self):
        from accounts.models import ProfileVisibilityTargetKind
        from accounts.profile_visibility import replace_profile_visibility

        self.amina.metadata = {"avatar_url": "/media/private-avatar.png"}
        self.amina.save(update_fields=["metadata", "updated_at"])
        replace_profile_visibility(
            owner=self.amina,
            target_kind=ProfileVisibilityTargetKind.FIELD,
            field_key="avatar",
            audiences=[],
        )
        custom = build_profile_passport(self.amina, variant="custom")
        self.assertEqual(custom.identity["name"], self.amina.full_name)
        self.assertEqual(custom.identity["avatar_url"], "")
        public = build_profile_passport(self.amina, variant="public")
        self.assertEqual(public.identity["avatar_url"], "")

    def test_signed_verification_does_not_disclose_private_snapshot_content(self):
        self.client.force_login(self.amina)
        document = self.client.get(
            reverse("sharing:passport-me"),
            {"variant": "complete", "document": "1"},
        )
        self.assertEqual(document.status_code, 200)
        private_value = "Adresse privée G6"
        self.assertIn(
            private_value,
            document.context["passport_snapshot"].payload["identity"]["owner_details"]["address"],
        )
        self.client.logout()
        verification = self.client.get(document.context["passport_verification_url"])
        self.assertEqual(verification.status_code, 200)
        self.assertNotContains(verification, private_value)
        self.assertNotContains(verification, self.amina.phone)

    def test_print_ready_and_downloadable_html_export(self):
        response = self.client.get(self.public_url, {"download": "1"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/html; charset=utf-8")
        self.assertIn("attachment;", response["Content-Disposition"])
        self.assertContains(response, 'data-passport-print-ready="true"')
        self.assertNotContains(response, "Imprimer / Enregistrer en PDF")
        # The template's static asset may be fingerprinted by Manifest storage.
        # Assert the real logo image (not just a filename substring), accepting
        # both ordinary and content-hashed static URLs.
        self.assertRegex(
            response.content.decode("utf-8"),
            r'<img class="brand-logo" src="/static/brand/makolo-logo-light(?:\.[0-9a-f]{12})?\.svg" alt="Makolo">',
        )
        self.assertContains(response, "QR de vérification")
        self.assertNotContains(response, "Ownership Activity")
        self.assertNotContains(response, "Credential Trust")



    def test_public_pdf_issues_one_snapshot_without_private_profile_fields(self):
        from io import BytesIO

        from pypdf import PdfReader
        from sharing.models import PassportSnapshot

        response = self.client.get(self.public_url, {"pdf": "1"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertEqual(response["Cache-Control"], "private, no-store")
        self.assertEqual(PassportSnapshot.objects.count(), 1)
        text = "\n".join(
            page.extract_text()
            for page in PdfReader(BytesIO(response.content)).pages
        )
        self.assertIn("PASSEPORT MAKOLO", text)
        self.assertIn("Atelier Python G6", text)
        self.assertNotIn("Atelier santé privé G6", text)
        self.assertNotIn("Adresse privée G6", text)
        self.assertNotIn(self.amina.phone, text)
        # The November 3 rectification keeps admitted presentation facts
        # (name, identifier and authorized city) without private contacts.
        self.assertIn("INFORMATIONS PERSONNELLES", text)
        self.assertIn("g6-amina", text)
        self.assertNotIn(self.amina.email, text)

class G6SpacePassportTests(G6PassportFixtureMixin, TestCase):
    def setUp(self):
        self.build_fixture()
        self.url = reverse("sharing:passport-space", kwargs={"slug": self.space.slug})

    def test_public_space_passport_uses_only_public_activities_and_never_lists_beneficiaries(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Conférence IA Lubumbashi 2026")
        self.assertNotContains(response, "Réunion interne privée G6")
        self.assertContains(response, "Attestation de participation")
        self.assertNotContains(response, self.amina.username)
        self.assertNotContains(response, self.amina.email)
        self.assertNotContains(response, self.space.contact_email)
        self.assertNotContains(response, self.space.contact_phone)

    def test_public_activity_withdrawal_keeps_authorized_space_archive_readable(self):
        from sharing.passport import build_space_passport
        from sharing.passport_documents import (
            issue_passport_snapshot, passport_verification_token,
        )

        snapshot = issue_passport_snapshot(build_space_passport(
            self.space, variant="public",
        ))
        token = passport_verification_token(snapshot)
        web_url = reverse("sharing:passport-verify", kwargs={"token": token})
        api_url = reverse("sharing_api:passport-verify-reader", kwargs={"token": token})
        self.assertTrue(self.client.get(api_url).json()["data"]["can_view_content"])
        self.space_public_activity.visibility = ActivityVisibility.PRIVATE
        self.space_public_activity.save(update_fields=["visibility"])
        snapshot.refresh_from_db()
        before = snapshot.payload.copy()
        for reader in (None, self.outsider, self.space_owner):
            with self.subTest(reader=reader):
                self.client.logout()
                if reader is not None:
                    self.client.force_login(reader)
                allowed = reader == self.space_owner
                data = self.client.get(api_url).json()["data"]
                self.assertTrue(data["integrity_ok"])
                self.assertEqual(data["can_view_content"], allowed)
                web = self.client.get(web_url)
                self.assertEqual(web.context["can_view_dated_passport"], allowed)
                if allowed:
                    self.assertEqual(data["payload"], before)
                    self.assertContains(web, self.space_public_activity.title)
                else:
                    self.assertIsNone(data["payload"])
                    self.assertNotContains(web, self.space_public_activity.title)
        snapshot.refresh_from_db()
        self.assertEqual(snapshot.payload, before)

    def test_space_complete_requires_workspace_authority(self):
        self.client.force_login(self.outsider)
        denied = self.client.get(self.url, {"variant": "complete"})
        self.assertEqual(denied.status_code, 403)

        self.client.force_login(self.space_owner)
        allowed = self.client.get(self.url, {"variant": "complete"})
        self.assertEqual(allowed.status_code, 200)
        self.assertContains(allowed, "Réunion interne privée G6")

    def test_space_complete_teams_require_workspace_and_team_authority(self):
        Team.objects.create(organization=self.space, name="Équipe interne confidentielle G6")
        public = self.client.get(self.url)
        self.assertEqual(public.status_code, 200)
        self.assertNotContains(public, "Équipe interne confidentielle G6")

        self.client.force_login(self.space_owner)
        complete = self.client.get(self.url, {"variant": "complete"})
        self.assertEqual(complete.status_code, 200)
        self.assertContains(complete, "Équipe interne confidentielle G6")
        from unittest.mock import patch
        with patch(
            "sharing.passport_views.user_can_manage_organization_team",
            return_value=False,
        ):
            limited = self.client.get(self.url, {"variant": "complete"})
        self.assertEqual(limited.status_code, 200)
        self.assertNotContains(limited, "Équipe interne confidentielle G6")
        with patch(
            "sharing.passport_views.user_can_manage_organization_team",
            return_value=False,
        ):
            restricted_document = self.client.get(
                self.url, {"variant": "complete", "document": "1"},
            )
        self.assertEqual(
            restricted_document.context["passport_snapshot"].payload["space_teams"],
            [],
        )
        document = self.client.get(
            self.url, {"variant": "complete", "document": "1"},
        )
        self.assertIn(
            "Équipe interne confidentielle G6",
            document.context["passport_snapshot"].payload["space_teams"],
        )

    def test_canonical_space_identifier_preserves_workspace_permissions(self):
        url = reverse(
            "public-passport", kwargs={"identifier": self.space.slug},
        )
        self.space.public_profile = False
        self.space.save(update_fields=["public_profile", "updated_at"])

        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.outsider)
        self.assertEqual(self.client.get(url, {"variant": "complete"}).status_code, 404)

        self.client.force_login(self.space_owner)
        complete = self.client.get(url, {"variant": "complete"})
        self.assertEqual(complete.status_code, 200)
        self.assertContains(complete, "Réunion interne privée G6")
        self.assertEqual(complete["Cache-Control"], "private, no-store")

        custom = self.client.get(
            url,
            {
                "variant": "custom",
                "include": "bio",
                "activity": str(self.space_private_activity.pk),
            },
        )
        # Custom now selects only the public baseline. Even the Space owner
        # cannot lift a private Activity into an export with this variant.
        self.assertEqual(custom.status_code, 403)
        self.assertNotContains(custom, "Réunion interne privée G6", status_code=403)
        self.assertNotContains(custom, "Conférence IA Lubumbashi 2026", status_code=403)

    def test_space_custom_requires_explicit_credential_selection(self):
        self.client.force_login(self.space_owner)
        response = self.client.get(
            self.url,
            {"variant": "custom", "include": ["bio"]},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["projection"].credential_summary, ())

        selected = self.client.get(
            self.url,
            {
                "variant": "custom",
                "include": ["credentials"],
                "credential": str(self.valid_credential.pk),
            },
        )
        self.assertEqual(selected.status_code, 200)
        self.assertNotEqual(selected.context["projection"].credential_summary, ())
        self.assertNotContains(selected, "Credential privé de Patrick G6")

    def test_space_history_and_dated_private_teams_respect_current_authority(self):
        from unittest.mock import patch
        Team.objects.create(
            organization=self.space, name="Équipe historique confidentielle",
        )
        self.client.force_login(self.space_owner)
        source = self.client.get(
            self.url, {"variant": "complete", "document": "1"},
        )
        self.assertEqual(source.status_code, 200)
        snapshot = source.context["passport_snapshot"]
        verification_url = source.context["passport_verification_url"]
        history_url = reverse(
            "sharing:passport-space-history", kwargs={"slug": self.space.slug},
        )
        self.client.logout()
        self.assertEqual(self.client.get(history_url).status_code, 302)
        anonymous = self.client.get(verification_url)
        self.assertFalse(anonymous.context["can_view_dated_passport"])
        self.assertNotContains(anonymous, "Équipe historique confidentielle")

        self.client.force_login(self.outsider)
        self.assertEqual(self.client.get(history_url).status_code, 403)
        denied = self.client.get(verification_url)
        self.assertFalse(denied.context["can_view_dated_passport"])
        self.assertNotContains(denied, "Équipe historique confidentielle")

        self.client.force_login(self.space_owner)
        history = self.client.get(history_url)
        self.assertContains(history, snapshot.document_id)
        from urllib.parse import urlsplit
        self.assertContains(history, urlsplit(verification_url).path)
        verified = self.client.get(verification_url)
        self.assertTrue(verified.context["can_view_dated_passport"])
        self.assertContains(verified, "Équipe historique confidentielle")
        with patch(
            "sharing.passport_views.user_can_manage_organization_team",
            return_value=False,
        ):
            limited = self.client.get(verification_url)
        self.assertFalse(limited.context["can_view_dated_passport"])
        self.assertNotContains(limited, "Équipe historique confidentielle")

    def test_private_space_issuance_can_be_shared_without_publication(self):
        from urllib.parse import urlsplit
        from unittest.mock import patch
        from sharing.models import PassportSnapshot, PassportShareSubject

        self.space.public_profile = False
        self.space.save(update_fields=["public_profile", "updated_at"])
        self.client.force_login(self.space_owner)
        issue = self.client.get(
            self.url, {"variant": "custom", "include": "bio", "document": "1"},
        )
        self.assertEqual(issue.status_code, 200)
        snapshot = issue.context["passport_snapshot"]
        self.assertFalse(snapshot.public_at_issue)
        self.assertEqual(PassportSnapshot.objects.filter(space=self.space).count(), 1)

        path = reverse(
            "sharing:passport-share-create",
            kwargs={"snapshot_id": snapshot.pk},
        )
        with patch(
            "sharing.passport_sharing.user_can_manage_organization",
            return_value=False,
        ):
            restricted = self.client.post(path, {"days": "7"})
        self.assertEqual(restricted.status_code, 404)

        granted = self.client.post(path, {"days": "7"})
        self.assertEqual(granted.status_code, 200)
        self.assertEqual(PassportSnapshot.objects.filter(space=self.space).count(), 1)
        share_path = urlsplit(granted.context["share_url"]).path
        grant = PassportShareSubject.objects.get(snapshot=snapshot)

        self.client.logout()
        verify = self.client.get(issue.context["passport_verification_url"])
        self.assertFalse(verify.context["can_view_dated_passport"])
        shared = self.client.get(share_path)
        self.assertEqual(shared.status_code, 200)
        self.assertContains(shared, "Espace public G6")
        self.assertNotContains(shared, self.space.contact_email)
        self.assertNotContains(shared, self.space.contact_phone)

        self.space.public_profile = True
        self.space.save(update_fields=["public_profile", "updated_at"])
        still_private = self.client.get(issue.context["passport_verification_url"])
        self.assertFalse(still_private.context["can_view_dated_passport"])
        self.assertEqual(self.client.get(share_path).status_code, 200)

        self.client.force_login(self.space_owner)
        self.client.post(reverse(
            "sharing:passport-share-revoke",
            kwargs={"share_id": grant.envelope_id},
        ))
        self.client.logout()
        self.assertEqual(self.client.get(share_path).status_code, 404)

    def test_public_space_pdf_contains_issued_attestation_summary(self):
        from io import BytesIO
        from pypdf import PdfReader

        response = self.client.get(self.url, {"pdf": "1"})
        self.assertEqual(response.status_code, 200)
        content = "\n".join(
            page.extract_text() for page in PdfReader(BytesIO(response.content)).pages
        )
        self.assertIn("Attestations émises".upper(), content)
        self.assertNotIn("Credential privé de Patrick G6", content)

    def test_public_space_pdf_keeps_public_only_content_and_qr(self):
        from io import BytesIO

        from pypdf import PdfReader
        from sharing.models import PassportSnapshot

        response = self.client.get(self.url, {"pdf": "1"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        snapshot = PassportSnapshot.objects.get()
        content = "\n".join(
            page.extract_text()
            for page in PdfReader(BytesIO(response.content)).pages
        )
        self.assertIn("ESPACE", content)
        self.assertIn("Conférence IA Lubumbashi 2026", content)
        self.assertNotIn("Réunion interne privée G6", content)
        self.assertNotIn(self.space.contact_email, content)
        self.assertNotIn(self.space.contact_phone, content)
        self.assertIn(snapshot.document_id, content)

    def test_non_public_space_is_hidden_from_anonymous_users(self):
        self.space.public_profile = False
        self.space.save(update_fields=["public_profile", "updated_at"])
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.client.force_login(self.space_owner)
        self.assertEqual(self.client.get(self.url, {"variant": "complete"}).status_code, 200)
