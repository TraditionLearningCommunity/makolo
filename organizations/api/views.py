from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from core.api.privacy import PrivateNoStoreMixin
from organizations.models import Organization, OrganizationFollow, ProfileFollow, SpaceLifecycle
from organizations.profile_follow_services import follow_profile, unfollow_profile
from organizations.services import follow_organization, unfollow_organization, update_follow_preferences

from .serializers import (
    FollowWithdrawalSerializer,
    OrganizationFollowCreateSerializer,
    OrganizationFollowPreferenceSerializer,
    OrganizationFollowSerializer,
)


def _raise_service_error(exc):
    if isinstance(exc, DjangoPermissionDenied):
        raise PermissionDenied(str(exc)) from exc
    if isinstance(exc, DjangoValidationError):
        if hasattr(exc, "message_dict"):
            raise ValidationError(exc.message_dict) from exc
        raise ValidationError(exc.messages) from exc
    raise exc


def _withdraw_owned_relation(follows, *, remove, user):
    follow = follows.first()
    if follow is not None:
        try:
            remove(follow=follow, user=user)
        except follows.model.DoesNotExist:
            # Another removal has already completed.
            pass
        except (DjangoPermissionDenied, DjangoValidationError) as exc:
            _raise_service_error(exc)
    return Response({"followed": False})


class FollowListCreateAPIView(PrivateNoStoreMixin, APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        follows = OrganizationFollow.objects.filter(user=request.user).select_related("organization")
        return Response(OrganizationFollowSerializer(follows, many=True).data)

    def post(self, request):
        serializer = OrganizationFollowCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        organization = get_object_or_404(
            Organization.objects.filter(
                public_profile=True,
                searchable=True,
                lifecycle=SpaceLifecycle.ACTIVE,
            ),
            pk=data.pop("organization_id"),
        )
        try:
            follow = follow_organization(user=request.user, organization=organization, **data)
        except (DjangoPermissionDenied, DjangoValidationError) as exc:
            _raise_service_error(exc)
        follow.refresh_from_db()
        return Response(OrganizationFollowSerializer(follow).data, status=status.HTTP_201_CREATED)


class FollowDetailAPIView(PrivateNoStoreMixin, APIView):
    permission_classes = [permissions.IsAuthenticated]

    def _follow(self, request, pk):
        return get_object_or_404(
            OrganizationFollow.objects.select_related("organization"),
            pk=pk,
            user=request.user,
        )

    def patch(self, request, pk):
        follow = self._follow(request, pk)
        serializer = OrganizationFollowPreferenceSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            follow = update_follow_preferences(
                follow=follow,
                user=request.user,
                **serializer.validated_data,
            )
        except (DjangoPermissionDenied, DjangoValidationError) as exc:
            _raise_service_error(exc)
        follow.refresh_from_db()
        return Response(OrganizationFollowSerializer(follow).data)

    def delete(self, request, pk):
        follow = self._follow(request, pk)
        try:
            unfollow_organization(follow=follow, user=request.user)
        except (DjangoPermissionDenied, DjangoValidationError) as exc:
            _raise_service_error(exc)
        return Response(status=status.HTTP_204_NO_CONTENT)


class FollowTargetAPIView(PrivateNoStoreMixin, APIView):
    """Viewer-scoped follow of a public Profile or Space; never a public count."""

    permission_classes = [permissions.IsAuthenticated]

    def _target(self, request, kind, target_id):
        if kind == "space":
            return get_object_or_404(
                Organization.objects.filter(
                    public_profile=True,
                    searchable=True,
                    lifecycle=SpaceLifecycle.ACTIVE,
                ).exclude(verification_status="suspended"),
                pk=target_id,
            )
        if kind == "profile":
            return get_object_or_404(
                get_user_model().objects.filter(
                    is_active=True,
                    profile__public_profile=True,
                    profile__searchable=True,
                ).exclude(pk=request.user.pk),
                pk=target_id,
            )
        from rest_framework.exceptions import NotFound
        raise NotFound()

    def _follow(self, request, kind, target):
        if kind == "space":
            return OrganizationFollow.objects.filter(
                user=request.user, organization=target
            ).first()
        return ProfileFollow.objects.filter(
            user=request.user, organizer_profile=target
        ).first()

    def get(self, request, kind, target_id):
        target = self._target(request, kind, target_id)
        return Response({"followed": self._follow(request, kind, target) is not None})

    def post(self, request, kind, target_id):
        target = self._target(request, kind, target_id)
        if self._follow(request, kind, target) is None:
            try:
                if kind == "space":
                    follow_organization(user=request.user, organization=target)
                else:
                    follow_profile(user=request.user, organizer_profile=target)
            except (DjangoPermissionDenied, DjangoValidationError) as exc:
                _raise_service_error(exc)
        return Response({"followed": True})

    def delete(self, request, kind, target_id):
        # Removing one's existing private relation is not a new consultation of
        # the target. Do not resolve the public subject or disclose its state.
        if kind == "space":
            follows = OrganizationFollow.objects.filter(
                user=request.user, organization_id=target_id,
            )
            remove = unfollow_organization
        elif kind == "profile":
            follows = ProfileFollow.objects.filter(
                user=request.user, organizer_profile_id=target_id,
            )
            remove = unfollow_profile
        else:
            from rest_framework.exceptions import NotFound
            raise NotFound()
        return _withdraw_owned_relation(follows, remove=remove, user=request.user)


class OwnedFollowRemoveAPIView(PrivateNoStoreMixin, APIView):
    """Withdraw one's relation without needing to resolve its subject."""

    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(responses={200: FollowWithdrawalSerializer})
    def delete(self, request, kind, follow_id):
        if kind == "space":
            follows = OrganizationFollow.objects.filter(user=request.user, pk=follow_id)
            remove = unfollow_organization
        elif kind == "profile":
            follows = ProfileFollow.objects.filter(user=request.user, pk=follow_id)
            remove = unfollow_profile
        else:
            from rest_framework.exceptions import NotFound
            raise NotFound()
        return _withdraw_owned_relation(follows, remove=remove, user=request.user)
