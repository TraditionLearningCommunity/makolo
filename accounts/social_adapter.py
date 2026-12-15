import uuid

from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from allauth.core.exceptions import ImmediateHttpResponse
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import redirect
from django.urls import reverse
from django.db import transaction

from .google_identity import GoogleLinkRequired, link_existing_google, verified_google_email

from .models import NotificationPreference, User, UserProfile
from .validators import normalize_makolo_username


def _provisional_username() -> str:
    while True:
        candidate = f"makolo_{uuid.uuid4().hex[:10]}"
        if not User.objects.filter(username__iexact=candidate).exists():
            return candidate


class MakoloSocialAccountAdapter(DefaultSocialAccountAdapter):
    """Keep provider authentication separate from Makolo public identity."""

    def populate_user(self, request, sociallogin, data):
        user = super().populate_user(request, sociallogin, data)
        user.username = _provisional_username()
        user.username_configured = False

        email = (getattr(user, "email", "") or "").strip().lower()
        if sociallogin.account.provider != "google" and email and User.objects.filter(email__iexact=email).exists():
            email = ""
        user.email = email or None
        return user

    def pre_social_login(self, request, sociallogin):
        if sociallogin.account.provider != "google":
            return
        if sociallogin.is_existing:
            return
        connecting = sociallogin.state.get("process") == "connect"
        owner = request.user if connecting and request.user.is_authenticated else None
        if connecting and owner is None:
            return
        try:
            account = link_existing_google(
                uid=sociallogin.account.uid,
                claims=sociallogin.account.extra_data,
                authenticated_user=owner,
            )
        except GoogleLinkRequired:
            messages.info(request, "Connectez-vous une fois avec votre mot de passe Makolo, puis associez Google dans votre compte.")
            raise ImmediateHttpResponse(redirect(reverse("core:login") + "?next=" + reverse("account:home")))
        except ValidationError as exc:
            messages.error(request, exc.messages[0])
            raise ImmediateHttpResponse(redirect("account:home" if owner is not None else "core:login"))
        if account is not None:
            sociallogin.account = account
            sociallogin.user = account.user
        elif not connecting:
            # Do not reserve a contact address without verified provider proof.
            email = verified_google_email(sociallogin.account.extra_data)
            sociallogin.user.email = email or None
            sociallogin.email_addresses = [item for item in sociallogin.email_addresses if email and item.email.lower() == email and item.verified]

    @transaction.atomic
    def save_user(self, request, sociallogin, form=None):
        user = super().save_user(request, sociallogin, form=form)
        user.username = normalize_makolo_username(user.username)
        user.username_configured = False
        user.username_changed_at = None

        verified_emails = {
            (item.email or "").strip().lower()
            for item in getattr(sociallogin, "email_addresses", [])
            if getattr(item, "verified", False)
        }
        normalized_email = (user.email or "").strip().lower()
        user.email = normalized_email or None
        user.email_verified = bool(normalized_email and normalized_email in verified_emails)
        user.save(
            update_fields=[
                "username",
                "username_configured",
                "username_changed_at",
                "email",
                "email_verified",
                "updated_at",
            ]
        )

        UserProfile.objects.get_or_create(user=user)
        NotificationPreference.objects.get_or_create(user=user)
        return user
