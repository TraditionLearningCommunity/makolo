from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from organizations.follow_visibility import space_follow_subject_visible


class OrganizationFollowSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    organization_id = serializers.SerializerMethodField()
    organization_name = serializers.SerializerMethodField()
    organization_slug = serializers.SerializerMethodField()
    subject_visible = serializers.SerializerMethodField()
    notify_new_events = serializers.BooleanField(read_only=True)
    notify_announcements = serializers.BooleanField(read_only=True)
    email_new_events = serializers.BooleanField(read_only=True)
    email_announcements = serializers.BooleanField(read_only=True)
    followed_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)

    @extend_schema_field(serializers.BooleanField())
    def get_subject_visible(self, obj):
        return space_follow_subject_visible(obj.organization)

    @extend_schema_field(serializers.UUIDField(allow_null=True))
    def get_organization_id(self, obj):
        return str(obj.organization_id) if self.get_subject_visible(obj) else None

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_organization_name(self, obj):
        return obj.organization.name if self.get_subject_visible(obj) else None

    @extend_schema_field(serializers.CharField(allow_null=True))
    def get_organization_slug(self, obj):
        return obj.organization.slug if self.get_subject_visible(obj) else None


class FollowWithdrawalSerializer(serializers.Serializer):
    followed = serializers.BooleanField(read_only=True)


class OrganizationFollowCreateSerializer(serializers.Serializer):
    organization_id = serializers.UUIDField()
    notify_new_events = serializers.BooleanField(required=False, default=True)
    notify_announcements = serializers.BooleanField(required=False, default=True)
    email_new_events = serializers.BooleanField(required=False, default=False)
    email_announcements = serializers.BooleanField(required=False, default=False)


class OrganizationFollowPreferenceSerializer(serializers.Serializer):
    notify_new_events = serializers.BooleanField(required=False)
    notify_announcements = serializers.BooleanField(required=False)
    email_new_events = serializers.BooleanField(required=False)
    email_announcements = serializers.BooleanField(required=False)
