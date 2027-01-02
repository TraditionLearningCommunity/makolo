"""Shared Google account linking policy for verified Web and native proofs."""
from allauth.account.models import EmailAddress
from allauth.socialaccount.models import SocialAccount
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import User
from .merge_security_epoch import advance_account_merge_epoch


class GoogleLinkRequired(Exception):
    """Existing account needs explicit proof of control."""


def verified_google_email(claims):
    email = claims.get("email")
    email = email.strip().lower() if isinstance(email, str) else ""
    verified = claims.get("email_verified") is True or claims.get("verified_email") is True
    return email if verified and len(email) <= 254 else ""


def authoritative_google_email(claims):
    email = verified_google_email(claims)
    hd = claims.get("hd")
    return bool(email and (email.endswith("@gmail.com") or (
        isinstance(hd, str) and hd.strip() and email.rsplit("@", 1)[-1] == hd.strip().lower()
    )))


def check_linkable(user):
    if (
        not user.is_active or user.is_staff or user.is_superuser or user.require_2fa
        or (user.account_locked_until and user.account_locked_until > timezone.now())
    ):
        raise ValidationError("Cette association Google nécessite une intervention sécurisée.")


@transaction.atomic
def link_existing_google(*, uid, claims, password=None, authenticated_user=None):
    """Return an existing SocialAccount, a newly linked account, or None.

    Only call with a provider proof already verified by the owner flow.
    Explicit authorization is either the existing account password or an
    authenticated Web connect flow; an unverified email alone never links.
    """
    existing = SocialAccount.objects.filter(provider="google", uid=uid).first()
    if existing:
        if authenticated_user is not None and existing.user_id != authenticated_user.pk:
            raise ValidationError("Ce compte Google est déjà associé à un autre compte Makolo.")
        return existing

    email = verified_google_email(claims)
    owner = User.objects.select_for_update().filter(email__iexact=email).first() if email else None
    if authenticated_user is not None:
        if owner is not None and owner.pk != authenticated_user.pk:
            raise ValidationError("Ce compte Google correspond à un autre compte Makolo.")
        owner = User.objects.select_for_update().get(pk=authenticated_user.pk)
    if owner is None:
        return None

    check_linkable(owner)
    # Recheck after acquiring the owner lock: simultaneous Web/mobile links
    # must resolve to the same canonical account.
    existing = SocialAccount.objects.filter(provider="google", uid=uid).first()
    if existing:
        if existing.user_id != owner.pk:
            raise ValidationError("Ce compte Google est déjà associé à un autre compte Makolo.")
        return existing
    if SocialAccount.objects.filter(user=owner, provider="google").exists():
        raise ValidationError("Un autre compte Google est déjà associé à ce compte Makolo.")
    if email and EmailAddress.objects.filter(email__iexact=email).exclude(user=owner).exists():
        raise ValidationError("Cette association Google ne peut pas être effectuée.")

    authoritative = authoritative_google_email(claims)
    if authenticated_user is None and not (owner.email_verified and authoritative):
        if password is None:
            raise GoogleLinkRequired()
        if not owner.has_usable_password() or not owner.check_password(password):
            raise ValidationError({"password": "Le mot de passe Makolo est incorrect."})

    try:
        with transaction.atomic():
            account = SocialAccount.objects.create(
                user=owner, provider="google", uid=uid, extra_data={"sub": uid},
            )
            if authoritative and email and owner.email == email:
                if not owner.email_verified:
                    owner.email_verified = True
                    owner.save(update_fields=["email_verified", "updated_at"])
                address = EmailAddress.objects.filter(user=owner, email__iexact=email).first()
                if address is None:
                    EmailAddress.objects.create(user=owner, email=email, verified=True, primary=True)
                elif not address.verified:
                    address.verified = True
                    address.save(update_fields=["verified"])
            advance_account_merge_epoch(owner.pk)
            return account
    except IntegrityError as exc:
        existing = SocialAccount.objects.filter(provider="google", uid=uid).first()
        if existing and existing.user_id == owner.pk:
            return existing
        raise ValidationError("Cette association Google ne peut pas être effectuée. Réessayez.") from exc
