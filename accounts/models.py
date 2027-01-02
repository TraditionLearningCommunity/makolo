import re
import uuid

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

from geography.validators import validate_timezone_name
from .validators import normalize_makolo_username, validate_makolo_username


def user_avatar_path(instance, filename):
    return f"accounts/users/{instance.id}/avatar/{filename}"


def verification_document_path(instance, filename):
    """Historical migration callable only.

    ``accounts.VerificationDocument`` has been removed from runtime ownership in
    favour of Trust, but old migrations must remain importable on a fresh DB.
    """
    user_id = getattr(instance, "user_id", None) or getattr(getattr(instance, "user", None), "id", "unknown")
    return f"accounts/users/{user_id}/verification/{filename}"


def validate_phone_number(value):
    """Accept common phone formatting while requiring a plausible digit count."""
    if value in (None, ""):
        return
    value = str(value).strip()
    if not re.fullmatch(r"\+?[0-9().\s-]+", value):
        raise ValidationError(
            "Saisissez un numéro de téléphone avec des chiffres et, si nécessaire, +, espaces, parenthèses, points ou tirets."
        )
    digit_count = len(re.sub(r"\D", "", value))
    if digit_count < 7 or digit_count > 15:
        raise ValidationError("Saisissez un numéro de téléphone contenant entre 7 et 15 chiffres.")


class GenderCode(models.TextChoices):
    MALE = "male", "Homme"
    FEMALE = "female", "Femme"
    UNSPECIFIED = "unspecified", "Non renseigné"


class LanguageCode(models.TextChoices):
    FRENCH = "fr", "Français"


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class UUIDModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class User(AbstractUser, UUIDModel, TimeStampedModel):
    """Technical account storage for the single global Makolo Profile identity.

    Business authority is never stored here. It belongs to authorization
    Role/Permission/Mandate. Trust verification is likewise owned by ``trust``.
    """

    email = models.EmailField(blank=True, null=True)
    username = models.CharField(
        max_length=150,
        unique=True,
        validators=[validate_makolo_username],
    )
    username_configured = models.BooleanField(default=True)
    username_changed_at = models.DateTimeField(blank=True, null=True)
    phone = models.CharField(
        max_length=30,
        validators=[validate_phone_number],
        blank=True,
        null=True,
    )
    birth_date = models.DateField(blank=True, null=True)
    gender = models.CharField(
        max_length=20,
        choices=GenderCode.choices,
        default=GenderCode.UNSPECIFIED,
        blank=True,
        null=True,
    )
    bio = models.TextField(blank=True, null=True)
    avatar = models.ImageField(upload_to=user_avatar_path, blank=True, null=True)
    language = models.CharField(
        max_length=20,
        choices=LanguageCode.choices,
        default=LanguageCode.FRENCH,
    )
    timezone = models.CharField(
        max_length=100,
        default="Africa/Lubumbashi",
        validators=[validate_timezone_name],
    )

    email_verified = models.BooleanField(default=False)
    phone_verified = models.BooleanField(default=False)
    onboarding_completed = models.BooleanField(default=False)
    onboarding_step = models.PositiveIntegerField(default=0)

    last_seen = models.DateTimeField(blank=True, null=True)
    last_login_ip = models.GenericIPAddressField(blank=True, null=True)
    failed_login_attempts = models.PositiveIntegerField(default=0)
    account_locked_until = models.DateTimeField(blank=True, null=True)
    require_2fa = models.BooleanField(default=False)

    website = models.URLField(blank=True, null=True)
    linkedin_url = models.URLField(blank=True, null=True)
    facebook_url = models.URLField(blank=True, null=True)
    instagram_url = models.URLField(blank=True, null=True)
    tiktok_url = models.URLField(blank=True, null=True)
    x_url = models.URLField(blank=True, null=True)
    youtube_url = models.URLField(blank=True, null=True)

    metadata = models.JSONField(default=dict, blank=True)
    preferences = models.JSONField(default=dict, blank=True)

    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = []

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                Lower("username"),
                name="accounts_user_username_ci_unique",
            ),
            models.UniqueConstraint(
                Lower("email"),
                condition=Q(email__isnull=False) & ~Q(email=""),
                name="accounts_user_email_ci_unique",
            ),
        ]
        indexes = [
            models.Index(fields=["email"]),
            models.Index(fields=["username"]),
            models.Index(fields=["phone"]),
            models.Index(fields=["created_at"]),
        ]

    def save(self, *args, **kwargs):
        self.username = normalize_makolo_username(self.username)
        if self.email:
            self.email = self.email.strip().lower()
        else:
            self.email = None
        super().save(*args, **kwargs)

    def __str__(self):
        return f"@{self.username}"

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()


class UserProfile(UUIDModel, TimeStampedModel):
    """One-to-one extension of the global Profile, never a second identity."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    company_name = models.CharField(max_length=255, blank=True, null=True)
    organization_name = models.CharField(max_length=255, blank=True, null=True)
    profession = models.CharField(max_length=255, blank=True, null=True)
    country = models.CharField(max_length=100, blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    latitude = models.FloatField(blank=True, null=True)
    longitude = models.FloatField(blank=True, null=True)
    theme = models.CharField(max_length=50, default="system")
    public_profile = models.BooleanField(default=True)
    searchable = models.BooleanField(default=True)

    def derive_profile_completed(self):
        """Compatibility helper for callers; completion itself is never persisted."""
        return bool(self.user.first_name and self.user.last_name and self.city)

    def __str__(self):
        return f"@{self.user.username} Profile"


class UserDevice(UUIDModel, TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="devices",
    )
    device_key_hash = models.CharField(max_length=64, blank=True, default="", db_index=True)
    device_name = models.CharField(max_length=255)
    device_type = models.CharField(max_length=100)
    browser = models.CharField(max_length=100, blank=True, null=True)
    os = models.CharField(max_length=100, blank=True, null=True)
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    trusted = models.BooleanField(default=False)
    last_used = models.DateTimeField(blank=True, null=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "device_key_hash"],
                condition=~Q(device_key_hash=""),
                name="accounts_device_user_key_unique",
            )
        ]

    def __str__(self):
        return f"@{self.user.username} - {self.device_name}"


class UserSession(UUIDModel, TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sessions",
    )
    session_key = models.CharField(max_length=255)
    ip_address = models.GenericIPAddressField()
    user_agent = models.TextField()
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(blank=True, null=True)
    active = models.BooleanField(default=True)
    metadata = models.JSONField(default=dict, blank=True)

    def __str__(self):
        return f"@{self.user.username} session"


class NotificationPreference(UUIDModel, TimeStampedModel):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notification_preferences",
    )
    email_notifications = models.BooleanField(default=True)
    sms_notifications = models.BooleanField(default=True)
    push_notifications = models.BooleanField(default=True)
    marketing_notifications = models.BooleanField(default=False)
    security_notifications = models.BooleanField(default=True)
    event_notifications = models.BooleanField(default=True)
    service_notifications = models.BooleanField(default=True)
    opportunity_notifications = models.BooleanField(default=True)
    quiet_hours_enabled = models.BooleanField(default=False)
    quiet_hours_start = models.TimeField(blank=True, null=True)
    quiet_hours_end = models.TimeField(blank=True, null=True)

    def __str__(self):
        return f"@{self.user.username} notification preferences"


# A Profile is the only owner of its presentation privacy choices.
# These policies never duplicate the canonical values in Accounts or Topics.
class ProfileVisibilityTargetKind(models.TextChoices):
    FIELD = "field", "Information de profil"
    INTEREST = "interest", "Centre d'intérêt"
    OPEN_TO = "open_to", "Ouvert à"


# Sensitive account information (email, phone, birth date, exact address,
# coordinates, tokens) is deliberately absent from this allowlist.
PROFILE_VISIBILITY_FIELDS = (
    "name",
    "avatar",
    "bio",
    "profession",
    "country",
    "city",
    "company_name",
    "organization_name",
    "website",
    "linkedin_url",
    "facebook_url",
    "instagram_url",
    "tiktok_url",
    "x_url",
    "youtube_url",
    "interests",
    "open_to",
)


class ProfileVisibilityPolicy(UUIDModel, TimeStampedModel):
    """Owner-controlled visibility of one canonical, publishable Profile fact.

    An absent policy leaves existing owner-domain visibility in force until
    the resolver is integrated. A saved policy with no audiences means private.
    """

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="visibility_policies",
    )
    target_kind = models.CharField(max_length=16, choices=ProfileVisibilityTargetKind.choices)
    field_key = models.CharField(max_length=48, blank=True, default="")
    interest = models.ForeignKey(
        "topics.ProfileInterest",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="visibility_policies",
    )
    open_to = models.ForeignKey(
        "topics.ProfileOpenTo",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="visibility_policies",
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(target_kind="field", field_key__in=tuple(PROFILE_VISIBILITY_FIELDS),
                      interest__isnull=True, open_to__isnull=True)
                    | Q(target_kind="interest", field_key="", interest__isnull=False, open_to__isnull=True)
                    | Q(target_kind="open_to", field_key="", interest__isnull=True, open_to__isnull=False)
                ),
                name="prof_visibility_target_shape",
            ),
            models.UniqueConstraint(
                fields=["owner", "field_key"],
                condition=Q(target_kind="field"),
                name="prof_vis_uniq_field",
            ),
            models.UniqueConstraint(
                fields=["owner", "interest"],
                condition=Q(target_kind="interest"),
                name="prof_vis_uniq_interest",
            ),
            models.UniqueConstraint(
                fields=["owner", "open_to"],
                condition=Q(target_kind="open_to"),
                name="prof_vis_uniq_open_to",
            ),
        ]
        indexes = [
            models.Index(fields=["owner", "target_kind"], name="prof_visibility_owner_idx"),
        ]

    def clean(self):
        super().clean()
        if self.target_kind == ProfileVisibilityTargetKind.FIELD:
            if self.field_key not in PROFILE_VISIBILITY_FIELDS or self.interest_id or self.open_to_id:
                raise ValidationError("La cible de confidentialité du Profil n'est pas autorisée.")
        elif self.target_kind == ProfileVisibilityTargetKind.INTEREST:
            if self.field_key or not self.interest_id or self.open_to_id:
                raise ValidationError("Une politique d'intérêt exige un intérêt unique.")
            if self.owner_id and self.interest.profile_id != self.owner_id:
                raise ValidationError("Cet intérêt n'appartient pas au Profil.")
        elif self.target_kind == ProfileVisibilityTargetKind.OPEN_TO:
            if self.field_key or self.interest_id or not self.open_to_id:
                raise ValidationError("Une politique Ouvert à exige une déclaration unique.")
            if self.owner_id and self.open_to.profile_id != self.owner_id:
                raise ValidationError("Cette déclaration n'appartient pas au Profil.")
        else:
            raise ValidationError("Type de cible de confidentialité inconnu.")

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


class ProfileVisibilityAudienceKind(models.TextChoices):
    PUBLIC = "public", "Tout le monde"
    MY_COLLECTIVES = "my_collectives", "Mes collectifs"
    SELECTED_SPACE = "selected_space", "Espace choisi"
    SELECTED_TEAM = "selected_team", "Équipe choisie"
    SELECTED_GROUP = "selected_group", "Groupe choisi"
    SELECTED_PROFILE = "selected_profile", "Personne choisie"


class ProfileVisibilityAudience(UUIDModel):
    """An additive audience rule; current membership is resolved at read time.

    No rows = owner only. PUBLIC makes other audience rules redundant, but they
    can coexist. Membership grants visibility only when the owner chose it.
    """

    policy = models.ForeignKey(
        ProfileVisibilityPolicy,
        on_delete=models.CASCADE,
        related_name="audiences",
    )
    kind = models.CharField(max_length=24, choices=ProfileVisibilityAudienceKind.choices)
    selected_profile = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="profile_visibility_grants_received",
    )
    selected_space = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="profile_visibility_audiences",
    )
    selected_team = models.ForeignKey(
        "organizations.Team",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="profile_visibility_audiences",
    )
    selected_group = models.ForeignKey(
        "groups.Group",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="profile_visibility_audiences",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(kind__in=("public", "my_collectives"),
                      selected_profile__isnull=True, selected_space__isnull=True,
                      selected_team__isnull=True, selected_group__isnull=True)
                    | Q(kind="selected_profile", selected_profile__isnull=False,
                        selected_space__isnull=True, selected_team__isnull=True,
                        selected_group__isnull=True)
                    | Q(kind="selected_space", selected_profile__isnull=True,
                        selected_space__isnull=False, selected_team__isnull=True,
                        selected_group__isnull=True)
                    | Q(kind="selected_team", selected_profile__isnull=True,
                        selected_space__isnull=True, selected_team__isnull=False,
                        selected_group__isnull=True)
                    | Q(kind="selected_group", selected_profile__isnull=True,
                        selected_space__isnull=True, selected_team__isnull=True,
                        selected_group__isnull=False)
                ),
                name="prof_visibility_audience_shape",
            ),
            models.UniqueConstraint(
                fields=["policy", "kind"],
                condition=Q(kind__in=("public", "my_collectives")),
                name="prof_vis_uniq_broad",
            ),
            models.UniqueConstraint(
                fields=["policy", "selected_profile"],
                condition=Q(kind="selected_profile"),
                name="prof_vis_uniq_profile",
            ),
            models.UniqueConstraint(
                fields=["policy", "selected_space"],
                condition=Q(kind="selected_space"),
                name="prof_vis_uniq_space",
            ),
            models.UniqueConstraint(
                fields=["policy", "selected_team"],
                condition=Q(kind="selected_team"),
                name="prof_vis_uniq_team",
            ),
            models.UniqueConstraint(
                fields=["policy", "selected_group"],
                condition=Q(kind="selected_group"),
                name="prof_vis_uniq_group",
            ),
        ]
        indexes = [
            models.Index(fields=["policy", "kind"], name="prof_visibility_aud_idx"),
        ]

    def clean(self):
        super().clean()
        expected = {
            ProfileVisibilityAudienceKind.PUBLIC: None,
            ProfileVisibilityAudienceKind.MY_COLLECTIVES: None,
            ProfileVisibilityAudienceKind.SELECTED_PROFILE: "selected_profile_id",
            ProfileVisibilityAudienceKind.SELECTED_SPACE: "selected_space_id",
            ProfileVisibilityAudienceKind.SELECTED_TEAM: "selected_team_id",
            ProfileVisibilityAudienceKind.SELECTED_GROUP: "selected_group_id",
        }
        if self.kind not in expected:
            raise ValidationError("Audience de confidentialité inconnue.")
        selected = {
            key for key in (
                "selected_profile_id", "selected_space_id",
                "selected_team_id", "selected_group_id"
            ) if getattr(self, key)
        }
        required = expected[self.kind]
        if selected != ({required} if required else set()):
            raise ValidationError("L'audience ne correspond pas à son destinataire.")

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


class EmailVerificationRequest(models.Model):
    """One expiring request per account, not a second contact identity."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    email = models.EmailField(blank=True)
    digest = models.CharField(max_length=64, unique=True, null=True)
    fingerprint = models.CharField(max_length=64, blank=True)
    expires_at = models.DateTimeField()
    last_requested_at = models.DateTimeField()
    window_started_at = models.DateTimeField()
    request_count = models.PositiveSmallIntegerField(default=0)


class GoogleNativeChallenge(models.Model):
    """Short-lived single-use native identity proof; never a session."""

    digest = models.CharField(max_length=64, primary_key=True)
    audience = models.CharField(max_length=255)
    expires_at = models.DateTimeField(db_index=True)
    consumed = models.BooleanField(default=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.CASCADE,
    )


class PrivacyRequestTopic(models.TextChoices):
    ACCESS = "access", "Accès à mes données"
    RECTIFICATION = "rectification", "Rectification de mes données"
    DELETION = "deletion", "Suppression de mon compte ou de mes données"
    RESTRICTION = "restriction", "Limitation ou opposition à un traitement"
    OTHER = "other", "Autre question"


class PrivacyRequest(models.Model):
    """A private request addressed to Accounts, not proof of identity or deletion."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    topic = models.CharField(max_length=20, choices=PrivacyRequestTopic.choices)
    contact_email = models.EmailField()
    message = models.TextField(max_length=2000, blank=True)
    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="privacy_requests",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="closed_privacy_requests",
    )
    resolution = models.TextField(max_length=2000, blank=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [models.Index(fields=["closed_at", "created_at"], name="acct_privacy_queue_idx")]

class AccountMergeStatus(models.TextChoices):
    OPEN = "open", "En préparation"
    CANCELLED = "cancelled", "Annulée"
    DECLINED = "declined", "Refusée"


class AccountMergeRequest(UUIDModel, TimeStampedModel):
    """Consent workflow only; never an authorization to move business data."""

    target = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="account_merges_targeted",
    )
    status = models.CharField(
        max_length=16, choices=AccountMergeStatus.choices,
        default=AccountMergeStatus.OPEN,
    )
    expires_at = models.DateTimeField(db_index=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(status="open", closed_at__isnull=True)
                    | Q(status__in=["cancelled", "declined"], closed_at__isnull=False)
                ),
                name="acct_merge_req_closed_shape",
            ),
        ]


class AccountMergeParticipant(UUIDModel):
    """Explicit consent of one account to the fixed set of participants."""

    request = models.ForeignKey(
        AccountMergeRequest, on_delete=models.CASCADE, related_name="participants",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        related_name="merge_participations",
    )
    consented_at = models.DateTimeField(null=True, blank=True)
    consent_revision = models.PositiveIntegerField(default=0)
    consent_fingerprint = models.CharField(max_length=64, blank=True, default="")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["request", "user"], name="acct_merge_participant_unique",
            ),
            models.CheckConstraint(
                condition=(
                    Q(consented_at__isnull=True, consent_fingerprint="")
                    | (Q(consented_at__isnull=False) & ~Q(consent_fingerprint=""))
                ),
                name="acct_merge_consent_shape",
            ),
        ]


class AccountMergeInterestChoice(UUIDModel):
    """Append-only proposal, not authority to transfer or disclose an Interest."""

    participant = models.ForeignKey(
        AccountMergeParticipant, on_delete=models.PROTECT, related_name="interest_choices",
    )
    interest_id = models.UUIDField()
    sequence = models.PositiveIntegerField()
    scope_fingerprint = models.CharField(max_length=64)
    disposition = models.CharField(max_length=24, choices=[
        ("exclude", "Ne pas proposer le transfert"),
        ("request_private", "Proposer un rattachement privé"),
    ])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["participant", "interest_id", "sequence"],
                                    name="acct_merge_interest_seq_unique"),
            models.CheckConstraint(condition=Q(sequence__gt=0),
                                   name="acct_merge_interest_seq_positive"),
            models.CheckConstraint(condition=Q(disposition__in=["exclude", "request_private"]),
                                   name="acct_merge_interest_choice_valid"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Une disposition enregistrée reste historique.")
        return super().save(*args, **kwargs)



class AccountMergeOpenToChoice(UUIDModel):
    """Append-only proposal, not authority to transfer or activate a solicitation preference."""

    participant = models.ForeignKey(
        AccountMergeParticipant, on_delete=models.PROTECT, related_name="open_to_choices",
    )
    open_to_id = models.UUIDField()
    sequence = models.PositiveIntegerField()
    scope_fingerprint = models.CharField(max_length=64)
    disposition = models.CharField(max_length=24, choices=[
        ("exclude", "Ne pas proposer le transfert"),
        ("request_review", "Soumettre à examen propriétaire"),
    ])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["participant", "open_to_id", "sequence"],
                                    name="acct_merge_open_to_seq_unique"),
            models.CheckConstraint(condition=Q(sequence__gt=0),
                                   name="acct_merge_open_to_seq_positive"),
            models.CheckConstraint(condition=Q(disposition__in=["exclude", "request_review"]),
                                   name="acct_merge_open_to_choice_valid"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Une disposition enregistrée reste historique.")
        return super().save(*args, **kwargs)



class AccountMergeIdentityDeclaration(UUIDModel):
    """One participant's voluntary declaration, not verified identity."""

    participant = models.ForeignKey(
        AccountMergeParticipant, on_delete=models.PROTECT, related_name="identity_declarations",
    )
    sequence = models.PositiveIntegerField()
    scope_fingerprint = models.CharField(max_length=64)
    disposition = models.CharField(max_length=24, choices=[
        ("declare_common", "Déclarer un titulaire commun"),
        ("request_review", "Souhaiter un examen par les propriétaires"),
        ("withhold", "Ne pas faire de déclaration"),
    ])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["participant", "sequence"],
                                    name="acct_merge_identity_seq_unique"),
            models.CheckConstraint(condition=Q(sequence__gt=0),
                                   name="acct_merge_identity_seq_positive"),
            models.CheckConstraint(condition=Q(disposition__in=["declare_common", "request_review", "withhold"]),
                                   name="acct_merge_identity_choice_valid"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Une déclaration enregistrée reste historique.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Une déclaration enregistrée reste historique.")


class AccountMergeIdentityEvidenceChoice(UUIDModel):
    """Private proposal to use an individual Trust result; not evidence disclosure."""

    participant = models.ForeignKey(
        AccountMergeParticipant, on_delete=models.PROTECT, related_name="identity_evidence_choices",
    )
    claim_id = models.UUIDField()
    sequence = models.PositiveIntegerField()
    scope_fingerprint = models.CharField(max_length=64)
    disposition = models.CharField(max_length=16, choices=[
        ("offer", "Proposer le résultat de vérification"),
        ("withdraw", "Retirer la proposition"),
    ])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["participant", "claim_id", "sequence"],
                                    name="acct_merge_evidence_seq_unique"),
            models.CheckConstraint(condition=Q(sequence__gt=0),
                                   name="acct_merge_evidence_seq_positive"),
            models.CheckConstraint(condition=Q(disposition__in=["offer", "withdraw"]),
                                   name="acct_merge_evidence_choice_valid"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Une proposition enregistrée reste historique.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Une proposition enregistrée reste historique.")


class AccountMergeRelationReview(UUIDModel):
    """Fixed independent reviewer and scope proposal, never an authority grant."""
    request = models.ForeignKey(AccountMergeRequest, on_delete=models.PROTECT, related_name="relation_reviews")
    proposer = models.ForeignKey(AccountMergeParticipant, on_delete=models.PROTECT, related_name="relation_review_proposals")
    reviewer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="account_relation_reviews")
    sequence = models.PositiveIntegerField()
    scope_fingerprint = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["request", "sequence"], name="acct_relation_review_seq_unique"),
            models.CheckConstraint(condition=Q(sequence__gt=0), name="acct_relation_review_seq_positive"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Une proposition d'examen reste historique.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Une proposition d'examen reste historique.")


class AccountMergeRelationAudienceChoice(UUIDModel):
    """A participant's approval or withdrawal for one exact reviewer and scope."""
    review = models.ForeignKey(AccountMergeRelationReview, on_delete=models.PROTECT, related_name="audience_choices")
    participant = models.ForeignKey(AccountMergeParticipant, on_delete=models.PROTECT, related_name="relation_audience_choices")
    sequence = models.PositiveIntegerField()
    disposition = models.CharField(max_length=16, choices=[("approve", "Autoriser cet examen"), ("withdraw", "Retirer mon autorisation")])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["review", "participant", "sequence"], name="acct_relation_audience_seq_unique"),
            models.CheckConstraint(condition=Q(sequence__gt=0), name="acct_relation_audience_seq_positive"),
            models.CheckConstraint(condition=Q(disposition__in=["approve", "withdraw"]), name="acct_relation_audience_choice_valid"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Une autorisation enregistrée reste historique.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Une autorisation enregistrée reste historique.")


class AccountMergeRelationDecision(UUIDModel):
    """Independent reviewer's decision about presented materials, not a factual identity assertion."""
    review = models.ForeignKey(AccountMergeRelationReview, on_delete=models.PROTECT, related_name="decisions")
    sequence = models.PositiveIntegerField()
    audience_fingerprint = models.CharField(max_length=64)
    disposition = models.CharField(max_length=16, choices=[
        ("accepted", "Éléments acceptés pour cet examen"),
        ("not_accepted", "Éléments non acceptés"),
        ("insufficient", "Éléments insuffisants"),
        ("withdraw", "Retirer ma décision"),
    ])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["review", "sequence"], name="acct_relation_decision_seq_unique"),
            models.CheckConstraint(condition=Q(sequence__gt=0), name="acct_relation_decision_seq_positive"),
            models.CheckConstraint(condition=Q(disposition__in=["accepted", "not_accepted", "insufficient", "withdraw"]), name="acct_relation_decision_choice_valid"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Une décision enregistrée reste historique.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Une décision enregistrée reste historique.")


class AccountMergeBookmarkChoice(UUIDModel):
    """Source proposal about its own visible bookmark, never an access grant."""
    participant = models.ForeignKey(AccountMergeParticipant, on_delete=models.PROTECT, related_name="bookmark_choices")
    kind = models.CharField(max_length=16, choices=[("activity", "Activité"), ("opportunity", "Opportunité")])
    bookmark_id = models.UUIDField()
    sequence = models.PositiveIntegerField()
    scope_fingerprint = models.CharField(max_length=64)
    disposition = models.CharField(max_length=12, choices=[("offer", "Proposer cette référence"), ("exclude", "Ne pas proposer ou retirer")])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["participant", "kind", "bookmark_id", "sequence"], name="acct_bookmark_choice_seq_unique"),
            models.CheckConstraint(condition=Q(sequence__gt=0), name="acct_bookmark_choice_seq_positive"),
            models.CheckConstraint(condition=Q(kind__in=["activity", "opportunity"], disposition__in=["offer", "exclude"]), name="acct_bookmark_choice_valid"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Une proposition enregistrée reste historique.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Une proposition enregistrée reste historique.")


class AccountMergeBookmarkDecision(UUIDModel):
    """Explicit destination's ordinary owner action, not a merged source record."""
    proposal = models.ForeignKey(AccountMergeBookmarkChoice, on_delete=models.PROTECT, related_name="decisions")
    sequence = models.PositiveIntegerField()
    scope_fingerprint = models.CharField(max_length=64)
    disposition = models.CharField(max_length=12, choices=[("saved", "Référence enregistrée"), ("kept", "Enregistrement déjà présent"), ("declined", "Ne pas enregistrer")])
    target_bookmark_id = models.UUIDField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["proposal", "sequence"], name="acct_bookmark_decision_seq_unique"),
            models.CheckConstraint(condition=Q(sequence__gt=0), name="acct_bookmark_decision_seq_positive"),
            models.CheckConstraint(condition=(Q(disposition="declined", target_bookmark_id__isnull=True) | Q(disposition__in=["saved", "kept"], target_bookmark_id__isnull=False)), name="acct_bookmark_decision_valid"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Une décision enregistrée reste historique.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Une décision enregistrée reste historique.")


class AccountMergeGroupTransferProposal(UUIDModel):
    """Source-owner proposal for a distinct ordinary Group transmission."""
    participant = models.ForeignKey(AccountMergeParticipant, on_delete=models.PROTECT, related_name="group_transfer_proposals")
    group_id = models.UUIDField()
    sequence = models.PositiveIntegerField()
    scope_fingerprint = models.CharField(max_length=64)
    disposition = models.CharField(max_length=12, choices=[("offer", "Proposer la transmission"), ("withdraw", "Retirer la proposition")])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["participant", "group_id", "sequence"], name="acct_group_proposal_seq_unique"),
            models.CheckConstraint(condition=Q(sequence__gt=0), name="acct_group_proposal_seq_positive"),
            models.CheckConstraint(condition=Q(disposition__in=["offer", "withdraw"]), name="acct_group_proposal_valid"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Une proposition enregistrée reste historique.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Une proposition enregistrée reste historique.")


class AccountMergeGroupTransferAcceptance(UUIDModel):
    """Destination decision about this exact proposed ordinary transmission."""
    proposal = models.ForeignKey(AccountMergeGroupTransferProposal, on_delete=models.PROTECT, related_name="acceptances")
    sequence = models.PositiveIntegerField()
    scope_fingerprint = models.CharField(max_length=64)
    disposition = models.CharField(max_length=12, choices=[("accept", "Accepter la proposition"), ("decline", "Refuser ou retirer l'accord")])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["proposal", "sequence"], name="acct_group_accept_seq_unique"),
            models.CheckConstraint(condition=Q(sequence__gt=0), name="acct_group_accept_seq_positive"),
            models.CheckConstraint(condition=Q(disposition__in=["accept", "decline"]), name="acct_group_accept_valid"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Une décision enregistrée reste historique.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Une décision enregistrée reste historique.")


class AccountMergeGroupTransferReceipt(UUIDModel):
    """Historical fact of completed ordinary owner transmission, not merge closure."""
    acceptance = models.OneToOneField(AccountMergeGroupTransferAcceptance, on_delete=models.PROTECT, related_name="receipt")
    execution_revision = models.CharField(max_length=64)
    original_owner_mandate_id = models.UUIDField()
    destination_owner_mandate_id = models.UUIDField()
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Un reçu enregistré reste historique.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Un reçu enregistré reste historique.")


class AccountMergeReviewCheckpoint(UUIDModel):
    """Append-only observation of a preparation review, never final consent."""

    request = models.ForeignKey(AccountMergeRequest, on_delete=models.PROTECT,
                                related_name="review_checkpoints")
    sequence = models.PositiveIntegerField()
    schema_version = models.PositiveIntegerField()
    observation_fingerprint = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["request", "sequence"],
                                    name="acct_merge_review_seq_unique"),
            models.CheckConstraint(condition=Q(sequence__gt=0, schema_version__gt=0),
                                   name="acct_merge_review_positive"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Un examen enregistré reste historique.")
        return super().save(*args, **kwargs)


class AccountMergePreparationAcknowledgement(UUIDModel):
    """Participant acknowledgment of a partial review, never consent to execute."""
    checkpoint = models.ForeignKey(AccountMergeReviewCheckpoint, on_delete=models.PROTECT, related_name="participant_acknowledgements")
    participant = models.ForeignKey(AccountMergeParticipant, on_delete=models.PROTECT, related_name="preparation_acknowledgements")
    sequence = models.PositiveIntegerField()
    disposition = models.CharField(max_length=16, choices=[
        ("acknowledge", "Prendre connaissance de cet examen"),
        ("withdraw", "Retirer ma prise de connaissance"),
    ])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["checkpoint", "participant", "sequence"], name="acct_merge_ack_seq_unique"),
            models.CheckConstraint(condition=Q(sequence__gt=0), name="acct_merge_ack_seq_positive"),
            models.CheckConstraint(condition=Q(disposition__in=["acknowledge", "withdraw"]), name="acct_merge_ack_choice_valid"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Une prise de connaissance enregistrée reste historique.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Une prise de connaissance enregistrée reste historique.")


class AccountMergeSecurityEpoch(models.Model):
    """Technical monotone binding/recovery generation owned by one account."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, primary_key=True,
                                on_delete=models.CASCADE, related_name="merge_security_epoch")
    generation = models.PositiveBigIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)
