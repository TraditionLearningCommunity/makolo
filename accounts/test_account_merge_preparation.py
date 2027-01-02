from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client, TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.device_accounts import DEVICE_COOKIE_NAME, _hash_device_key
from accounts.models import AccountMergeRequest, AccountMergeReviewCheckpoint, UserDevice


PASSWORD = "Local-preparation-test-password-2026!"
DEVICE = "synthetic-test-browser-only"
API_ROOT = "/api/v1/accounts/account/merge/preparation/"


class AccountMergePreparationTests(TestCase):
    def setUp(self):
        cache.clear()
        User = get_user_model()
        self.target = User.objects.create_user(username="prepare-target", password=PASSWORD)
        self.source = User.objects.create_user(username="prepare-source", password=PASSWORD)
        self.outsider = User.objects.create_user(username="prepare-outsider", password=PASSWORD)
        self.client = Client()
        self.path = reverse("account:merge-preparation")
        for user in (self.target, self.source):
            UserDevice.objects.create(
                user=user, device_key_hash=_hash_device_key(DEVICE),
                device_name="Synthetic browser", device_type="web",
            )
        self.login(self.target)

    def login(self, user, *, remembered=True):
        self.client.force_login(user)
        self.current = user
        if remembered:
            self.client.cookies[DEVICE_COOKIE_NAME] = DEVICE
        else:
            self.client.cookies.pop(DEVICE_COOKIE_NAME, None)

    def create(self, source=None, password=PASSWORD):
        return self.client.post(self.path, {
            "action": "create", "source": str((source or self.source).pk), "password": password,
            "profile": self.current.pk,
        })

    def test_real_web_preparation_then_native_withdrawal(self):
        page = self.client.get(self.path)
        self.assertContains(page, "prepare-source")
        self.assertNotContains(page, "prepare-outsider")
        self.assertIn("no-store", page.headers["Cache-Control"])
        self.assertEqual(self.create().status_code, 302)
        row = AccountMergeRequest.objects.get()
        self.login(self.source)
        page = self.client.get(self.path)
        self.assertContains(page, "prepare-target")
        self.assertContains(page, "1 consentement")
        response = self.client.post(self.path, {
            "action": "consent", "request_id": row.pk, "password": PASSWORD,
            "profile": self.current.pk,
        })
        self.assertEqual(response.status_code, 302)
        page = self.client.get(self.path)
        self.assertContains(page, "Tous les comptes ont confirmé")
        self.assertContains(page, "fusion elle-même n’est pas encore disponible")
        api = APIClient()
        api.force_authenticate(user=self.source)
        payload = api.get(API_ROOT)
        self.assertEqual(payload.status_code, 200)
        self.assertEqual(payload.headers["Cache-Control"], "private, no-store")
        item = payload.json()["preparations"][0]
        self.assertTrue(item["all_consents_current"])
        self.assertFalse(item["execution_available"])
        self.assertNotIn("source_names", item)
        self.assertNotIn("destination", item)
        self.assertNotIn("personal_collision_review", item)
        self.assertNotIn("ownership_continuity_review", item)
        self.assertNotIn("indirect_review", item)
        self.assertEqual(api.post(f"{API_ROOT}{row.pk}/withdraw/", {}, HTTP_X_MAKOLO_PROFILE=str(self.target.pk)).status_code, 403)
        result = api.post(f"{API_ROOT}{row.pk}/withdraw/", {}, format="json", HTTP_X_MAKOLO_PROFILE=str(self.source.pk))
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["status"], "declined")
        self.assertEqual(api.get(API_ROOT).json()["preparations"], [])
        self.assertEqual(api.post(API_ROOT, {"action": "execute"}).status_code, 405)
        for user in (self.target, self.source):
            user.refresh_from_db()
            self.assertTrue(user.is_active)

    def test_target_can_review_consequences_without_exposing_internal_plan(self):
        from groups.services import create_group, create_snapshot
        group = create_group(actor=self.source, name="SECRET owner record")
        snapshot = create_snapshot(actor=self.source, group=group)
        self.assertEqual(self.create().status_code,302)
        row=AccountMergeRequest.objects.get()
        action={"action":"review","request_id":row.pk,"profile":self.target.pk}
        self.assertEqual(self.client.post(self.path,action).status_code,400)
        self.login(self.source)
        self.assertEqual(self.client.post(self.path,{"action":"consent","request_id":row.pk,
            "password":PASSWORD,"profile":self.source.pk}).status_code,302)
        self.assertNotContains(self.client.get(self.path),"Examiner les conséquences")
        self.assertEqual(self.client.post(self.path,{**action,"profile":self.source.pk}).status_code,403)
        self.login(self.target)
        self.assertContains(self.client.get(self.path),"Examiner les conséquences")
        result=self.client.post(self.path,action)
        self.assertContains(result,"Préparation examinée")
        self.assertContains(result,"Aucun compte ni patrimoine")
        self.assertNotContains(result,"SECRET owner record")
        self.assertNotContains(result,str(snapshot.pk))
        self.assertNotContains(result,"owner_transfer_policies")
        snapshot.refresh_from_db()
        self.assertEqual(snapshot.created_by_id,self.source.pk)
        row.refresh_from_db()
        self.assertEqual(row.status,"open")
        self.login(self.target,remembered=False)
        self.assertEqual(self.client.post(self.path,action).status_code,403)

    def test_creation_requires_device_association_password_and_csrf(self):
        self.assertEqual(self.client.post(self.path, {
            "action": "create", "source": self.source.pk, "password": PASSWORD,
            "profile": self.source.pk,
        }).status_code, 403)
        self.assertEqual(self.create(self.outsider).status_code, 403)
        self.assertEqual(self.create(password="invalid").status_code, 400)
        self.login(self.outsider)  # Copied browser cookie alone gives no rights.
        self.assertNotContains(self.client.get(self.path), "prepare-source")
        self.assertEqual(self.create().status_code, 403)
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.target)
        csrf_client.cookies[DEVICE_COOKIE_NAME] = DEVICE
        self.assertEqual(csrf_client.post(self.path, {
            "action": "create", "source": self.source.pk, "password": PASSWORD,
            "profile": self.target.pk,
        }).status_code, 403)
        self.assertFalse(AccountMergeRequest.objects.exists())

    def test_outsider_cannot_list_or_withdraw_or_confirm(self):
        self.assertEqual(self.create().status_code, 302)
        row = AccountMergeRequest.objects.get()
        self.login(self.outsider)
        page = self.client.get(self.path)
        self.assertNotContains(page, "prepare-target")
        self.assertNotContains(page, str(row.pk))
        self.assertEqual(self.client.post(self.path, {
            "action": "consent", "request_id": row.pk, "password": PASSWORD,
            "profile": self.current.pk,
        }).status_code, 403)
        api = APIClient()
        api.force_authenticate(user=self.outsider)
        self.assertEqual(api.get(API_ROOT).json()["preparations"], [])
        self.assertEqual(api.post(f"{API_ROOT}{row.pk}/withdraw/", {}).status_code, 403)
        row.refresh_from_db()
        self.assertEqual(row.status, "open")

    def test_different_device_can_withdraw_but_not_confirm_unknown_scope(self):
        self.assertEqual(self.create().status_code, 302)
        row = AccountMergeRequest.objects.get()
        self.login(self.source, remembered=False)
        page = self.client.get(self.path)
        self.assertNotContains(page, "prepare-target")
        self.assertEqual(self.client.post(self.path, {
            "action": "consent", "request_id": row.pk, "password": PASSWORD,
            "profile": self.current.pk,
        }).status_code, 400)
        self.assertEqual(self.client.post(self.path, {
            "action": "withdraw", "request_id": row.pk, "profile": self.current.pk,
        }).status_code, 302)
        row.refresh_from_db()
        self.assertEqual(row.status, "declined")

    def test_withdrawal_not_blocked_by_shared_password_attempt_budget(self):
        self.assertEqual(self.create().status_code, 302)
        row = AccountMergeRequest.objects.get()
        self.login(self.source)
        for _ in range(9):
            self.client.post(self.path, {
                "action": "consent", "request_id": row.pk, "profile": self.source.pk,
                "password": "wrong-password",
            })
        refused = self.client.post(self.path, {
            "action": "consent", "request_id": row.pk, "profile": self.source.pk,
            "password": PASSWORD,
        })
        self.assertEqual(refused.status_code, 429)
        withdrawn = self.client.post(self.path, {
            "action": "withdraw", "request_id": row.pk, "profile": self.source.pk,
        })
        self.assertEqual(withdrawn.status_code, 302)
        row.refresh_from_db()
        self.assertEqual(row.status, "declined")


    def test_review_receipt_survives_reload_but_never_becomes_final_consent(self):
        self.assertEqual(self.create().status_code, 302)
        row = AccountMergeRequest.objects.get()
        self.login(self.source)
        self.assertEqual(self.client.post(self.path, {
            "action": "consent", "request_id": row.pk, "password": PASSWORD,
            "profile": self.source.pk,
        }).status_code, 302)
        self.login(self.target)
        self.assertNotContains(self.client.get(self.path), "Dernier examen enregistré")
        # An old schema receipt does not certify a current plan.
        old = AccountMergeReviewCheckpoint.objects.create(
            request=row, sequence=1, schema_version=1, observation_fingerprint="a" * 64,
        )
        page = self.client.get(self.path)
        self.assertContains(page, "Dernier examen enregistré : n° 1")
        self.assertNotContains(page, old.observation_fingerprint)
        self.assertContains(page, "Ce reçu est historique")
        self.assertContains(page, "ne constitue ni une confirmation finale")
        action = {"action": "review", "request_id": row.pk, "profile": self.target.pk}
        response = self.client.post(self.path, action)
        self.assertContains(response, "Préparation examinée")
        self.assertContains(response, "Dernier examen enregistré : n° 2")
        latest = row.review_checkpoints.get(sequence=2)
        reloaded = self.client.get(self.path)
        self.assertContains(reloaded, "Dernier examen enregistré : n° 2")
        self.assertNotContains(reloaded, "Préparation examinée")
        self.assertNotContains(reloaded, latest.observation_fingerprint)
        self.assertContains(reloaded, "Réexaminer les conséquences")
        self.assertContains(self.client.post(self.path, action), "Dernier examen enregistré : n° 2")
        self.assertEqual(row.review_checkpoints.count(), 2)
        for actor in (self.source, self.outsider):
            self.login(actor)
            self.assertNotContains(self.client.get(self.path), "Dernier examen enregistré")
            self.assertEqual(self.client.post(self.path, {**action, "profile": actor.pk}).status_code, 403)
        self.login(self.target, remembered=False)
        self.assertNotContains(self.client.get(self.path), "Dernier examen enregistré")
        self.assertEqual(self.client.post(self.path, action).status_code, 403)
        self.login(self.target)
        self.assertContains(self.client.get(self.path), "Dernier examen enregistré : n° 2")
        self.login(self.source)
        self.assertEqual(self.client.post(self.path, {
            "action": "withdraw", "request_id": row.pk, "profile": self.source.pk,
        }).status_code, 302)
        self.login(self.target)
        self.assertNotContains(self.client.get(self.path), "Dernier examen enregistré")
        self.assertEqual(self.client.post(self.path, action).status_code, 403)
        self.assertEqual(row.review_checkpoints.count(), 2)
        for actor in (self.source, self.target):
            actor.refresh_from_db()
            self.assertTrue(actor.is_active)


    def test_receipt_hidden_after_security_revision_and_expiry(self):
        from django.utils import timezone

        self.assertEqual(self.create().status_code, 302)
        row = AccountMergeRequest.objects.get()
        self.login(self.source)
        self.assertEqual(self.client.post(self.path, {
            "action": "consent", "request_id": row.pk, "password": PASSWORD,
            "profile": self.source.pk,
        }).status_code, 302)
        self.login(self.target)
        action = {"action": "review", "request_id": row.pk, "profile": self.target.pk}
        self.assertContains(self.client.post(self.path, action), "Dernier examen enregistré : n° 1")
        self.source.set_password("Different-local-test-password")
        self.source.save(update_fields=["password"])
        self.assertNotContains(self.client.get(self.path), "Dernier examen enregistré")
        self.assertEqual(self.client.post(self.path, action).status_code, 400)
        AccountMergeRequest.objects.filter(pk=row.pk).update(expires_at=timezone.now())
        self.assertNotContains(self.client.get(self.path), "Dernier examen enregistré")
        self.assertEqual(self.client.post(self.path, action).status_code, 403)
        self.assertEqual(row.review_checkpoints.count(), 1)

    def test_current_preparation_links_to_each_participants_ordinary_owner_surfaces(self):
        from accounts.models import UserProfile
        from personal_assets.services import create_personal_asset
        from sharing.models import PassportSnapshot, ShareEnvelope
        from sharing.passport import build_profile_passport
        from sharing.passport_documents import issue_passport_snapshot

        source_asset = create_personal_asset(
            controller=self.source, subject_profile=self.source, title="Pièce synthétique source",
        )
        target_asset = create_personal_asset(
            controller=self.target, subject_profile=self.target, title="Pièce synthétique destination",
        )
        UserProfile.objects.get_or_create(user=self.source, defaults={"public_profile": False})
        UserProfile.objects.get_or_create(user=self.target, defaults={"public_profile": False})
        source_snapshot = issue_passport_snapshot(build_profile_passport(self.source, variant="public"))
        target_snapshot = issue_passport_snapshot(build_profile_passport(self.target, variant="public"))
        originals = {row.pk: row.payload for row in (source_snapshot, target_snapshot)}
        destinations = [
            "account:interests", "account:open-to", "personal_assets:documents",
            "sharing:passport-me-history",
        ]
        self.assertNotContains(self.client.get(self.path), "Revoir mes informations et documents")
        self.assertEqual(self.create().status_code, 302)
        row = AccountMergeRequest.objects.get()
        self.assertNotContains(self.client.get(self.path), "Revoir mes informations et documents")
        self.login(self.source)
        self.client.post(self.path, {
            "action": "consent", "request_id": row.pk, "password": PASSWORD, "profile": self.source.pk,
        })
        before = ShareEnvelope.objects.count()
        for actor, own, foreign, snapshot, other_snapshot in (
            (self.source, source_asset, target_asset, source_snapshot, target_snapshot),
            (self.target, target_asset, source_asset, target_snapshot, source_snapshot),
        ):
            self.login(actor)
            prepared = self.client.get(self.path)
            self.assertContains(prepared, "Revoir mes informations et documents")
            self.assertContains(prepared, 'hx-history="false"')
            self.assertIn("no-store", prepared.headers["Cache-Control"])
            self.assertNotContains(prepared, foreign.title)
            self.assertNotContains(prepared, str(other_snapshot.pk))
            for route in destinations:
                with self.subTest(actor=actor.username, route=route):
                    self.assertContains(prepared, f'href="{reverse(route)}"')
                    destination = self.client.get(reverse(route))
                    self.assertEqual(destination.status_code, 200)
                    self.assertNotContains(destination, foreign.title)
                    if route == "personal_assets:documents":
                        self.assertContains(destination, own.title)
                        self.assertIn("no-store", destination.headers["Cache-Control"])
                    elif route == "sharing:passport-me-history":
                        self.assertEqual([item["snapshot"].pk for item in destination.context["history_rows"]], [snapshot.pk])
                        self.assertIn("no-store", destination.headers["Cache-Control"])
            self.assertNotContains(self.client.get(self.path), foreign.title)
        self.login(self.source, remembered=False)
        self.assertNotContains(self.client.get(self.path), "Revoir mes informations et documents")
        self.login(self.outsider)
        self.assertNotContains(self.client.get(self.path), "Revoir mes informations et documents")
        self.login(self.source)
        withdraw = self.client.post(self.path, {
            "action": "withdraw", "request_id": row.pk, "profile": self.source.pk,
        })
        self.assertEqual(withdraw.status_code, 302)
        self.assertNotContains(self.client.get(self.path), "Revoir mes informations et documents")
        self.assertEqual(ShareEnvelope.objects.count(), before)
        self.assertEqual(PassportSnapshot.objects.count(), 2)
        for snapshot in (source_snapshot, target_snapshot):
            snapshot.refresh_from_db()
            self.assertEqual(snapshot.payload, originals[snapshot.pk])
        source_asset.refresh_from_db()
        target_asset.refresh_from_db()
        self.assertEqual(source_asset.controller_id, self.source.pk)
        self.assertEqual(target_asset.controller_id, self.target.pk)

    def test_owner_settings_from_preparation_invalidate_previous_review_without_transfer(self):
        from accounts.merge_interest_choices import own_private_interest_choices, record_private_interest_choice
        from accounts.merge_open_to_choices import own_private_open_to_choices, record_private_open_to_choice
        from accounts.merge_preparation_ack import own_preparation_review
        from topics.models import ProfileInterest, ProfileOpenTo, Topic
        from topics.services import replace_profile_open_to

        topic = Topic.objects.create(code="q07-handoff-fixture", label="Sujet synthétique")
        source_interest = ProfileInterest.objects.create(profile=self.source, topic=topic, is_public=False)
        target_interest = ProfileInterest.objects.create(profile=self.target, topic=topic, is_public=False)
        for actor in (self.source, self.target):
            replace_profile_open_to(profile=actor, kinds=["mentor"], public_kinds=[], searchable_kinds=[])
        source_open_to = ProfileOpenTo.objects.get(profile=self.source, kind="mentor")
        target_open_to = ProfileOpenTo.objects.get(profile=self.target, kind="mentor")

        self.assertEqual(self.create().status_code, 302)
        row = AccountMergeRequest.objects.get()
        self.login(self.source)
        self.assertEqual(self.client.post(self.path, {
            "action": "consent", "request_id": row.pk, "password": PASSWORD, "profile": self.source.pk,
        }).status_code, 302)
        prepared = self.client.get(self.path)
        self.assertContains(prepared, f'href="{reverse("account:interests")}"')
        self.assertContains(prepared, f'href="{reverse("account:open-to")}"')
        interest_choice = own_private_interest_choices(actor=self.source, request_id=row.pk)[0]
        open_choice = own_private_open_to_choices(actor=self.source, request_id=row.pk)[0]
        record_private_interest_choice(
            actor=self.source, request_id=row.pk, interest_id=source_interest.pk,
            revision=interest_choice["revision"], disposition="request_private",
        )
        record_private_open_to_choice(
            actor=self.source, request_id=row.pk, open_to_id=source_open_to.pk,
            revision=open_choice["revision"], disposition="request_review",
        )
        self.login(self.target)
        self.assertContains(self.client.post(self.path, {
            "action": "review", "request_id": row.pk, "profile": self.target.pk,
        }), "Préparation examinée")
        prior_review = own_preparation_review(actor=self.source, request_id=row.pk)
        self.login(self.source)

        # Real owner settings, with deliberate removal of the source's own
        # declarations. Nothing is prefilled by Accounts or sent to the target.
        interest_settings = reverse("account:interests")
        self.assertEqual(self.client.get(interest_settings).status_code, 200)
        self.assertEqual(self.client.post(interest_settings, {"topics": []}).status_code, 302)
        self.assertFalse(ProfileInterest.objects.filter(pk=source_interest.pk).exists())
        open_to_settings = reverse("account:open-to")
        self.assertEqual(self.client.get(open_to_settings).status_code, 200)
        self.assertEqual(self.client.post(open_to_settings, {"kinds": []}).status_code, 302)
        self.assertFalse(ProfileOpenTo.objects.filter(pk=source_open_to.pk).exists())
        target_interest.refresh_from_db()
        target_open_to.refresh_from_db()
        self.assertFalse(target_interest.is_public)
        self.assertTrue(target_open_to.is_active)
        self.assertFalse(target_open_to.is_public)
        self.assertFalse(target_open_to.is_searchable)

        stale = self.client.post(self.path, {
            "action": "review-ack-choice", "request_id": row.pk, "profile": self.source.pk,
            "revision": prior_review["revision"], "disposition": "acknowledge",
        })
        self.assertEqual(stale.status_code, 400)
        self.assertContains(stale, "actualisé par le compte à conserver", status_code=400)
        self.login(self.target)
        self.assertContains(self.client.post(self.path, {
            "action": "review", "request_id": row.pk, "profile": self.target.pk,
        }), "Préparation examinée")
        fresh = own_preparation_review(actor=self.source, request_id=row.pk)
        self.assertGreater(fresh["sequence"], prior_review["sequence"])
        self.assertFalse(fresh["execution_available"])
        self.assertFalse(fresh["final_confirmation_available"])
        self.assertNotEqual(fresh["revision"], prior_review["revision"])

    def test_preparation_handoff_to_own_service_journey_preview_is_not_a_share(self):
        from activities.models import Activity, ActivityStatus, ActivityVisibility
        from journeys.models import Journey, WorkflowKind
        from services.models import (
            OpportunityPolicy, ServiceDetails, ServiceJourneyContext, ServiceKind,
            ServicePlanTemplate, ServicePlanTemplateStatus, ServicePlanTemplateStep,
        )
        from sharing.models import JourneyShareAcceptance, ShareDelivery, ShareEnvelope

        def service_journey(actor, label):
            activity = Activity.objects.create(
                owner_profile=actor, created_by=actor, title=label,
                status=ActivityStatus.PUBLISHED, visibility=ActivityVisibility.PUBLIC,
            )
            service = ServiceDetails.objects.create(
                activity=activity, service_kind=ServiceKind.APPLICATION_SUPPORT,
                opportunity_policy=OpportunityPolicy.NONE,
            )
            template = ServicePlanTemplate.objects.create(
                service=service, key="q07-owner-journey", version=1,
                name="Parcours synthétique", created_by=actor,
            )
            ServicePlanTemplateStep.objects.create(
                template=template, kind="action", title="Préparer les pièces", position=1,
            )
            template.status = ServicePlanTemplateStatus.PUBLISHED
            template.save(update_fields=["status", "updated_at"])
            journey = Journey.objects.create(
                initiated_by=actor, beneficiary=actor, activity=activity,
                workflow=WorkflowKind.SERVICE,
            )
            ServiceJourneyContext.objects.create(
                journey=journey, service_plan_template=template,
                objective=f"Objectif privé de {actor.username}",
            )
            return journey

        source_journey = service_journey(self.source, "Démarche synthétique source")
        target_journey = service_journey(self.target, "Démarche synthétique destination")
        listing_url = reverse("core:participant-journeys")
        label = "Revoir mes démarches"
        counts = (Journey.objects.count(), ShareEnvelope.objects.count(),
                  ShareDelivery.objects.count(), JourneyShareAcceptance.objects.count())
        self.assertNotContains(self.client.get(self.path), label)
        self.assertEqual(self.create().status_code, 302)
        row = AccountMergeRequest.objects.get()
        self.assertNotContains(self.client.get(self.path), label)
        self.login(self.source)
        self.assertEqual(self.client.post(self.path, {
            "action": "consent", "request_id": row.pk, "password": PASSWORD,
            "profile": self.source.pk,
        }).status_code, 302)
        for actor, own, foreign in (
            (self.source, source_journey, target_journey),
            (self.target, target_journey, source_journey),
        ):
            with self.subTest(actor=actor.username):
                self.login(actor)
                preparation = self.client.get(self.path)
                self.assertContains(preparation, label)
                self.assertContains(preparation, f'href="{listing_url}"')
                self.assertIn("no-store", preparation.headers["Cache-Control"])
                self.assertNotContains(preparation, foreign.activity.title)
                self.assertNotContains(preparation, str(foreign.pk))
                listing = self.client.get(listing_url)
                own_detail_url = reverse("core:participant-journey-detail", args=[own.pk])
                foreign_detail_url = reverse("core:participant-journey-detail", args=[foreign.pk])
                self.assertContains(listing, own.activity.title)
                self.assertContains(listing, f'href="{own_detail_url}"')
                self.assertNotContains(listing, foreign.activity.title)
                self.assertNotContains(listing, foreign_detail_url)
                own_detail = self.client.get(own_detail_url)
                preview_url = reverse("sharing:journey-reuse", args=[own.pk])
                self.assertContains(own_detail, f'href="{preview_url}"')
                preview = self.client.get(preview_url)
                self.assertContains(preview, "Ce qui sera partagé")
                self.assertContains(preview, "Ce qui ne sera pas partagé")
                self.assertNotContains(preview, "Objectif privé de")
                self.assertContains(preview, f'href="{own_detail_url}"')
                self.assertEqual(self.client.get(foreign_detail_url).status_code, 404)
                self.assertEqual(self.client.get(reverse("sharing:journey-reuse", args=[foreign.pk])).status_code, 403)
                # Return to preparation in the same actor, with no implicit selection.
                self.assertContains(self.client.get(self.path), label)
                self.assertNotContains(self.client.get(self.path), foreign.activity.title)
        self.login(self.source, remembered=False)
        self.assertNotContains(self.client.get(self.path), label)
        self.login(self.outsider)
        self.assertNotContains(self.client.get(self.path), label)
        self.login(self.source)
        self.assertEqual(self.client.post(self.path, {
            "action": "withdraw", "request_id": row.pk, "profile": self.source.pk,
        }).status_code, 302)
        self.assertNotContains(self.client.get(self.path), label)
        # Withdrawal never removes the independent owner route.
        self.assertContains(self.client.get(listing_url), source_journey.activity.title)
        self.assertEqual((Journey.objects.count(), ShareEnvelope.objects.count(),
                          ShareDelivery.objects.count(), JourneyShareAcceptance.objects.count()), counts)
        for journey, actor in ((source_journey, self.source), (target_journey, self.target)):
            journey.refresh_from_db()
            self.assertEqual(journey.beneficiary_id, actor.pk)
            self.assertEqual(journey.initiated_by_id, actor.pk)
