"""Shared Service Intake wire, using the existing Service owner commands."""
from collections.abc import Mapping

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework.exceptions import NotFound, ValidationError

from journeys.models import JourneyStatus
from .models import ServiceIntakeAnswer, ServiceJourneyContext
from .services import _questions_for_context, answer_intake_question, submit_service_journey


def intake_details(journey):
    context = journey.service_context
    questions = _questions_for_context(context)
    answers = {
        row.question_id: row.value
        for row in ServiceIntakeAnswer.objects.filter(journey=journey)
    }
    return {
        "journey_id": str(journey.pk),
        "state": journey.status,
        "questions": [
            {
                "id": str(question.pk), "label": question.prompt,
                "type": question.question_type, "required": question.is_required,
                "options": question.options, "value": answers.get(question.pk),
            }
            for question in questions
        ],
        "can_edit": journey.status == JourneyStatus.DRAFT,
    }


def apply_intake(journey, *, actor, data):
    """Caller must admit the exact personal or Space beneficiary first.

    Serialize native changes on the Service context. A repeated submission
    may acknowledge the original submission but never re-run it or replace
    frozen answers. The underlying services own validation and transitions.
    """
    if not isinstance(data, Mapping) or set(data) - {"answers", "submit"}:
        raise ValidationError({"body": "Champs non reconnus."})
    answers = data.get("answers", {})
    if not isinstance(answers, Mapping) or len(answers) > 100:
        raise ValidationError({"answers": "Réponses invalides."})
    submit = data.get("submit", False)
    if not isinstance(submit, bool):
        raise ValidationError({"submit": "Booléen requis."})
    try:
        with transaction.atomic():
            context = ServiceJourneyContext.objects.select_for_update(of=("self",)).get(journey_id=journey.pk)
            journey = context.journey
            questions = {str(question.pk): question for question in _questions_for_context(context)}
            if set(answers) - set(questions):
                raise ValidationError({"answers": "Question inconnue."})
            if journey.status != JourneyStatus.DRAFT:
                existing = {
                    str(row.question_id): row.value
                    for row in ServiceIntakeAnswer.objects.filter(journey=journey)
                }
                if submit and journey.transitions.filter(reason="service_intake_submitted").exists() and all(
                    key in existing and existing[key] == value for key, value in answers.items()
                ):
                    # Owner admission is enforced by the caller; no write.
                    return intake_details(journey)
                raise ValidationError({"submit": "La demande n’est plus modifiable."})
            for question_id, value in answers.items():
                answer_intake_question(journey=journey, question=questions[question_id], value=value, actor=actor)
            if submit:
                submit_service_journey(journey=journey, actor=actor)
            journey.refresh_from_db()
    except DjangoValidationError as exc:
        raise ValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages) from exc
    except DjangoPermissionDenied:
        raise NotFound() from None
    return intake_details(journey)
