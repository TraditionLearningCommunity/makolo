"""Minimal canonical Platform authority fixtures after TransactionTestCase flush.

Data migrations are not replayed by flush. Do not deserialize the full initial
database into content types recreated by post_migrate in a mixed test shard.
Only the explicit permissions needed by each fixture are recreated.
"""
from authorization.constants import SystemRoleCode
from authorization.models import AuthorityScope, Permission, Role, RolePermission
from authorization.platform_services import grant_platform_role


def grant_test_platform_permissions(profile, *permission_codes):
    role, _ = Role.objects.get_or_create(code=SystemRoleCode.PLATFORM_ADMIN, is_system=True,
        defaults={"name": "Plateforme", "scope_type": AuthorityScope.PLATFORM})
    for code in permission_codes:
        permission, _ = Permission.objects.get_or_create(code=code,
            defaults={"name": code, "domain": code.split(".")[1], "scope_type": AuthorityScope.PLATFORM})
        RolePermission.objects.get_or_create(role=role, permission=permission)
    return grant_platform_role(profile=profile, role=role)
