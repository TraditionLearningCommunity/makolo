import csv
import inspect
from pathlib import Path
import django
import os
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()
from django.apps import apps
from accounts.merge_inventory import account_merge_inventory

ROOT=Path.cwd()
DOC=ROOT/'docs/implementation/functional-completion-2026-12-28/Q07'
instructions={
    "sealed_snapshot_preserve":"Interdire la réécriture lors d’une fusion ; conserver le fait émis et sa provenance. Qualifier séparément la divulgation et la continuité.",
    "history_preserve":"Conserver l’état/fait et son auteur d’origine ; examiner liens, rétention et rendu actuel avec le propriétaire, ne pas réattribuer ni rejouer le fait.",
    "identity_choice_review":"Distinguer paramètres personnels compatibles, identifiants, valeurs sensibles et choix contradictoires ; aucun union/écrasement automatique.",
    "security_no_copy":"Ne jamais copier les sessions, secrets, connexions fournisseur ou métadonnées techniques ; faire décider révocation et reprise au propriétaire sécurité.",
    "authorization_config_review":"Ne pas réécrire la configuration active, son filtre, son attribution ou sa portée ; identifier les références typées et réévaluer seulement avec le propriétaire autorisé.",
    "private_content_review":"Ne pas recopier, rechercher ou divulguer le contenu ; inventorier les contraintes de confidentialité, de provenance, les références typées et l’exposition au destinataire.",
    "owner_object_review":"Maintenir l’objet chez son propriétaire ; identifier les références typées et décider du périmètre de continuité sans transfert implicite.",
    "economic_owner_review":"Préserver l’obligation, le bénéficiaire et le droit existants ; ni regroupement des soldes ni réattribution, exiger une décision indépendante.",
    "event_queue_review":"Préserver identité causale et idempotence ; distinguer futur événement en attente et fait déjà distribué, pas de replay ni de notification à un autre acteur.",
    "intelligence_preserved_out_of_scope":"Stockage historique conservé tel quel ; aucun traitement, intégration ou transfert dans cette phase. Revue de sécurité du propriétaire requise avant une éventuelle fusion réelle.",
}
specific={
    "commerce.commerceorder.financial_snapshot":"CommerceOrder.save contrôle les changements historiques (commerce/models.py:321-341) ; les allocations dérivent du snapshot (payments/financial_services.py:_commerce_specs).",
    "sharing.passportsnapshot.payload":"PassportSnapshot.save interdit une modification de payload/hash/identité émise ; snapshot_payload_is_intact dans sharing/passport_documents.py vérifie le hash. Ne pas modifier la pièce pour afficher l’identité courante.",
    "core.domaineventoutbox.payload":"recognition/domain_event_consumer.py:_causal_contributors exploite beneficiary_id, initiated_by_id, recognition_contributors[].subject_id. La réécriture changerait la provenance et l’attribution causale.",
    "recognition.recognitionsignal.contributors":"recognition/domain_event_consumer.py:_causal_contributors crée les sujets profile/space et causal_mode ; une fusion ne doit pas amalgamer ces contributions historiques.",
    "crm.audiencesegment.custom_filters":"crm/selectors.py applique les clés de champs personnalisés ; customer360.py ajoute $behavior. Contrôler contexte Space et réévaluer seulement sous les droits propriétaire.",
    "sharing.inboundcapturebundle.context":"sharing/inbound_bundle_services.py:_normalize_context accepte selected.kind/id/family et responsibility ; l’interprétation de selected.id dépend du type.",
    "sharing.inboundcapturebundle.links":"sharing/inbound_bundle_services.py:receive_inbound_bundle ; URL et contenu confiés, provenance conservée ; un lien n’est pas une autorisation.",
    "accounts.user.metadata":"accounts/profile_visibility_projection.py utilise avatar_url ; aucune couverture complète des autres clés libres établie.",
    "payments.financialdestination.metadata":"payments/f4_models.py:FinancialDestination.clean interdit certaines clés de secrets et exige exactement un propriétaire ; aucune copie vers le destinataire.",
    "payments.refund.financial_breakdown":"payments/financial_services.py:_refund_breakdown utilise allocation_line_id et amount ; ne pas reclasser le remboursement.",
    "payments.financialallocation.source_snapshot":"payments/financial_services.py:build_financial_allocation fige la source financière ; ne pas remplacer la référence dans l’allocation.",
    "conversations.conversationpointresponse.value":"conversations/point_models.py : l’unicité de la réponse active dépend de l’acteur ou Space ; ne pas fusionner les votes/réponses.",
    "conversations.conversationpointresolution.result_payload":"conversations/point_services.py:_create_resolution et resolve_point ; ne pas recalculer un résultat passé après fusion.",
    "requirements.requirementdefinition.evaluator_config":"requirements/models.py clean valide la configuration avec registry.validate_config ; requirements/domain_services.py la transmet à l’évaluateur.",
    "subscriptions.entitlementgrant.value":"subscriptions/runtime_models.py:EntitlementGrant possède titulaire profile/space, feature et dates ; la valeur ne vaut pas droit transférable.",
    "subscriptions.subscriptionrequirementassessment.actual_value":"subscriptions/transition_services.py:_record_assessment_state et _evaluate_automatic_assessment ; maintenir la distinction entre état courant et événement historique.",
    "subscriptions.subscriptionrequirementassessment.expected_value":"subscriptions/transition_services.py:_evaluate_automatic_assessment ; l’attente est liée à une exigence de transition, pas à un droit du compte cible.",
}
def declaration(model, field):
    path=Path(inspect.getsourcefile(model))
    lines,start=inspect.getsourcelines(model)
    lineno=next((start+i for i,l in enumerate(lines) if l.lstrip().startswith(field+" =")),start)
    try:return f'{path.relative_to(ROOT)}:{lineno}'
    except ValueError:return f'django-allauth 65.19.4 / allauth/socialaccount/{path.name}:{lineno}'
inv=account_merge_inventory()
with open(DOC/'INDIRECT-REFERENCES.csv','w',newline='',encoding='utf-8') as f:
    writer=csv.writer(f,lineterminator="\n")
    writer.writerow(['reference','kind','status','owner','candidate','declaration','owner_review_required','verified_specificity'])
    for row in inv['indirect_review']:
        owner,model,field=row['key'].split('.')
        writer.writerow([row['key'],row['kind'],row['closure'],owner,row['candidate'],
            declaration(apps.get_model(owner,model),field),instructions[row['candidate']],specific.get(row['key'],'Déclaration examinée ; structure des valeurs et chemins de lecture/écriture à qualifier côté propriétaire.')])
print(inv['indirect_candidates_by_category'])
