"""Costing and pricing engine (FR-28 to FR-43, FR-63, FR-65).

Layer 3 (the engine) in the technical architecture: the cost calculator.

Every rate and time comes from costing.json; this file only holds formulas.
All money uses Decimal and is rounded half-up to the penny (FR-41).

The 7-step sequence (Requirements, section 3):
  1. Validated order (checked by rules_engine before we get here)
  2. Direct costs: materials, cutting, edge finishing, assembly, covers, quality check
  3. Complexity and volume adjustments
  4. Rush surcharge, if needed
  5. Manufacturing base cost
  6. Gross margin -> selling price
  7. Proposed total = selling price + shipping + customs fee
"""

from decimal import Decimal, ROUND_HALF_UP, ROUND_FLOOR, ROUND_CEILING

PENNY = Decimal("0.01")
SIXTY = Decimal("60")
CM2_PER_M2 = Decimal("10000")


class MissingRateError(Exception):
    """A rate or time needed for the quote is missing (FR-65).

    We never treat a missing value as zero: the quote is blocked instead.
    """


def money(value):
    """Round a Decimal to the nearest penny, halves rounded up (FR-41)."""
    return Decimal(value).quantize(PENNY, rounding=ROUND_HALF_UP)


def _need(section, key, label):
    """Read one value from a costing section or stop with MissingRateError (FR-65)."""
    value = section.get(key) if isinstance(section, dict) else None
    if value is None:
        raise MissingRateError(f"Missing {label} in costing data")
    return Decimal(str(value)) if not isinstance(value, Decimal) else value


# ---------------------------------------------------------------------------
# Small single-purpose formulas. Each one is tested on its own.
# ---------------------------------------------------------------------------

def swatch_area_m2(width_cm, height_cm):
    """Area of one swatch in square metres, e.g. 15 x 15 cm = 0.0225 m2."""
    return Decimal(width_cm) * Decimal(height_cm) / CM2_PER_M2


def material_cost(area_m2, swatch_count, price_per_m2, waste):
    """FR-28: area x swatches x price per m2 x (1 + waste allowance)."""
    return money(Decimal(area_m2) * Decimal(swatch_count) * Decimal(price_per_m2) * (1 + Decimal(waste)))


def cutting_cost(setup_minutes, swatch_count, minutes_per_swatch, multiplier, machine_rate):
    """FR-30: [set-up + (swatches x minutes per swatch x handling multiplier)] / 60 x machine rate."""
    minutes = Decimal(setup_minutes) + Decimal(swatch_count) * Decimal(minutes_per_swatch) * Decimal(multiplier)
    return money(minutes / SIXTY * Decimal(machine_rate))


def edge_cost(swatch_count, minutes_per_swatch, hourly_rate_total):
    """FR-31: swatches x minutes per swatch / 60 x hourly rate.

    When a worker and a machine run together (overlocking), the hourly rate
    passed in is worker + machine, so both are charged for the same minutes.
    """
    return money(Decimal(swatch_count) * Decimal(minutes_per_swatch) / SIXTY * Decimal(hourly_rate_total))


def assembly_cost(base_minutes_per_book, minutes_per_swatch, swatches_per_book, books, worker_rate):
    """FR-32: (base time per book + mounting time x swatches per book) x books x worker rate."""
    minutes = (Decimal(base_minutes_per_book) + Decimal(minutes_per_swatch) * swatches_per_book) * books
    return money(minutes / SIXTY * Decimal(worker_rate))


def cover_cost(cost_per_book, tooling_cost, books):
    """FR-33: cost per book x books, plus one-off tooling (paid once per order, FR-36)."""
    return money(Decimal(cost_per_book) * books + Decimal(tooling_cost))


def quality_check_cost(minutes_per_book, books, worker_rate):
    """FR-35: quality check minutes per book x books at the worker rate."""
    return money(Decimal(minutes_per_book) * books / SIXTY * Decimal(worker_rate))


def selling_price(base_cost, margin):
    """FR-39: true gross margin, price = base cost / (1 - margin). Not a markup."""
    margin = Decimal(margin)
    if margin < 0 or margin >= 1:
        raise ValueError("Margin must be at least 0 and below 1 (FR-39)")
    return money(Decimal(base_cost) / (1 - margin))


def proposed_total(selling, shipping, customs_fee):
    """FR-40: margin applies to manufacturing only; shipping and customs are added after."""
    return money(Decimal(selling) + Decimal(shipping) + Decimal(customs_fee))


def complexity_multiplier(distinct_materials, swatches_per_book, handling_classes, complexity_data):
    """FR-34: start at the base value, add each factor whose threshold is passed, cap at the maximum.

    Returns the multiplier and the list of factors that applied, so the quote
    can explain itself (FR-43).
    """
    measures = {
        "distinct_materials": distinct_materials,
        "swatches_per_book": swatches_per_book,
        "handling_classes": handling_classes,
    }
    multiplier = _need(complexity_data, "base", "complexity.base")
    applied = []
    for factor in complexity_data.get("factors", []):
        if measures.get(factor["measure"], 0) > factor["over"]:
            multiplier += Decimal(str(factor["add"]))
            applied.append(factor["label"])
    maximum = _need(complexity_data, "maximum", "complexity.maximum")
    return min(multiplier, maximum), applied


def volume_reduction_rate(books, volume_data):
    """FR-36: find the one tier the book count falls in (tiers do not add up)."""
    for tier in volume_data.get("tiers", []):
        top = tier.get("max_books")
        if books >= tier["min_books"] and (top is None or books <= top):
            return Decimal(str(tier["reduction"]))
    return Decimal("0")


def plan_parcels(book_weight_g, books, max_parcel_kg, packaging_g):
    """FR-38: how many books fit in one parcel, and how many parcels we need.

    books per parcel = floor((parcel limit - packaging) / book weight)
    parcels          = ceil(books / books per parcel)
    If not even one book fits, books_per_parcel is 0 and the order needs
    a manual shipping review.
    """
    limit_g = Decimal(max_parcel_kg) * 1000 - Decimal(packaging_g)
    per_parcel = int((limit_g / Decimal(book_weight_g)).to_integral_value(rounding=ROUND_FLOOR))
    if per_parcel <= 0:
        return {"books_per_parcel": 0, "parcels": 0}
    parcels = int((Decimal(books) / per_parcel).to_integral_value(rounding=ROUND_CEILING))
    return {"books_per_parcel": per_parcel, "parcels": parcels}


# ---------------------------------------------------------------------------
# Helpers that read the order together with the data.
# ---------------------------------------------------------------------------

def _materials_by_id(data):
    """Index catalogue materials by id for quick lookups."""
    return {m["id"]: m for m in data["catalogue"]["materials"]}


def book_weight_g(order, data):
    """FR-38: one book = sum(swatch area x fabric gsm) + cover + mounting cards."""
    materials = _materials_by_id(data)
    parcel = data["costing"]["parcel"]
    size = data["rules"]["swatch_sizes"][order["swatch_size"]]
    area = swatch_area_m2(size["width_cm"], size["height_cm"])
    fabric = Decimal("0")
    swatches = 0
    for line in order["lines"]:
        count = len(line["colours"])
        fabric += area * Decimal(materials[line["material_id"]]["gsm"]) * count
        swatches += count
    cover = _need(parcel, "cover_weight_g", "parcel.cover_weight_g")
    card = _need(parcel, "mounting_card_g_per_swatch", "parcel.mounting_card_g_per_swatch")
    return fabric + cover + card * swatches


def shipping_plan(order, data):
    """FR-38: weight, parcels and shipping charge for the chosen service."""
    costing = data["costing"]
    service = costing["shipping_services"][order["service"]]
    packaging = _need(costing["parcel"], "packaging_g_per_parcel", "parcel.packaging_g_per_parcel")
    weight = book_weight_g(order, data)
    plan = plan_parcels(weight, order["books"], service["max_parcel_kg"], packaging)
    rate = _need(service, "rate_per_parcel", f"{order['service']}.rate_per_parcel")
    plan.update({
        "service_label": service["label"],
        "book_weight_g": weight.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP),
        "rate_per_parcel": money(rate),
        "charge": money(rate * plan["parcels"]),
        "customs_fee": money(_need(service, "customs_fee", f"{order['service']}.customs_fee")),
        "manual_review": plan["books_per_parcel"] == 0,
    })
    return plan


def customer_price_lines(costs):
    """FR-49: the customer's price breakdown, at selling prices.

    The selling price is shared across a few customer-facing lines in proportion
    to their cost, so the margin sits inside every line and is never shown.
    Any penny left over from rounding goes on the largest line, so the lines
    always add up exactly to the total.
    """
    groups = [
        ("Materials", costs["materials"]),
        ("Cutting and edge finishing", costs["cutting"] + costs["edge_finishing"]),
        ("Assembly and quality checks",
         costs["assembly"] + costs["quality_check"] + costs["complexity"] - costs["volume_reduction"]),
        ("Covers and tooling", costs["covers_and_tooling"]),
        ("Rush production", costs["rush_surcharge"]),
    ]
    groups = [(label, cost) for label, cost in groups if cost > 0]
    base = sum(cost for _, cost in groups)
    lines = [{"label": label, "amount": money(costs["selling_price"] * cost / base)} for label, cost in groups]
    largest = max(lines, key=lambda line: line["amount"])
    largest["amount"] += costs["selling_price"] - sum(line["amount"] for line in lines)
    shipping = costs["shipping"]
    lines.append({"label": f"Delivery: {shipping['service_label']}, {shipping['parcels']} parcel(s)", "amount": shipping["charge"]})
    if shipping["customs_fee"] > 0:
        lines.append({"label": "Customs and export documents", "amount": shipping["customs_fee"]})
    return lines


# ---------------------------------------------------------------------------
# The full pipeline.
# ---------------------------------------------------------------------------

def calculate(order, data, rush=False, margin=None):
    """Run the 7-step pricing sequence and return a traceable breakdown (FR-43).

    order: a validated order (see quote_service for the shape)
    rush:  True when the rules engine found the date needs accelerated work
    margin: optional override; defaults to the margin in costing.json
    """
    costing = data["costing"]
    rules = data["rules"]
    materials = _materials_by_id(data)
    books = order["books"]
    worker = _need(costing["hourly_rates"], "worker", "hourly_rates.worker")
    machine = _need(costing["hourly_rates"], "machine", "hourly_rates.machine")
    size = rules["swatch_sizes"][order["swatch_size"]]
    area = swatch_area_m2(size["width_cm"], size["height_cm"])
    cutting_data = costing["cutting"]

    # ---- Step 2: direct costs, per material line (FR-28 to FR-31, FR-43) ----
    line_costs = []
    for line in order["lines"]:
        material = materials[line["material_id"]]
        handling = material["handling_class"]
        swatches_per_book = len(line["colours"])
        total_swatches = swatches_per_book * books  # Q in FR-30

        price = _need(costing["material_prices_per_m2"], material["id"], f"material price for {material['name']}")
        waste = _need(costing["waste_allowance"], handling, f"waste allowance for {handling}")
        multiplier = _need(cutting_data["handling_multipliers"], handling, f"cutting multiplier for {handling}")
        edge_spec = costing["edge_finishing"].get(line["edge"])
        if not edge_spec:
            raise MissingRateError(f"Missing edge finishing time for {line['edge']}")
        edge_rate = Decimal("0")
        if "worker" in edge_spec["uses"]:
            edge_rate += worker
        if "machine" in edge_spec["uses"]:
            edge_rate += machine

        line_costs.append({
            "material": material["name"],
            "handling_class": handling,
            "edge": line["edge"],
            "swatches_per_book": swatches_per_book,
            "total_swatches": total_swatches,
            "materials": material_cost(area, total_swatches, price, waste),
            "cutting": cutting_cost(
                _need(cutting_data, "setup_minutes_per_material_line", "cutting set-up minutes"),
                total_swatches,
                _need(cutting_data, "minutes_per_swatch", "cutting minutes per swatch"),
                multiplier, machine),
            "edge_finishing": edge_cost(total_swatches, _need(edge_spec, "minutes_per_swatch", "edge minutes"), edge_rate),
        })

    # Order-level direct costs (FR-32, FR-33, FR-35).
    swatches_per_book = sum(l["swatches_per_book"] for l in line_costs)
    assembly = assembly_cost(
        _need(costing["assembly"], "base_minutes_per_book", "assembly base minutes"),
        _need(costing["assembly"], "minutes_per_swatch", "assembly minutes per swatch"),
        swatches_per_book, books, worker)
    cover = costing["covers"].get(order["cover"])
    if not cover:
        raise MissingRateError(f"Missing cover cost for {order['cover']}")
    covers = cover_cost(_need(cover, "cost_per_book", "cover cost per book"), _need(cover, "tooling_cost", "tooling cost"), books)
    quality = quality_check_cost(_need(costing["quality_check"], "minutes_per_book", "QC minutes"), books, worker)

    # Category totals are sums of the rounded lines, so they always reconcile (FR-41).
    materials_total = sum((l["materials"] for l in line_costs), Decimal("0"))
    cutting_total = sum((l["cutting"] for l in line_costs), Decimal("0"))
    edge_total = sum((l["edge_finishing"] for l in line_costs), Decimal("0"))

    # ---- Step 3a: complexity (FR-34), only on edge finishing and assembly ----
    distinct_classes = len({l["handling_class"] for l in line_costs})
    factor, factors_applied = complexity_multiplier(len(line_costs), swatches_per_book, distinct_classes, costing["complexity"])
    complexity = money((factor - 1) * (edge_total + assembly))

    # ---- Step 3b: volume efficiency (FR-36), on assembly and quality check time ----
    volume_rate = volume_reduction_rate(books, costing["volume_efficiency"])
    volume = money(volume_rate * (assembly + quality))  # shown as a reduction

    # ---- Step 4: rush surcharge (FR-37), after complexity and volume ----
    rush_rate = _need(costing["rush"], "surcharge", "rush surcharge") if rush else Decimal("0")
    eligible = cutting_total + edge_total + assembly + quality + complexity - volume
    rush_cost = money(rush_rate * eligible)

    # ---- Step 5: manufacturing base cost = exact sum of the rounded lines (FR-41) ----
    base_cost = (materials_total + cutting_total + edge_total + assembly + covers + quality
                 + complexity - volume + rush_cost)

    # ---- Step 6: gross margin (FR-39). Burdened rates already hold overheads (FR-63). ----
    if margin is None:
        margin = _need(costing["margin"], "default_gross_margin", "default gross margin")
    selling = selling_price(base_cost, margin)

    # ---- Step 7: shipping and customs added after the margin (FR-38, FR-40) ----
    shipping = shipping_plan(order, data)
    total = proposed_total(selling, shipping["charge"], shipping["customs_fee"])
    per_book = money(total / books)  # for information; the total is binding (FR-41)

    return {
        "lines": line_costs,
        "materials": materials_total,
        "cutting": cutting_total,
        "edge_finishing": edge_total,
        "assembly": assembly,
        "covers_and_tooling": covers,
        "quality_check": quality,
        "complexity_multiplier": factor,
        "complexity_factors": factors_applied,
        "complexity": complexity,
        "volume_reduction_rate": volume_rate,
        "volume_reduction": volume,
        "rush_applied": rush,
        "rush_rate": rush_rate,
        "rush_surcharge": rush_cost,
        "base_cost": base_cost,
        "margin": Decimal(margin),
        "gross_profit": selling - base_cost,
        "selling_price": selling,
        "shipping": shipping,
        "total": total,
        "price_per_book": per_book,
    }
