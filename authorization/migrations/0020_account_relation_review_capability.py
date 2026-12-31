"""Define one dedicated role; deliberately grant no mandate to any profile."""
from django.db import migrations


def define_relation_review(apps, schema_editor):
    Permission = apps.get_model("authorization", "Permission")
    Role = apps.get_model("authorization", "Role")
    RolePermission = apps.get_model("authorization", "RolePermission")
    Mandate = apps.get_model("authorization", "Mandate")
    permission, _ = Permission.objects.get_or_create(
        code="platform.trust.account_relation_review",
        defaults={"name": "Examiner une relation de comptes explicitement consentie",
                  "domain": "trust", "scope_type": "platform", "is_system": True},
    )
    role, _ = Role.objects.get_or_create(
        code="account-relation-reviewer", is_system=True,
        defaults={"name": "Validateur indépendant des relations de comptes", "scope_type": "platform"},
    )
    if (permission.scope_type != "platform" or role.scope_type != "platform"
            or Mandate.objects.filter(role=role).exists()
            or RolePermission.objects.filter(role=role).exclude(permission=permission).exists()
            or RolePermission.objects.filter(permission=permission).exclude(role=role).exists()):
        raise RuntimeError("Relation reviewer definitions conflict with existing authority; no automatic grant.")
    RolePermission.objects.get_or_create(role=role, permission=permission)


class Migration(migrations.Migration):
    dependencies = [("authorization", "0019_merge_project_scope_recognition")]
    operations = [migrations.RunPython(define_relation_review, migrations.RunPython.noop)]
