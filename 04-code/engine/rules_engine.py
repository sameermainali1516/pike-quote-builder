"""Rules engine (FR-13, FR-16 to FR-27).

Layer 3 (the engine) in the technical architecture: the rules checker.

Checks an order against the rules in rules.json and the catalogue.
Every check returns the same structured result (FR-27):

    {"rule_id": "FR-19", "severity": "block" | "warn" | "ok",
     "message": "...", "suggested_fix": "..." or None}

The screen only displays these results. It never applies rule logic itself (FR-54).
"""

import math
import re
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
# A person's name: letters (accented letters too), spaces, hyphens, apostrophes and full stops.
# It must start with a letter, so "J0hn" or "123" is refused.
PERSON_NAME = re.compile(r"^[^\W\d_](?:[^\W\d_]|[ '\u2019.\-])*$")
# A UK phone number, once spaces, hyphens and brackets are taken out:
# 0 then 9 or 10 more digits (01234 567890, 07700 900123), or +44 then 10 digits.
UK_PHONE = re.compile(r"^(?:0\d{9,10}|\+44\d{10})$")
# Longest text allowed in each customer field (characters).
MAX_LENGTH = {"name": 100, "company": 100, "email": 254, "phone": 20, "customer_ref": 50, "job_ref": 50}
FIELD_LABEL = {"name": "Customer name", "company": "Company", "email": "Email", "phone": "Phone",
               "customer_ref": "Customer reference", "job_ref": "Job reference"}
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def result(rule_id, severity, message, suggested_fix=None, field=None):
    """Build one structured rule result (FR-27)."""
    return {"rule_id": rule_id, "severity": severity, "message": message,
            "suggested_fix": suggested_fix, "field": field}


# ---------------------------------------------------------------------------
# Working-day calendar (FR-26)
# ---------------------------------------------------------------------------

def _calendar(rules):
    """Return the non-working weekday numbers and the public holidays from rules.json."""
    cal = rules.get("working_calendar", {})
    weekend = {WEEKDAYS.index(d) for d in cal.get("non_working_weekdays", ["Saturday", "Sunday"])}
    holidays = {date.fromisoformat(d) for d in cal.get("public_holidays", [])}
    return weekend, holidays


def is_working_day(day, rules):
    """FR-26: a working day is not a weekend day and not a listed public holiday."""
    weekend, holidays = _calendar(rules)
    return day.weekday() not in weekend and day not in holidays


def add_working_days(start, days, rules):
    """FR-26: the date that is `days` working days after `start`.

    Work starts on the next working day, so add_working_days(Friday, 1) is Monday.
    """
    current = start
    counted = 0
    while counted < days:
        current += timedelta(days=1)
        if is_working_day(current, rules):
            counted += 1
    return current


def working_days_between(start, end, rules):
    """Number of working days after `start` up to and including `end` (0 if end is not later)."""
    count, current = 0, start
    while current < end:
        current += timedelta(days=1)
        if is_working_day(current, rules):
            count += 1
    return count


def lead_times(cover, transit_days, today, rules):
    """FR-22: earliest standard and rush delivery dates for this cover and service.

    standard production = base days + cover preparation days
    minimum production  = minimum days + cover preparation days
    delivery            = production finish + transit working days
    """
    lead = rules["lead_time"]
    cover_days = lead["cover_preparation_days"][cover]
    standard_days = lead["base_production_days"] + cover_days
    minimum_days = lead["minimum_production_days"] + cover_days
    standard_done = add_working_days(today, standard_days, rules)
    rush_done = add_working_days(today, minimum_days, rules)
    return {
        "standard_production_days": standard_days,
        "minimum_production_days": minimum_days,
        "transit_working_days": transit_days,
        "standard_completion": standard_done,
        "earliest_standard_delivery": add_working_days(standard_done, transit_days, rules),
        "rush_completion": rush_done,
        "earliest_rush_delivery": add_working_days(rush_done, transit_days, rules),
    }


# ---------------------------------------------------------------------------
# Book capacity (FR-13, FR-17, FR-18)
# ---------------------------------------------------------------------------

def slot_usage(lines, swatch_size, books, data):
    """FR-13: slots used, capacity and swatch counts for the current book.

    Each swatch uses the slot weight of its handling class (FR-18),
    for example 1.5 for thick/heavy and coated fabrics.
    """
    rules = data["rules"]
    materials = {m["id"]: m for m in data["catalogue"]["materials"]}
    used = Decimal("0")
    by_material = []
    swatches = 0
    for line in lines:
        material = materials.get(line.get("material_id"))
        if not material:
            continue
        count = len(line.get("colours", []))
        weight = Decimal(str(rules["slot_weights"][material["handling_class"]]))
        slots = weight * count
        used += slots
        swatches += count
        by_material.append({"material": material["name"], "swatches": count,
                            "slot_weight": weight, "slots": slots})
    size = rules["swatch_sizes"].get(swatch_size)
    capacity = Decimal(size["capacity_slots"]) if size else None
    return {
        "used": used,
        "capacity": capacity,
        "remaining": (capacity - used) if capacity is not None else None,
        "swatches_per_book": swatches,
        "total_swatches": swatches * (books or 0),
        "by_material": by_material,
    }


def _overload_fix(used, size_id, data):
    """FR-19: suggest smaller swatches, fewer swatches, or separate quotes."""
    rules = data["rules"]
    capacity = Decimal(rules["swatch_sizes"][size_id]["capacity_slots"])
    ideas = []
    roomier = sorted((s for sid, s in rules["swatch_sizes"].items()
                      if sid != size_id and Decimal(s["capacity_slots"]) >= used),
                     key=lambda s: s["capacity_slots"])
    if roomier:
        ideas.append(f"choose {roomier[0]['label']} swatches ({roomier[0]['capacity_slots']} slots)")
    over = used - capacity
    ideas.append(f"remove swatches worth {over.normalize():f} slots")
    volumes = math.ceil(used / capacity)
    ideas.append(f"split the collection into {volumes} separate quotes")
    return "Fix: " + ", or ".join(ideas) + ". Ordering more identical copies will not help."


# ---------------------------------------------------------------------------
# Reading the raw order (FR-16)
# ---------------------------------------------------------------------------

def parse_order(raw, data):
    """FR-16: turn raw form input into a clean order and list any field errors.

    Returns (order, results). The order keeps whatever could be read, so the
    screen can still show slot usage while the designer is typing.
    """
    raw = raw or {}
    rules = data["rules"]
    costing = data["costing"]
    results = []
    customer = {k: str((raw.get("customer") or {}).get(k, "")).strip()
                for k in ("name", "company", "email", "phone", "customer_ref", "job_ref")}

    # FR-01: customer name is required; email and phone are checked only if given.
    too_long = {k for k, v in customer.items() if len(v) > MAX_LENGTH[k]}
    for k in sorted(too_long):
        results.append(result("FR-01", "block", f"{FIELD_LABEL[k]} is too long.",
                              f"Use {MAX_LENGTH[k]} characters or fewer.", f"customer.{k}"))
    if not customer["name"]:
        results.append(result("FR-01", "block", "Customer name is required.", "Enter the customer's name.", "customer.name"))
    elif "name" not in too_long and not PERSON_NAME.match(customer["name"]):
        results.append(result("FR-01", "block", "Customer name can only contain letters.",
                              "Use letters, spaces, hyphens and apostrophes, e.g. Mary-Jane O'Neil.", "customer.name"))
    if customer["email"] and "email" not in too_long and not EMAIL.match(customer["email"]):
        results.append(result("FR-01", "block", "Email address is not valid.", "Check the email address.", "customer.email"))
    if customer["phone"] and "phone" not in too_long and not UK_PHONE.match(re.sub(r"[\s()\-]", "", customer["phone"])):
        results.append(result("FR-01", "block", "Phone number is not a valid UK number.",
                              "Use 10 or 11 digits starting with 0 (e.g. 01234 567890), or +44 and 10 digits.",
                              "customer.phone"))

    # FR-09: books must be a whole number within the configured limits.
    books = None
    limits = rules["order_limits"]
    raw_books = raw.get("books")
    try:
        number = Decimal(str(raw_books).strip())
        if number != number.to_integral_value():
            raise ValueError
        books = int(number)
    except Exception:
        results.append(result("FR-09", "block", "Number of books must be a whole number.", None, "books"))
    if books is not None and not (limits["min_books"] <= books <= limits["max_books"]):
        results.append(result("FR-09", "block",
                              f"Number of books must be between {limits['min_books']} and {limits['max_books']}.", None, "books"))
        books = None

    # FR-07, FR-08: swatch size and cover must be known options.
    swatch_size = raw.get("swatch_size")
    if swatch_size not in rules["swatch_sizes"]:
        results.append(result("FR-07", "block", "Choose a swatch size.", None, "swatch_size"))
        swatch_size = None
    cover = raw.get("cover")
    if cover not in rules["lead_time"]["cover_preparation_days"]:
        results.append(result("FR-08", "block", "Choose a cover type.", None, "cover"))
        cover = None

    # FR-11: destination and a service offered for that destination.
    destination = raw.get("destination")
    service = raw.get("service")
    dest = costing["destinations"].get(destination)
    if not dest:
        results.append(result("FR-11", "block", "Choose a delivery destination.", None, "destination"))
        destination = service = None
    elif service not in dest["services"]:
        results.append(result("FR-11", "block", "Choose a shipping service available for this destination.", None, "service"))
        service = None

    # FR-10: required date must be a real date (later checks compare it to lead times).
    required = None
    try:
        required = date.fromisoformat(str(raw.get("required_date", "")))
    except ValueError:
        results.append(result("FR-10", "block", "Choose the required delivery date.", None, "required_date"))

    # FR-12: notes up to the configured length.
    notes = str(raw.get("notes") or "")
    if len(notes) > rules["notes_max_characters"]:
        results.append(result("FR-12", "block", f"Notes must be {rules['notes_max_characters']} characters or fewer.", None, "notes"))

    lines = []
    for raw_line in raw.get("lines") or []:
        lines.append({
            "material_id": raw_line.get("material_id"),
            "colours": [c for c in (raw_line.get("colours") or []) if c],
            "edge": raw_line.get("edge"),
        })

    order = {
        "customer": customer, "lines": lines, "swatch_size": swatch_size, "cover": cover,
        "books": books, "destination": destination, "service": service,
        "required_date": required, "notes": notes, "manual_review": bool(raw.get("manual_review")),
    }
    return order, results


# ---------------------------------------------------------------------------
# Business rules (FR-17 to FR-24)
# ---------------------------------------------------------------------------

def check_lines(order, data):
    """FR-02, FR-03, FR-06, FR-20, FR-21: materials, colours and edge treatments."""
    rules = data["rules"]
    materials = {m["id"]: m for m in data["catalogue"]["materials"]}
    results = []
    if not order["lines"]:
        return [result("FR-02", "block", "Add at least one material line.", None, "lines")]

    seen = set()
    distinct = set()
    edge_problems = 0
    for i, line in enumerate(order["lines"], start=1):
        material = materials.get(line["material_id"])
        if not material or not material.get("active"):
            results.append(result("FR-02", "block", f"Material line {i}: choose an available material.", None, f"lines.{i}"))
            continue
        distinct.add(material["id"])
        codes = {c["code"] for c in material["colours"]}

        # FR-03: at least one colour, colours from the catalogue, no duplicates.
        if not line["colours"]:
            results.append(result("FR-03", "block", f"{material['name']}: choose at least one colour.", None, f"lines.{i}"))
        for code in line["colours"]:
            if code not in codes:
                results.append(result("FR-03", "block", f"{material['name']}: colour {code} is not in the catalogue.", None, f"lines.{i}"))
            elif (material["id"], code) in seen:
                results.append(result("FR-03", "block", f"{material['name']} colour {code} is already in this book.",
                                      "Remove the duplicate colour.", f"lines.{i}"))
            seen.add((material["id"], code))

        # FR-20: edge treatment must suit the handling class, minus any material exclusions.
        allowed = allowed_edges(material, rules)
        if line["edge"] not in allowed:
            edge_problems += 1
            names = ", ".join(rules["edge_treatments"][e] for e in allowed)
            edge_name = rules["edge_treatments"].get(line["edge"], "No edge treatment")
            results.append(result("FR-20", "block",
                                  f"{edge_name} is not allowed for {material['name']} "
                                  f"({rules['handling_classes'][material['handling_class']].lower()}).",
                                  f"Choose: {names}.", f"lines.{i}.edge"))
    if not edge_problems and order["lines"]:
        results.append(result("FR-20", "ok", "Edge treatments suit every fabric."))

    # FR-21: maximum number of distinct materials per book.
    limit = rules["max_materials_per_book"]
    if len(distinct) > limit:
        results.append(result("FR-21", "block", f"{len(distinct)} materials in one book; the maximum is {limit}.",
                              f"Remove {len(distinct) - limit} material line(s) or split into separate quotes.", "lines"))
    else:
        results.append(result("FR-21", "ok", f"{len(distinct)} of {limit} materials used."))
    return results


def allowed_edges(material, rules):
    """FR-06, FR-20: edge treatments allowed for one catalogue material."""
    allowed = rules["edge_compatibility"][material["handling_class"]]
    excluded = rules.get("material_edge_exclusions", {}).get(material["id"], [])
    return [e for e in allowed if e not in excluded]


def check_capacity(order, data):
    """FR-17, FR-18, FR-19: total slots must fit the chosen swatch size."""
    if not order["swatch_size"]:
        return [], None
    usage = slot_usage(order["lines"], order["swatch_size"], order["books"], data)
    used, capacity = usage["used"], usage["capacity"]
    shown = used.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    if used > capacity:
        return [result("FR-19", "block", f"Book over capacity: {shown} of {capacity} slots used.",
                       _overload_fix(used, order["swatch_size"], data), "swatch_size")], usage
    return [result("FR-17", "ok", f"{shown} of {capacity} slots used.")], usage


def check_dates(order, data, today):
    """FR-10, FR-22, FR-37: is the required date possible, and does it need a rush?

    Returns (results, lead_time, rush). Lead times are returned as soon as the
    cover and service are known, so the screen can limit the date picker.
    """
    if not (order["cover"] and order["service"]):
        return [], None, False
    rules = data["rules"]
    transit = data["costing"]["shipping_services"][order["service"]]["transit_working_days"]
    lead = lead_times(order["cover"], transit, today, rules)
    required = order["required_date"]
    if not required:
        return [], lead, False
    if required <= today:
        return [result("FR-10", "block", "Required date must be after today.", None, "required_date")], lead, False
    if required < lead["earliest_rush_delivery"]:
        return [result("FR-22", "block",
                       f"Cannot deliver by {required:%a %d %b %Y}. The earliest possible date, even with a rush, "
                       f"is {lead['earliest_rush_delivery']:%a %d %b %Y}.",
                       "Agree a later date or a faster shipping service with the customer.", "required_date")], lead, False
    if required < lead["earliest_standard_delivery"]:
        rush_pct = f"{(Decimal(str(data['costing']['rush']['surcharge'])) * 100).normalize():f}"
        return [result("FR-22", "warn",
                       f"Rush order: standard delivery is {lead['earliest_standard_delivery']:%a %d %b %Y}. "
                       f"A {rush_pct}% rush surcharge is added to labour and machine costs.",
                       None, "required_date")], lead, True
    spare = working_days_between(lead["earliest_standard_delivery"], required, rules)
    return [result("FR-22", "ok", f"Standard lead time meets the date with {spare} working days to spare.")], lead, False


def check_commercial(order, data):
    """FR-12, FR-23, FR-24: notes needing review, low cover quantity, customs."""
    rules = data["rules"]
    results = []
    minimum = rules["minimum_economic_cover_quantity"].get(order["cover"]) if order["cover"] else None
    if minimum and order["books"] is not None:
        label = data["costing"]["covers"][order["cover"]]["label"]
        if order["books"] < minimum:
            results.append(result("FR-23", "warn",
                                  f"{label} cover for {order['books']} books: below the minimum economic quantity of {minimum}. "
                                  f"One-off tooling makes each book expensive.", None, "cover"))
        else:
            results.append(result("FR-23", "ok", f"{label} cover at {order['books']} books meets the minimum of {minimum}."))
    if order["destination"] in rules.get("customs_required_destinations", []):
        results.append(result("FR-24", "warn",
                              "International shipment: customs declaration and export documents needed. "
                              "Customs fee added to the quote.", None, "destination"))
    if order["manual_review"]:
        results.append(result("FR-12", "warn", "Special requirements need manual review before this quote is issued.", None, "notes"))
    return results


def check_order(raw, data, today):
    """Run every rule on a raw order (FR-16 to FR-27).

    Returns a dict with the clean order, all rule results, slot usage,
    lead times and whether a rush surcharge applies.
    """
    order, results = parse_order(raw, data)
    results += check_lines(order, data)
    capacity_results, usage = check_capacity(order, data)
    results += capacity_results
    date_results, lead, rush = check_dates(order, data, today)
    results += date_results
    results += check_commercial(order, data)
    return {"order": order, "results": results, "slots": usage, "lead_time": lead, "rush": rush,
            "blocked": any(r["severity"] == "block" for r in results)}
