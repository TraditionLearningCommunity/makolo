from allauth.core.exceptions import ImmediateHttpResponse
from allauth.socialaccount.models import SocialAccount, SocialLogin
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.contrib.messages.storage.fallback import FallbackStorage
from django.test import RequestFactory, TestCase

from accounts.social_adapter import MakoloSocialAccountAdapter

User = get_user_model()


class GoogleWebLinkTests(TestCase):
    def request(self, user=None):
        request = RequestFactory().get("/auth/google/login/callback/")
        request.user = user or AnonymousUser()
        request.session = {}
        request._messages = FallbackStorage(request)
        return request

    def proof(self, email="amina@gmail.com", process="login"):
        login = SocialLogin(
            user=User(username="provisional", email=email),
            account=SocialAccount(provider="google", uid="web-google-sub", extra_data={
                "sub": "web-google-sub", "email": email, "email_verified": True,
            }),
        )
        login.state = {"process": process}
        login.lookup()
        return login

    def test_verified_gmail_reuses_existing_profile(self):
        owner = User.objects.create_user(username="amina", email="amina@gmail.com", email_verified=True)
        login = self.proof()
        MakoloSocialAccountAdapter().pre_social_login(self.request(), login)
        self.assertEqual(login.user.pk, owner.pk)
        self.assertEqual(login.account.user_id, owner.pk)
        self.assertEqual(User.objects.count(), 1)

    def test_unverified_collision_does_not_create_or_link(self):
        User.objects.create_user(username="amina", email="amina@gmail.com")
        login = self.proof()
        with self.assertRaises(ImmediateHttpResponse):
            MakoloSocialAccountAdapter().pre_social_login(self.request(), login)
        self.assertFalse(SocialAccount.objects.exists())
        self.assertEqual(User.objects.count(), 1)

    def test_authenticated_connect_links_same_profile(self):
        owner = User.objects.create_user(username="amina", email="amina@gmail.com")
        login = self.proof(process="connect")
        MakoloSocialAccountAdapter().pre_social_login(self.request(owner), login)
        self.assertEqual(login.account.user_id, owner.pk)
        self.assertEqual(User.objects.count(), 1)

    def test_authenticated_connect_cannot_claim_another_profiles_email(self):
        User.objects.create_user(username="amina", email="amina@gmail.com", email_verified=True)
        other = User.objects.create_user(username="other")
        login = self.proof(process="connect")
        with self.assertRaises(ImmediateHttpResponse):
            MakoloSocialAccountAdapter().pre_social_login(self.request(other), login)
        self.assertFalse(SocialAccount.objects.exists())
