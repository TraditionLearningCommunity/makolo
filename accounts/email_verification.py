"""Owner-controlled email proof. User.email/email_verified remain canonical."""
import hashlib
import json
import logging
import secrets
from datetime import timedelta

from allauth.account.models import EmailAddress
from django.conf import settings
from django.core import mail
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import IntegrityError, transaction
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac

from .models import EmailVerificationRequest, User
from .merge_security_epoch import advance_account_merge_epoch, recovery_binding_snapshot
from .services import email_delivery_mode

logger = logging.getLogger("makolo")
INVALID_LINK = "Ce lien est invalide ou expiré. Demandez un nouveau lien depuis votre compte."


class EmailRateLimited(ValidationError):
    pass


def _digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _fingerprint(user):
    return salted_hmac(
        "makolo.accounts.email-verification.v1",
        json.dumps([str(user.pk), user.email, user.email_verified, user.password, user.is_active]),
        algorithm="sha256",
    ).hexdigest()


def _available(email, user):
    return not (
        User.objects.filter(email__iexact=email).exclude(pk=user.pk).exists()
        or EmailAddress.objects.filter(email__iexact=email).exclude(user=user).exists()
    )


def _valid(row, user):
    return bool(
        row and row.digest and row.expires_at > timezone.now() and user.is_active
        and constant_time_compare(row.fingerprint, _fingerprint(user))
    )


def email_status(user):
    row = EmailVerificationRequest.objects.filter(user=user).first()
    return {
        "email": user.email,
        "email_verified": bool(user.email and user.email_verified),
        "pending_email": row.email if _valid(row, user) else None,
        "has_password": user.has_usable_password(),
        "email_delivery": email_delivery_mode(),
    }


def request_verification(*, user, email, password=""):
    email = (email or "").strip().lower()
    validate_email(email)
    if len(email) > 254:
        raise ValidationError("Indiquez une adresse e-mail valide.")
    mode = email_delivery_mode()
    if mode == "local_only" and not (settings.IS_DEVELOPMENT or settings.IS_TEST or settings.IS_E2E):
        raise ValidationError("L’envoi d’e-mails n’est pas disponible actuellement. Réessayez plus tard.")
    with transaction.atomic():
        user = User.objects.select_for_update().filter(pk=user.pk, is_active=True).first()
        if user is None:
            raise ValidationError("Cette demande n’est plus disponible.")
        if email == user.email and user.email_verified:
            raise ValidationError("Cette adresse est déjà vérifiée.")
        if email != user.email and not user.check_password(password):
            if not user.has_usable_password():
                raise ValidationError("Pour modifier votre adresse, définissez d’abord un mot de passe avec votre adresse vérifiée actuelle.")
            raise ValidationError("Le mot de passe actuel est incorrect.")
        if not _available(email, user):
            raise ValidationError("Cette adresse ne peut pas être utilisée.")
        now = timezone.now()
        row = EmailVerificationRequest.objects.filter(user=user).first()
        if row and now - row.last_requested_at < timedelta(seconds=60):
            raise EmailRateLimited("Patientez une minute avant de demander un nouveau lien.")
        window = row.window_started_at if row and now - row.window_started_at < timedelta(hours=1) else now
        count = row.request_count if row and window == row.window_started_at else 0
        if count >= 5:
            raise EmailRateLimited("Trop de demandes. Réessayez plus tard.")
        token = secrets.token_urlsafe(32)
        digest = _digest(token)
        EmailVerificationRequest.objects.update_or_create(user=user, defaults={
            "email": email,
            "digest": digest,
            "fingerprint": _fingerprint(user),
            "expires_at": now + timedelta(hours=1),
            "last_requested_at": now,
            "window_started_at": window,
            "request_count": count + 1,
        })
    url = settings.MAKOLO_PUBLIC_BASE_URL + reverse("account:email-confirm") + "#" + token
    try:
        if mode == "local_only" and settings.EMAIL_BACKEND == "django.core.mail.backends.dummy.EmailBackend":
            raise RuntimeError("No delivery backend")
        context = {"confirmation_url": url}
        sent = mail.send_mail(
            subject="Makolo — Confirmez votre adresse e-mail",
            message=render_to_string("accounts/emails/verify_email.txt", context),
            html_message=render_to_string("accounts/emails/verify_email.html", context),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email],
            fail_silently=False,
        )
        if sent != 1:
            raise RuntimeError("No message accepted")
    except Exception as exc:
        EmailVerificationRequest.objects.filter(user=user, digest=digest).update(digest=None, email="", fingerprint="")
        logger.warning("Email verification delivery failed")
        raise ValidationError("Le lien n’a pas pu être envoyé. Réessayez plus tard.") from exc
    return {"email_delivery": mode, **email_status(user)}


@transaction.atomic
def confirm_email(token):
    if not isinstance(token, str) or len(token) != 43:
        raise ValidationError(INVALID_LINK)
    digest = _digest(token)
    owner = EmailVerificationRequest.objects.filter(digest=digest).values_list("user_id", flat=True).first()
    if owner is None:
        raise ValidationError(INVALID_LINK)
    user = User.objects.select_for_update().filter(pk=owner).first()
    row = EmailVerificationRequest.objects.filter(user_id=owner, digest=digest).first()
    if not user or not _valid(row, user):
        raise ValidationError(INVALID_LINK)
    if not _available(row.email, user):
        raise ValidationError("Cette adresse ne peut pas être utilisée. Choisissez-en une autre.")
    try:
        with transaction.atomic():
            before = recovery_binding_snapshot(user)
            user.email = row.email
            user.email_verified = True
            user.save(update_fields=["email", "email_verified", "updated_at"])
            EmailAddress.objects.filter(user=user).exclude(email__iexact=row.email).delete()
            address = EmailAddress.objects.filter(user=user, email__iexact=row.email).first()
            if address is None:
                EmailAddress.objects.create(user=user, email=row.email, verified=True, primary=True)
            else:
                address.email = row.email
                address.verified = True
                address.primary = True
                address.save(update_fields=["email", "verified", "primary"])
            row.digest = None
            row.email = ""
            row.fingerprint = ""
            row.save(update_fields=["digest", "email", "fingerprint"])
            if recovery_binding_snapshot(user) != before:
                advance_account_merge_epoch(user.pk)
    except IntegrityError as exc:
        raise ValidationError("Cette adresse ne peut pas être utilisée. Choisissez-en une autre.") from exc
