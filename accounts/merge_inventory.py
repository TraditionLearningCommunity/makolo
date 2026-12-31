"""Read-only schema inventory for the account-merge owner audit.

Candidate classifications describe the kind of decision to review. They are
not transfer handlers, permissions, or evidence that a field can be changed.
Unknown references must remain visible and must not be implicitly ignored.
"""
from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import models

from .merge_indirect_inventory import classify_indirect


# Explicit, reviewed-in-source candidates only. No guessing from field names.
_CANDIDATES = {
    "technical_revoke": """
        accounts.userdevice.user accounts.usersession.user
        accounts.emailverificationrequest.user accounts.googlenativechallenge.user
        notifications.pushendpoint.user
    """,
    "merge_workflow_history": """
        accounts.accountmergerequest.target accounts.accountmergeparticipant.user accounts.accountmergerelationreview.reviewer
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
        personal_assets.personalasset.controller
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
        trust.proof.subject_profile personal_assets.personalasset.subject_profile questionnaires.formrequest.target_profile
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
# Explicit candidates for the December 2026 owner review. These are
# non-executable dispositions: classification never authorizes a field move.
_REVIEW_ADDITIONS = {
    "technical_review": """
        account.emailaddress.user accounts.accountmergesecurityepoch.user
        accounts.user.groups accounts.user.user_permissions accounts.user_groups.user
        accounts.user_user_permissions.user socialaccount.socialaccount.user token_blacklist.outstandingtoken.user
    """,
    "identity_review": """
        sharing.publicidentifier.profile
    """,
    "privacy_review": """
        accounts.privacyrequest.requester conversations.additionalcommunicationendpoint.profile
        conversations.conversationentrymention.profile conversations.conversationentryreceipt.profile
        conversations.conversationinvitation.invitee conversations.conversationjoinrequest.requester
        conversations.conversationpointformrequest.target_profile conversations.conversationpointuserstate.profile
        conversations.conversationuserstate.profile crm.audiencemember.profile crm.campaignrecipient.user
        crm.crmcontact.user notifications.notification.recipient organizations.profilefollow.organizer_profile
        organizations.profilefollow.user social.actionneed.owner_profile social.actionproposal.candidate_profile
        trust.report.reporter
    """,
    "authority_review": """
        groups.group.members groups.groupinvitation.profile groups.groupjoinrequest.profile
        journeys.journeyartifactreview.reviewer journeys.journeyblocker.responsible_profile
        objectives.projectinvitation.invitee operations.moderationcase.assigned_to
        operations.operationsincident.assigned_to
    """,
    "continuity_review": """
        trust.credential.issuer_profile trust.credential.subject_profile trust.dispute.claimant
        trust.dispute.respondent_profile trust.verificationclaim.subject_profile
    """,
    "financial_review": """
        loyalty.loyaltyrewardredemption.user promotions.commercepromotionredemption.buyer
        promotions.promotionredemption.buyer tickets.ticketorder.buyer tickets.tickettransfer.recipient
        tickets.tickettransfer.sender
    """,
    "deduplicate_review": """
        organizations.organizationfollow.user
    """,
    "rebuild_review": """
        automation.proactivepreparationcursor.recipient
    """,
    "historical": """
        activities.activityinvolvement.confirmed_by activities.activityinvolvement.recorded_by
        activities.activityinvolvement.removed_by activities.occurrenceschedule.created_by admin.logentry.user
        analytics_app.growthspend.created_by automation.automationrule.created_by automation.crmworkflow.created_by
        conversations.additionalcommunicationendpoint.created_by conversations.communicationroute.created_by
        conversations.conversation.created_by conversations.conversationaudienceset.created_by
        conversations.conversationcollectiveaccess.created_by
        conversations.conversationcollectiveaccess.responded_by conversations.conversationentryreaction.actor
        conversations.conversationentryreference.created_by conversations.conversationinvitation.created_by
        conversations.conversationjoinrequest.created_by conversations.conversationparticipation.created_by
        conversations.conversationpoint.published_by conversations.conversationpoint.shared_pinned_by
        conversations.conversationpointattachment.uploaded_by conversations.conversationpointresolution.resolved_by
        conversations.conversationpointresponse.actor conversations.pointexchangeentry.removed_by
        crm.audience.created_by crm.audiencesegment.created_by crm.campaigntemplate.created_by
        crm.communicationcampaign.created_by crm.crmcontactfieldvalue.updated_by crm.crmcontactnote.author
        crm.crmcontacttag.assigned_by crm.crmcustomfield.created_by crm.crmtag.created_by
        geography.place.created_by geography.zone.created_by groups.activitygroupeligibility.decided_by
        groups.activitygroupeligibility.requested_by groups.group.created_by groups.groupinvitation.invited_by
        groups.groupjoinrequest.decided_by groups.groupsnapshot.created_by groups.groupsnapshotmember.profile
        growth.eventfeedback.user growth.marketinglink.created_by growth.marketinglinkvisit.user
        journeys.externalbeneficiary.created_by journeys.journeyartifactreview.requested_by
        journeys.journeyassignment.assigned_by journeys.journeyblocker.detected_by
        journeys.journeyblocker.resolved_by journeys.journeyplantemplate.created_by
        journeys.journeyrequest.decided_by journeys.journeystep.created_by journeys.journeystep.status_changed_by
        journeys.journeystepassignment.assigned_by loyalty.loyaltyledgerentry.created_by
        loyalty.loyaltyprogram.created_by loyalty.loyaltyreward.created_by loyalty.membershipplan.created_by
        loyalty.membershipsubscription.activated_by objectives.dossier.created_by
        objectives.dossierassignment.assigned_by objectives.dossierassignment.removed_by
        objectives.dossierjourneydependency.closed_by objectives.dossierjourneydependency.created_by
        objectives.dossierjourneylink.linked_by objectives.dossierjourneylink.unlinked_by
        objectives.project.created_by objectives.projectdossierlink.linked_by
        objectives.projectdossierlink.removed_by objectives.projectinvitation.invited_by
        obtention.obtentionconfiguration.created_by obtention.obtentiontargetreceipt.operator_confirmed_by
        obtention.obtentiontargetreceipt.updated_by operations.checkpointassignment.assigned_by
        operations.checkpointobservation.observed_by operations.checkpointobservation.profile
        operations.moderationcase.opened_by operations.operationalcontrol.changed_by
        operations.operationsincident.opened_by operations.placementassignment.assigned_by
        operations.queueentry.called_by operations.queueentry.ended_by operations.queueentry.entered_by
        operations.queueentry.served_by opportunities.opportunity.created_by
        opportunities.opportunityrevision.created_by opportunities.opportunitysource.verified_by
        opportunities.opportunitysourcecheck.checked_by opportunities.opportunitysubmission.reviewed_by
        opportunities.opportunitysubmission.submitted_by organizations.organizationmembership.invited_by
        organizations.teammembership.invited_by partners.affiliatecampaign.created_by partners.partner.created_by
        partners.partnerpayout.created_by partners.partnerpayout.paid_by payments.financialdestination.created_by
        payments.financialdestination.disabled_by payments.fundflowconfiguration.configured_by
        payments.paymentevidence.submitted_by payments.paymentevidence.verified_by
        payments.paymentobligation.created_by payments.payout.created_by payments.refund.requested_by
        payments.settlement.created_by preparation.activityresource.created_by
        presentations.activitypresentation.created_by presentations.presentationasset.uploaded_by
        presentations.presentationmediause.created_by presentations.presentationtemplate.created_by
        presentations.presentationtemplatemoderation.reviewed_by
        presentations.presentationtemplatemoderation.submitted_by
        presentations.presentationtemplateversion.created_by presentations.presentationtheme.created_by
        presentations.presentationthemeversion.created_by presentations.spacepresentationdefault.updated_by
        promotions.promotion.created_by promotions.promotioncode.created_by questionnaires.form.created_by
        questionnaires.formrequest.created_by questionnaires.formresponse.reopened_by
        questionnaires.formresponse.respondent questionnaires.formversion.created_by
        questionnaires.questionnairemedia.uploaded_by recognition.recognitionledgerentry.actor_profile
        requirements.journeyrequirementassessment.assessed_by requirements.requirementdefinition.created_by
        requirements.requirementreuseapplication.applied_by scanner.eventaccessgate.created_by
        scanner.scannerassignment.assigned_by services.serviceintakeanswer.answered_by
        services.serviceopportunityrevisionadoption.adopted_by services.serviceoutcomeevent.recorded_by
        services.serviceplantemplate.created_by services.servicerequirementassessment.assessed_by
        services.servicerequirementevidence.reviewed_by services.servicerequirementevidence.submitted_by
        services.servicerequirementpaymentobligation.created_by services.servicerequirementsteplink.created_by
        services.servicesubmission.submitted_by sharing.passportsnapshot.profile sharing.shareenvelope.created_by
        social.actionneed.created_by social.actionnetworkblock.created_by social.actionproposal.cancelled_by
        social.actionproposal.initiated_by social.actionproposal.responded_by social.contribution.author_profile
        social.contribution.moderated_by space_assets.spacedocument.archived_by
        space_assets.spacedocumentuse.used_by subscriptions.entitlementgrant.granted_by
        subscriptions.entitlementgrant.revoked_by subscriptions.planversion.created_by
        subscriptions.subscriptioncoverage.created_by subscriptions.subscriptioncoverageallocation.created_by
        subscriptions.subscriptionplan.created_by subscriptions.subscriptionrequirementassessment.assessed_by
        subscriptions.subscriptionrequirementassessmentevent.assessed_by
        subscriptions.subscriptiontransition.requested_by
        subscriptions.subscriptiontransitionpaymentobligation.created_by trust.credential.issued_by
        trust.credential.revoked_by trust.dispute.decided_by trust.feedback.author trust.feedback.moderated_by
        trust.report.resolved_by trust.report.triaged_by trust.verificationclaim.requested_by
        trust.verificationclaim.reviewed_by
    """,
}
CANDIDATE_RULES = {
    key: rule
    for registry in (_CANDIDATES, _REVIEW_ADDITIONS)
    for rule, keys in registry.items()
    for key in keys.split()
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
        **classify_indirect(indirect),
    }
