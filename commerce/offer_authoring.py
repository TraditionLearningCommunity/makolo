"""Shared Commerce owner form and mutation adapter (Web/API)."""
from django import forms
from django.db import transaction

from commerce.models import OfferStatus, PaymentMode
from commerce.services import create_offer, update_offer


class OfferOwnerForm(forms.Form):
    name = forms.CharField(label="Nom de l'offre", max_length=180)
    description = forms.CharField(
        label="Description", required=False, widget=forms.Textarea(attrs={"rows": 3}),
    )
    unit_price = forms.DecimalField(
        label="Prix unitaire", min_value=0, max_digits=12, decimal_places=2,
    )
    currency = forms.CharField(label="Devise ISO", max_length=3, min_length=3)
    payment_mode = forms.ChoiceField(label="Mode de paiement", choices=PaymentMode.choices)
    min_quantity = forms.IntegerField(label="Quantité minimum", min_value=1)
    max_quantity = forms.IntegerField(
        label="Quantité maximum", min_value=1, required=False,
    )
    status = forms.ChoiceField(
        label="État de l'offre", choices=OfferStatus.choices, required=False,
    )

    def __init__(self, *args, draft_only=False, **kwargs):
        super().__init__(*args, **kwargs)
        if draft_only:
            self.fields["status"].choices = [(OfferStatus.DRAFT, OfferStatus.DRAFT.label)]

    def clean_currency(self):
        raw = self.cleaned_data["currency"].strip().upper()
        if len(raw) != 3 or not raw.isalpha():
            raise forms.ValidationError("La devise exige trois lettres.")
        return raw

    def clean(self):
        values = super().clean()
        price, mode = values.get("unit_price"), values.get("payment_mode")
        if price is not None and mode:
            if price == 0 and mode != PaymentMode.NONE:
                self.add_error("payment_mode", "Une offre gratuite utilise le mode sans paiement.")
            if price > 0 and mode == PaymentMode.NONE:
                self.add_error("payment_mode", "Une offre payante exige un mode de paiement.")
        if values.get("min_quantity") and values.get("max_quantity") and (
            values["max_quantity"] < values["min_quantity"]
        ):
            self.add_error("max_quantity", "Le maximum doit être >= au minimum.")
        return values


@transaction.atomic
def write_offer(*, activity, offer, cleaned):
    values = {
        "name": cleaned["name"],
        "description": cleaned["description"],
        "unit_price": cleaned["unit_price"],
        "currency": cleaned["currency"],
        "payment_mode": cleaned["payment_mode"],
        "min_quantity": cleaned["min_quantity"],
        "max_quantity": cleaned["max_quantity"],
    }
    if offer is None:
        return create_offer(
            activity=activity, status=OfferStatus.DRAFT,
            payment_modes=[cleaned["payment_mode"]], **values,
        )
    values["status"] = cleaned["status"] or offer.status
    # Editing the default mode must not silently erase other modes the
    # Commerce owner already configured. An actual change of default is
    # explicit and replaces the incompatible set through the canonical API.
    payment_modes = (
        None if cleaned["payment_mode"] == offer.payment_mode
        else [cleaned["payment_mode"]]
    )
    return update_offer(
        offer=offer, payment_modes=payment_modes, **values,
    )


def initial_offer(offer):
    if offer is None:
        return {
            "unit_price": "0.00", "currency": "USD",
            "payment_mode": PaymentMode.NONE,
            "min_quantity": 1, "status": OfferStatus.DRAFT,
        }
    return {
        "name": offer.name,
        "description": offer.description,
        "unit_price": offer.unit_price,
        "currency": offer.currency,
        "payment_mode": offer.payment_mode,
        "min_quantity": offer.min_quantity,
        "max_quantity": offer.max_quantity,
        "status": offer.status,
    }


def offer_payload(offer):
    if offer is None:
        return None
    return {
        "kind": "offer", "id": str(offer.pk), "name": offer.name,
        "status": offer.status, "unit_price": str(offer.unit_price),
        "currency": offer.currency, "payment_mode": offer.payment_mode,
        "min_quantity": offer.min_quantity, "max_quantity": offer.max_quantity,
        "description": offer.description,
    }


def offer_options(*, draft_only=False):
    form = OfferOwnerForm(draft_only=draft_only)
    return {
        "payment_modes": list(form.fields["payment_mode"].choices),
        "statuses": list(form.fields["status"].choices),
    }
