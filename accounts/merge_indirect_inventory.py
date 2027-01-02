"""Conservative review dispositions for indirect account references.

This registry covers fields, not their possible runtime values. It never reads
payloads, identifies matching UUID strings, rewrites references, or approves
a transfer. Policies of the respective business owners remain authoritative.
"""
from collections import Counter


# Explicit field-by-field routing. Categories tell an owner what must be
# protected/reviewed; they are not executable transformations.
_GROUPS = {
    "sealed_snapshot_preserve": """
        commerce.commerceorder.financial_snapshot
        sharing.passportsnapshot.payload
    """,
    "history_preserve": """
        automation.automationrun.payload
        automation.crmworkflowactionrun.output automation.crmworkflowrun.context
        conversations.conversationpointresolution.result_payload
        loyalty.loyaltyledgerentry.metadata
        operations.operationsauditlog.after operations.operationsauditlog.before
        operations.operationsauditlog.metadata
        payments.financialallocation.source_snapshot payments.financialallocationline.source_metadata
        payments.fundflowrecord.metadata payments.fundmovement.metadata
        payments.ledgerentry.metadata payments.paymentevent.payload payments.refund.financial_breakdown
        recognition.achievementgrant.evidence recognition.recognitionallocation.evidence
        recognition.recognitionledgerentry.metadata recognition.recognitionobjectevaluation.explanation
        recognition.recognitionredemption.fulfillment_snapshot recognition.recognitionsignal.contributors
        recognition.recognitionsignal.values recognition.recognitionslicereceipt.metadata
        requirements.requirementreuseapplication.reason_codes scanner.scanlog.metadata
        sharing.journeysharesubject.snapshot
        subscriptions.subscriptionrequirementassessment.actual_value
        subscriptions.subscriptionrequirementassessment.expected_value
    """,
    "identity_choice_review": """
        accounts.user.metadata accounts.user.preferences
    """,
    "security_no_copy": """
        accounts.userdevice.metadata accounts.usersession.metadata
        socialaccount.socialaccount.extra_data socialaccount.socialapp.settings
        operations.workerheartbeat.metadata
    """,
    "authorization_config_review": """
        automation.automationrule.action_config automation.automationrule.conditions
        crm.audiencesegment.custom_filters discovery.discoverywatch.criteria
        recognition.achievementdefinition.criteria recognition.recognitionpolicy.parameters
        recognition.recognitionrule.attribution recognition.recognitionrule.conditions
        recognition.recognitionrule.curve recognition.recognitionrule.measure
        recognition.recognitionrule.modulators recognition.recognitionrule.normalization
        recognition.recognitionrule.outcome_identity recognition.recognitionrule.scope
        recognition.rewarddefinition.eligibility recognition.rewarddefinition.fulfillment
        requirements.requirementdefinition.evaluator_config
        subscriptions.entitlementrequirement.config subscriptions.featuredefinition.enum_values
        subscriptions.planentitlement.value subscriptions.planrequirement.config
    """,
    "private_content_review": """
        conversations.conversationpointresponse.value
        crm.crmcontact.metadata crm.crmcontactfieldvalue.value crm.crmcustomfield.options
        questionnaires.formanswer.value questionnaires.formquestion.choices
        services.serviceintakeanswer.value services.serviceintakequestion.options
        sharing.inboundcapturebundle.context sharing.inboundcapturebundle.links
    """,
    "owner_object_review": """
        events.event.metadata obtention.obtentiontarget.characteristics
        operations.operationsincident.metadata
        presentations.activitypresentation.editorial_data presentations.activitypresentation.visual_overrides
        presentations.presentationtemplateversion.manifest presentations.presentationthemeversion.tokens
    """,
    "economic_owner_review": """
        payments.financialdestination.metadata payments.payment.metadata
        subscriptions.entitlementgrant.value
    """,
    "event_queue_review": """
        core.domaineventoutbox.payload notifications.notification.metadata
    """,
    "intelligence_preserved_out_of_scope": """
        interpreter_storage.interpretationcandidate.payload interpreter_storage.interpretationrun.stats
        interpreter_storage.interpretationrun.warning_codes
        observer_storage.observedreference.attributes observer_storage.observerhandoff.observation_hints
        prospector_storage.prospectorbudgetreservation.limits prospector_storage.prospectorbudgetreservation.scopes
        prospector_storage.prospectorfeedbackevent.scopes prospector_storage.prospectorfrontierentry.observation_hints
        prospector_storage.prospectorfrontierentry.policy_context prospector_storage.prospectorfrontierevidence.attributes
        prospector_storage.prospectorfrontierevidence.observation_hints prospector_storage.prospectorfrontierevidence.policy_context
        prospector_storage.prospectorsourcecheckpoint.cursor
        resolver_storage.resolutionassertionrow.payload resolver_storage.resolutionrun.stats
        resolver_storage.resolutionrun.warning_codes
    """,
}
INDIRECT_RULES = {
    (key, "JSONField"): candidate
    for candidate, keys in _GROUPS.items()
    for key in keys.split()
}
# Duplicate dispositions would silently overwrite in a dict; make that a
# programmer error rather than an apparently complete classification.
assert len(INDIRECT_RULES) == sum(len(keys.split()) for keys in _GROUPS.values())


def classify_indirect(rows):
    """Report registry coverage without asserting closure or reading records."""
    entries = [
        {
            **row,
            "owner": row["key"].split(".", 1)[0],
            "candidate": INDIRECT_RULES.get((row["key"], row["kind"]), "unclassified"),
            "closure": "OWNER_REVIEW_REQUIRED",
        }
        for row in rows
    ]
    found = {(row["key"], row["kind"]) for row in rows}
    return {
        "indirect_review": entries,
        "unclassified_indirect": [
            {"key": row["key"], "kind": row["kind"]}
            for row in entries if row["candidate"] == "unclassified"
        ],
        "stale_indirect_candidates": [
            {"key": key, "kind": kind}
            for key, kind in sorted(set(INDIRECT_RULES) - found)
        ],
        "indirect_candidates_by_category": dict(sorted(Counter(
            row["candidate"] for row in entries
        ).items())),
    }
