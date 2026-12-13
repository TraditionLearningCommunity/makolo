"""Read-only schema inventory for the account-merge owner audit.

Candidate classifications describe the kind of decision to review. They are
not transfer handlers, permissions, or evidence that a field can be changed.
Unknown references must remain visible and must not be implicitly ignored.
"""
from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import models


# Explicit, reviewed-in-source candidates only. No guessing from field names.
_CANDIDATES = {
    "technical_revoke": """
        accounts.userdevice.user accounts.usersession.user
        accounts.emailverificationrequest.user accounts.googlenativechallenge.user
        notifications.pushendpoint.user
    """,
    "merge_workflow_history": """
        accounts.accountmergerequest.target accounts.accountmergeparticipant.user
    """,
    "arbitrate": """
        accounts.userprofile.user accounts.notificationpreference.user
        accounts.profilevisibilitypolicy.owner
        conversations.profilecontactpolicy.profile
    """,
    "privacy_review": """
        accounts.profilevisibilityaudience.selected_profile
        social.actionnetworkblock.blocker_profile social.actionnetworkblock.blocked_profile
        conversations.conversationcontext.direct_profile_a
        conversations.conversationcontext.direct_profile_b
        conversations.conversationparticipation.profile
        conversations.conversationaudiencerule.profile
        conversations.contactrequest.sender conversations.contactrequest.recipient
    """,
    "reassign_review": """
        discovery.discoverywatch.owner goals.personalgoal.profile
        personal_assets.personalasset.controller personal_assets.personalasset.subject_profile
        activities.activity.owner_profile
        objectives.dossier.owner_profile objectives.project.owner_profile
        groups.group.owner_profile
        presentations.presentationtemplate.owner_profile
        presentations.presentationtheme.owner_profile
        presentations.presentationasset.owner_profile
        sharing.inboundcapture.created_by sharing.inboundcapturebundle.created_by
    """,
    "deduplicate_review": """
        discovery.activitybookmark.user opportunities.opportunitysave.profile
        topics.profileinterest.profile topics.profileopento.profile
        organizations.organizationmembership.user organizations.teammembership.user
        groups.groupmembership.profile
    """,
    "authority_review": """
        authorization.mandate.profile activities.activityinvolvement.profile
        journeys.journeyassignment.profile journeys.journeystepassignment.profile
        objectives.dossierassignment.assignee scanner.scannerassignment.agent
        operations.checkpointassignment.profile operations.placementassignment.profile
        operations.queueentry.profile
    """,
    "continuity_review": """
        access.access.beneficiary journeys.journey.beneficiary journeys.journey.initiated_by
        journeys.journeyrequest.requester
        trust.proof.subject_profile questionnaires.formrequest.target_profile
        commerce.commerceorderitem.beneficiary
        tickets.ticket.owner tickets.ticketwaitlistentry.user
    """,
    "financial_review": """
        commerce.commerceorder.buyer commerce.commerceorder.payee_profile
        payments.paymentobligation.payer_profile payments.paymentobligation.payee_profile
        payments.financialallocationline.beneficiary_profile
        payments.financialdestination.payee_profile payments.settlement.payee_profile
        funding.fundingcontribution.contributor_profile
        loyalty.loyaltyaccount.user loyalty.membershipsubscription.user
        recognition.recognitionaccount.profile recognition.recognitionredemption.beneficiary_profile
        subscriptions.subscription.profile subscriptions.entitlementgrant.profile
        subscriptions.subscriptioncoverage.payer_profile
        subscriptions.subscriptioncoverageallocation.profile partners.partner.user
    """,
    "historical": """
        accounts.privacyrequest.closed_by access.access.issued_by access.accessuse.actor
        activities.activity.created_by authorization.mandate.granted_by
        trust.proof.issued_by trust.proof.revoked_by trust.trustevidence.uploaded_by
        personal_assets.personalassetversion.created_by personal_assets.personalassetuse.used_by
        journeys.journeytransition.actor journeys.journeyartifact.uploaded_by
        journeys.journeynote.author payments.payment.initiated_by
        scanner.scanlog.scanner operations.operationsauditlog.actor
        organizations.organization.created_by space_assets.spacedocument.created_by
        space_assets.spacedocumentversion.created_by
        conversations.pointexchangeentry.author conversations.conversationentryrevision.editor
    """,
    "rebuild_review": """
        analytics_app.analyticsfact.profile
    """,
}
CANDIDATE_RULES = {
    key: rule for rule, keys in _CANDIDATES.items() for key in keys.split()
}


def _relation(model, field, user):
    remote_model = getattr(field, "related_model", None)
    if remote_model is None or not hasattr(remote_model, "_meta"):
        return None
    source_is_user = model._meta.concrete_model is user._meta.concrete_model
    target_is_user = remote_model._meta.concrete_model is user._meta.concrete_model
    if not (source_is_user or target_is_user):
        return None
    if not (getattr(field, "many_to_many", False) or isinstance(field, models.ForeignObject)):
        return None
    remote = getattr(field, "remote_field", None)
    through = getattr(remote, "through", None)
    on_delete = getattr(remote, "on_delete", None)
    key = f"{model._meta.label_lower}.{field.name}"
    return {
        "key": key,
        "model": model._meta.label_lower,
        "field": field.name,
        "target": remote_model._meta.label_lower,
        "direction": "self" if source_is_user and target_is_user else (
            "outgoing" if source_is_user else "incoming"
        ),
        "kind": field.__class__.__name__,
        "table": model._meta.db_table,
        "column": getattr(field, "column", None),
        "nullable": bool(getattr(field, "null", False)),
        "unique": bool(getattr(field, "unique", False)),
        "on_delete": getattr(on_delete, "__name__", None),
        "through": through._meta.label_lower if hasattr(through, "_meta") else None,
        "auto_created": bool(model._meta.auto_created),
        "managed": bool(model._meta.managed),
        "constraints": sorted(constraint.name for constraint in model._meta.constraints),
        "unique_together": [list(fields) for fields in model._meta.unique_together],
        "candidate": CANDIDATE_RULES.get(key, "unclassified"),
    }


def account_merge_inventory():
    """Inspect the installed model registry, including third-party/through models.

    No queryset over user data is executed. JSON and generic relations are
    listed separately because metadata alone cannot prove their semantics.
    """
    user = get_user_model()
    relations, indirect = [], []
    registered = apps.get_models(include_auto_created=True)
    for model in registered:
        for field in [*model._meta.local_fields, *model._meta.local_many_to_many]:
            relation = _relation(model, field, user)
            if relation is not None:
                relations.append(relation)
            if isinstance(field, models.JSONField):
                indirect.append({
                    "key": f"{model._meta.label_lower}.{field.name}",
                    "kind": "JSONField",
                })
        for field in model._meta.private_fields:
            if field.__class__.__name__ in {"GenericForeignKey", "GenericRelation"}:
                indirect.append({
                    "key": f"{model._meta.label_lower}.{field.name}",
                    "kind": field.__class__.__name__,
                })
    relations.sort(key=lambda entry: entry["key"])
    indirect.sort(key=lambda entry: (entry["key"], entry["kind"]))
    found = {entry["key"] for entry in relations}
    return {
        "user_model": user._meta.label_lower,
        "user_pk": user._meta.pk.name,
        "user_pk_kind": user._meta.pk.__class__.__name__,
        "registered_models": len(registered),
        "relations": relations,
        "unclassified": [entry["key"] for entry in relations if entry["candidate"] == "unclassified"],
        "stale_candidates": sorted(set(CANDIDATE_RULES) - found),
        "indirect_review": indirect,
    }
