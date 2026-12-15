"""Quote service: the stateless orchestrator (NFR-09).

Layer 3 (the engine) in the technical architecture: the quote service.
It calls the rules engine and the costing engine in turn.

It takes a raw order, runs the rules engine, then the costing engine, and
builds the quote. It keeps nothing between calls, so many copies could run
side by side (NFR-09). The web layer only calls the functions in this file.
"""

import hashlib
import json
import random
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from engine import costing_engine, rules_engine
from engine.data_loader import data_versions


# ---------------------------------------------------------------------------
# Options for the form (FR-15): everything comes from the data stores.
# ---------------------------------------------------------------------------

def get_options(data):
    """Return every list the form needs, taken from the three data stores (FR-15)."""
    rules, costing = data["rules"], data["costing"]
    materials = []
    for m in data["catalogue"]["materials"]:
        if not m["active"]:
            continue
        materials.append({
            "id": m["id"], "name": m["name"],
            "handling_class": m["handling_class"],
            "handling_label": rules["handling_classes"][m["handling_class"]],
            "slot_weight": rules["slot_weights"][m["handling_class"]],
            "allowed_edges": rules_engine.allowed_edges(m, rules),  # FR-06
            "colours": m["colours"],
        })
    return serialise({
        "versions": data_versions(data),
        "materials": materials,
        "edge_treatments": rules["edge_treatments"],
        "swatch_sizes": rules["swatch_sizes"],
        "covers": {cid: {"label": c["label"], "tooling_cost": c["tooling_cost"],
                         "preparation_days": rules["lead_time"]["cover_preparation_days"][cid]}
                   for cid, c in costing["covers"].items()},
        "destinations": costing["destinations"],
        "services": {sid: {"label": s["label"], "transit_working_days": s["transit_working_days"]}
                     for sid, s in costing["shipping_services"].items()},
        "max_materials_per_book": rules["max_materials_per_book"],
        "notes_max_characters": rules["notes_max_characters"],
    })


# ---------------------------------------------------------------------------
# Validation (FR-16 to FR-27, plus the FR-38 shipping check)
# ---------------------------------------------------------------------------

def _orderable(order):
    """True when the order has enough parts to plan parcels or cost it."""
    return bool(order["lines"] and order["swatch_size"] and order["cover"]
                and order["books"] and order["service"])


def validate(raw, data, today):
    """Check an order and return results the screen can show (FR-13, FR-27).

    Adds the FR-38 check: if one book is heavier than the parcel limit,
    the quote needs a manual shipping review and is blocked.
    """
    checked = rules_engine.check_order(raw, data, today)
    order = checked["order"]
    if _orderable(order) and not checked["blocked"]:
        plan = costing_engine.shipping_plan(order, data)
        if plan["manual_review"]:
            checked["results"].append(rules_engine.result(
                "FR-38", "block",
                f"One book weighs {plan['book_weight_g']} g, more than the {plan['service_label']} parcel limit.",
                "Flag for a manual shipping quote, or choose a service with a higher parcel limit.", "service"))
            checked["blocked"] = True
        checked["shipping"] = plan
    return checked


# ---------------------------------------------------------------------------
# Quotes (FR-44 to FR-49, FR-64, FR-66)
# ---------------------------------------------------------------------------

def order_fingerprint(order):
    """A short code that changes whenever any order detail changes (FR-64)."""
    text = json.dumps(serialise(order), sort_keys=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def new_quote_id(when, rng=None):
    """FR-47: non-sequential id from the UTC date plus a random 4-digit suffix."""
    rng = rng or random.SystemRandom()
    return f"QT-{when:%Y%m%d}-{rng.randint(1000, 9999)}"


def _assumptions(order, today, costs):
    """FR-66: assumptions, exclusions and anything awaiting confirmation."""
    items = [
        "Price is based on the specification above. Changes to materials, colours, quantity or cover need a new quotation.",
        f"Delivery date assumes the order is confirmed by {today:%d %B %Y} and stock is available.",
        "Excludes VAT, customer artwork preparation and any special requirements not listed above.",
    ]
    if costs["shipping"]["customs_fee"] > 0:
        items.append("Includes a customs and export documentation fee. Import duties at the destination are not included.")
    if order["notes"]:
        items.append("Special requirements: " + order["notes"]
                     + (" (awaiting manual review)" if order["manual_review"] else ""))
    else:
        items.append("Special requirements: none.")
    return items


def create_quote(raw, data, today=None, now=None, rng=None):
    """Validate, cost and build a quote. Returns ok=False with the reasons if blocked.

    today/now/rng can be fixed in tests so results are repeatable (NFR-04).
    """
    today = today or date.today()
    now = now or datetime.now(timezone.utc)
    checked = validate(raw, data, today)
    response = {"ok": False, "results": checked["results"], "slots": checked["slots"],
                "lead_time": checked["lead_time"], "rush": checked["rush"]}
    if checked["blocked"]:
        return serialise(response)

    order = checked["order"]
    try:
        costs = costing_engine.calculate(order, data, rush=checked["rush"])
    except costing_engine.MissingRateError as error:
        # FR-65: a missing rate blocks the quote; it is never treated as zero.
        response["results"].append(rules_engine.result("FR-65", "block", str(error),
                                                       "Ask the pricing team to add the missing value."))
        return serialise(response)

    lead = checked["lead_time"]
    rules = data["rules"]
    if checked["rush"]:
        completion = lead["rush_completion"]
        delivery = rules_engine.add_working_days(completion, lead["transit_working_days"], rules)
    else:
        completion = lead["standard_completion"]
        delivery = lead["earliest_standard_delivery"]
    materials = {m["id"]: m for m in data["catalogue"]["materials"]}
    size = rules["swatch_sizes"][order["swatch_size"]]
    valid_days = data["costing"].get("quote", {}).get("valid_days", 30)

    # FR-46: dates the designer and customer need.
    delivery_info = {
        "completion": completion,
        "dispatch": completion,
        "estimated_delivery": delivery,
        "required": order["required_date"],
        "working_days_spare": rules_engine.working_days_between(delivery, order["required_date"], rules),
        "achievable": delivery <= order["required_date"],
        "service": costs["shipping"]["service_label"],
        "parcels": costs["shipping"]["parcels"],
    }

    swatches = []
    for line in order["lines"]:
        material = materials[line["material_id"]]
        by_code = {c["code"]: c for c in material["colours"]}
        for code in line["colours"]:
            swatches.append({"material": material["name"], "colour": by_code[code]["name"], "code": code,
                             "hex": by_code[code]["hex"],
                             "size": f"{size['width_cm']} × {size['height_cm']} cm",
                             "edge": rules["edge_treatments"][line["edge"]],
                             "edge_id": line["edge"]})  # lets the quote show the edge icon (FR-06)

    quote_id = new_quote_id(now, rng)
    customer_quote = {
        # FR-49: customer-facing view. No internal costs, rates or margin.
        "quote_id": quote_id,
        "issued": today,
        "valid_until": today + timedelta(days=valid_days),
        "customer": order["customer"],
        "specification": {
            "books": order["books"],
            "swatch_size": f"{size['label']} {size['width_cm']} × {size['height_cm']} cm",
            "cover": data["costing"]["covers"][order["cover"]]["label"],
            "swatches_per_book": sum(l["swatches_per_book"] for l in costs["lines"]),
            "swatches": swatches,
        },
        "delivery": delivery_info,
        "price": {"total_excl_vat": costs["total"], "per_book": costs["price_per_book"],
                  "lines": costing_engine.customer_price_lines(costs)},  # selling prices, no costs or margin
        "assumptions": _assumptions(order, today, costs),
    }

    return serialise({
        "ok": True,
        "quote_id": quote_id,
        "issued": today,
        "valid_until": today + timedelta(days=valid_days),
        "data_versions": data_versions(data),  # FR-58
        "order_fingerprint": order_fingerprint(order),  # FR-64
        "results": checked["results"],
        "slots": checked["slots"],
        "rush": checked["rush"],
        "delivery": delivery_info,
        "internal_costing": costs,  # FR-44: staff only, collapsed on screen
        "customer_quote": customer_quote,  # FR-49
    })


def is_quote_current(quote, raw, data):
    """FR-64: a quote is current only if the order has not changed since it was made."""
    order, _ = rules_engine.parse_order(raw, data)
    return bool(quote.get("ok")) and quote.get("order_fingerprint") == order_fingerprint(order)


def can_print(quote, raw, data):
    """FR-49, FR-64: only a valid, up-to-date quote may be printed for the customer."""
    return is_quote_current(quote, raw, data)


# ---------------------------------------------------------------------------
# JSON helper
# ---------------------------------------------------------------------------

def serialise(value):
    """Turn Decimals into fixed strings and dates into ISO text, for JSON."""
    if isinstance(value, Decimal):
        return f"{value:f}"
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: serialise(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serialise(v) for v in value]
    return value
