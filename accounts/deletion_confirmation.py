"""Short-lived, account-bound confirmation for passwordless Google accounts."""
import json
import logging

from allauth.account.models import EmailAddress
from allauth.socialaccount.models import SocialAccount
from django.conf import settings
from django.core import mail, signing
from django.core.exceptions import ValidationError
from django.utils.crypto import constant_time_compare, salted_hmac


SALT = "makolo.accounts.deletion-confirmation.v1"
CONFIRMATION_MAX_AGE = 600
logger = logging.getLogger("makolo")


def can_confirm_deletion_by_email(user):
    return bool(
        user.is_active
        and not user.has_usable_password()
        and user.email
        and user.email_verified
        and SocialAccount.objects.filter(user=user, provider="google").exists()
        and EmailAddress.objects.filter(
            user=user, email__iexact=user.email, verified=True,
        ).exists()
    )


def _fingerprint(user):
    # None of these account attributes is included in the delivered token.
    data = json.dumps([
        str(user.pk), user.password, user.email, str(user.last_login),
        user.is_active, user.email_verified,
    ])
    return salted_hmac(SALT, data, algorithm="sha256").hexdigest()


def send_deletion_confirmation(user):
    from .services import email_delivery_mode

    if not can_confirm_deletion_by_email(user) or email_delivery_mode() != "external":
        raise ValidationError("L’envoi du code n’est pas disponible. Vous pouvez adresser une demande à Makolo.")
    code = signing.TimestampSigner(salt=SALT).sign(_fingerprint(user))
    try:
        delivered = mail.send_mail(
            subject="Makolo — Confirmation de suppression du compte",
            message=(
                "Une confirmation de suppression de votre compte a été demandée.\n\n"
                "Code de confirmation :\n\n"
                f"{code}\n\n"
                "Ce code est valable dix minutes. Si vous n’êtes pas à l’origine de la demande, ignorez ce message."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        )
    except Exception as exc:
        logger.warning("Account deletion confirmation delivery failed")
        raise ValidationError("Le code n’a pas pu être envoyé. Réessayez ou adressez une demande à Makolo.") from exc
    if delivered != 1:
        raise ValidationError("Le code n’a pas pu être envoyé. Réessayez ou adressez une demande à Makolo.")


def verify_deletion_confirmation(user, code):
    error = ValidationError({"confirmation_code": "Le code est invalide ou expiré."})
    if not can_confirm_deletion_by_email(user):
        raise error
    try:
        fingerprint = signing.TimestampSigner(salt=SALT).unsign(
            code, max_age=CONFIRMATION_MAX_AGE,
        )
    except (signing.BadSignature, TypeError, ValueError) as exc:
        raise error from exc
    if not constant_time_compare(fingerprint, _fingerprint(user)):
        raise error
