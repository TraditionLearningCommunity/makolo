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
