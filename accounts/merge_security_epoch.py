"""Q07 monotone generation of qualified owner credential-binding events.

No global User.save receiver, no provider calls and no authority inference.
The known owner mutation paths advance in their existing transaction. The
allauth disconnect path uses the ORM delete collector, whose post_delete
receiver is inside that same transaction.
"""
from allauth.account.models import EmailAddress
from allauth.socialaccount.models import SocialAccount
from django.contrib.auth import get_user_model
from django.db import DEFAULT_DB_ALIAS, transaction
from django.db.models import F
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils import timezone

from .models import AccountMergeSecurityEpoch


def ensure_account_merge_epoch(user_id, *, using=DEFAULT_DB_ALIAS):
    """Initialize only when explicitly preparing or changing an account."""
    if not transaction.get_connection(using).in_atomic_block:
        raise RuntimeError("Account merge epoch requires the owner transaction.")
    row, _ = AccountMergeSecurityEpoch.objects.using(using).get_or_create(user_id=user_id)
    return row


def read_account_merge_epoch(user_id, *, using=DEFAULT_DB_ALIAS):
    """Read-only; a missing epoch is not initialized by a projection."""
    return AccountMergeSecurityEpoch.objects.using(using).filter(
        user_id=user_id,
    ).values_list("generation", flat=True).first()


def lock_existing_account_merge_epochs(user_ids):
    """Call after locking User rows in their established stable order."""
    list(AccountMergeSecurityEpoch.objects.select_for_update()
         .filter(user_id__in=user_ids).order_by("user_id"))


def advance_account_merge_epoch(user_id, *, using=DEFAULT_DB_ALIAS):
    """Owner event: atomic increment, never a reset or a proof/confirmation."""
    ensure_account_merge_epoch(user_id, using=using)
    AccountMergeSecurityEpoch.objects.using(using).filter(user_id=user_id).update(
        generation=F("generation") + 1, updated_at=timezone.now(),
    )


def recovery_binding_snapshot(user):
    """Private owner state; for meaningful change detection, never persisted."""
    return (user.email, user.email_verified,
            tuple(EmailAddress.objects.filter(user=user).order_by("pk")
                  .values_list("pk", "email", "verified", "primary")))


@receiver(post_delete, sender=SocialAccount, dispatch_uid="accounts.q07.social-binding-deleted")
def social_binding_deleted(sender, instance, using, origin=None, **kwargs):
    # Django Collector sends post_delete inside its transaction. Physical
    # User deletion must not recreate a row already collected for cascade.
    User = get_user_model()
    if isinstance(origin, User) or getattr(origin, "model", None) is User:
        return
    advance_account_merge_epoch(instance.user_id, using=using)
