"""Loads the three data stores and checks them before use.

Layer 3 (the engine) in the technical architecture: the data reader.
It is the only module that opens the JSON files in data/.

The catalogue, rules and costing data live in JSON files, not in code
(FR-52, FR-53, FR-62). This module reads them and refuses to start if
anything is missing or wrong (FR-57, FR-65).
"""

import json
import re
from datetime import date
from decimal import Decimal
from pathlib import Path

DATA_FILES = ("catalogue", "rules", "costing")
HEX_COLOUR = re.compile(r"^#[0-9A-Fa-f]{6}$")


class DataError(Exception):
    """Raised when a data file is missing, invalid or inconsistent (FR-57).

    The message lists every problem as 'file -> field: what is wrong',
    so whoever maintains the data knows exactly what to fix.
    """

    def __init__(self, problems):
        """Keep the (file, field, message) problems and build one readable message."""
        self.problems = problems
        lines = [f"{file} -> {field}: {message}" for file, field, message in problems]
        super().__init__("Data check failed:\n  " + "\n  ".join(lines))


def load_data(data_dir, validate=True):
    """Read catalogue.json, rules.json and costing.json from a folder.

    Numbers with decimals are read as Decimal, not float, so money stays
    exact (FR-41). Set validate=False only in tests that need broken data.
    """
    data = {}
    for name in DATA_FILES:
        path = Path(data_dir) / f"{name}.json"
        if not path.exists():
            raise DataError([(f"{name}.json", "(file)", "file not found")])
        with open(path, encoding="utf-8") as f:
            data[name] = json.load(f, parse_float=Decimal)
    if validate:
        validate_data(data)
    return data


def _is_positive_number(value):
    """True if value is a number greater than zero (bool does not count)."""
    return isinstance(value, (int, Decimal)) and not isinstance(value, bool) and value > 0


def _is_non_negative_number(value):
    """True if value is a number of zero or more (bool does not count)."""
    return isinstance(value, (int, Decimal)) and not isinstance(value, bool) and value >= 0


def validate_data(data):
    """Check all three datasets and their links to each other (FR-57, FR-65).

    Collects every problem first, then raises one DataError listing them all.
    A missing rate is never treated as zero: it stops the app from starting.
    """
    problems = []
    catalogue, rules, costing = data["catalogue"], data["rules"], data["costing"]

    # Every dataset needs a version and an effective date (FR-58).
    for name in DATA_FILES:
        for key in ("version", "effective_date"):
            if not data[name].get(key):
                problems.append((f"{name}.json", key, "missing"))

    handling_classes = set(rules.get("handling_classes", {}))
    edge_treatments = set(rules.get("edge_treatments", {}))

    # ---- rules.json ----
    for size_id, size in rules.get("swatch_sizes", {}).items():
        if not _is_positive_number(size.get("capacity_slots")):
            problems.append(("rules.json", f"swatch_sizes.{size_id}.capacity_slots", "must be a number above 0"))
        for key in ("width_cm", "height_cm"):
            if not _is_positive_number(size.get(key)):
                problems.append(("rules.json", f"swatch_sizes.{size_id}.{key}", "must be a number above 0"))
    for cls in handling_classes:
        if not _is_positive_number(rules.get("slot_weights", {}).get(cls)):
            problems.append(("rules.json", f"slot_weights.{cls}", "missing or not above 0"))
        allowed = rules.get("edge_compatibility", {}).get(cls)
        if not allowed:
            problems.append(("rules.json", f"edge_compatibility.{cls}", "missing"))
        else:
            for edge in allowed:
                if edge not in edge_treatments:
                    problems.append(("rules.json", f"edge_compatibility.{cls}", f"unknown edge treatment '{edge}'"))
    if not _is_positive_number(rules.get("max_materials_per_book")):
        problems.append(("rules.json", "max_materials_per_book", "must be a number above 0"))
    lead = rules.get("lead_time", {})
    for key in ("base_production_days", "minimum_production_days"):
        if not _is_positive_number(lead.get(key)):
            problems.append(("rules.json", f"lead_time.{key}", "must be a number above 0"))
    for holiday in rules.get("working_calendar", {}).get("public_holidays", []):
        try:
            date.fromisoformat(holiday)
        except (TypeError, ValueError):
            problems.append(("rules.json", "working_calendar.public_holidays", f"'{holiday}' is not a YYYY-MM-DD date"))

    # ---- catalogue.json ----
    seen_ids = set()
    for i, material in enumerate(catalogue.get("materials", [])):
        where = f"materials[{i}]"
        mid = material.get("id")
        if not mid:
            problems.append(("catalogue.json", f"{where}.id", "missing"))
            continue
        if mid in seen_ids:
            problems.append(("catalogue.json", f"{where}.id", f"duplicate id '{mid}'"))
        seen_ids.add(mid)
        if not material.get("name"):
            problems.append(("catalogue.json", f"{mid}.name", "missing"))
        if material.get("handling_class") not in handling_classes:
            problems.append(("catalogue.json", f"{mid}.handling_class", "not a handling class listed in rules.json"))
        if not _is_positive_number(material.get("gsm")):
            problems.append(("catalogue.json", f"{mid}.gsm", "must be a number above 0"))
        if not isinstance(material.get("active"), bool):
            problems.append(("catalogue.json", f"{mid}.active", "must be true or false"))
        colours = material.get("colours") or []
        if not colours:
            problems.append(("catalogue.json", f"{mid}.colours", "at least one colour is needed"))
        codes = set()
        for colour in colours:
            code = colour.get("code", "?")
            if code in codes:
                problems.append(("catalogue.json", f"{mid}.colours.{code}", "duplicate colour code"))
            codes.add(code)
            if not colour.get("name"):
                problems.append(("catalogue.json", f"{mid}.colours.{code}.name", "missing"))
            if not HEX_COLOUR.match(str(colour.get("hex", ""))):
                problems.append(("catalogue.json", f"{mid}.colours.{code}.hex", "must be a six-digit hex colour like #1B365D"))
        # Material-specific edge exclusions must point at real edges.
        for edge in rules.get("material_edge_exclusions", {}).get(mid, []):
            if edge not in edge_treatments:
                problems.append(("rules.json", f"material_edge_exclusions.{mid}", f"unknown edge treatment '{edge}'"))

    # ---- costing.json ----
    prices = costing.get("material_prices_per_m2", {})
    for material in catalogue.get("materials", []):
        if material.get("active") and not _is_positive_number(prices.get(material.get("id"))):
            problems.append(("costing.json", f"material_prices_per_m2.{material.get('id')}", "missing or not above 0"))
    for cls in handling_classes:
        if not _is_non_negative_number(costing.get("waste_allowance", {}).get(cls)):
            problems.append(("costing.json", f"waste_allowance.{cls}", "missing or negative"))
        if not _is_positive_number(costing.get("cutting", {}).get("handling_multipliers", {}).get(cls)):
            problems.append(("costing.json", f"cutting.handling_multipliers.{cls}", "missing or not above 0"))
    for who in ("worker", "machine"):
        if not _is_positive_number(costing.get("hourly_rates", {}).get(who)):
            problems.append(("costing.json", f"hourly_rates.{who}", "missing or not above 0"))
    for key in ("setup_minutes_per_material_line", "minutes_per_swatch"):
        if not _is_positive_number(costing.get("cutting", {}).get(key)):
            problems.append(("costing.json", f"cutting.{key}", "missing or not above 0"))
    for edge in edge_treatments:
        spec = costing.get("edge_finishing", {}).get(edge)
        if not spec or not _is_positive_number(spec.get("minutes_per_swatch")):
            problems.append(("costing.json", f"edge_finishing.{edge}.minutes_per_swatch", "missing or not above 0"))
        elif not spec.get("uses") or not set(spec["uses"]) <= {"worker", "machine"}:
            problems.append(("costing.json", f"edge_finishing.{edge}.uses", "must list 'worker' and/or 'machine'"))
    for key in ("base_minutes_per_book", "minutes_per_swatch"):
        if not _is_positive_number(costing.get("assembly", {}).get(key)):
            problems.append(("costing.json", f"assembly.{key}", "missing or not above 0"))
    for cover_id in rules.get("lead_time", {}).get("cover_preparation_days", {}):
        cover = costing.get("covers", {}).get(cover_id)
        if not cover or not _is_positive_number(cover.get("cost_per_book")) or not _is_non_negative_number(cover.get("tooling_cost")):
            problems.append(("costing.json", f"covers.{cover_id}", "cost_per_book or tooling_cost missing or invalid"))
    if not _is_positive_number(costing.get("quality_check", {}).get("minutes_per_book")):
        problems.append(("costing.json", "quality_check.minutes_per_book", "missing or not above 0"))
    margin = costing.get("margin", {}).get("default_gross_margin")
    if not _is_non_negative_number(margin) or margin >= 1:
        problems.append(("costing.json", "margin.default_gross_margin", "must be at least 0 and below 1 (FR-39)"))
    services = costing.get("shipping_services", {})
    for dest_id, dest in costing.get("destinations", {}).items():
        for service_id in dest.get("services", []):
            if service_id not in services:
                problems.append(("costing.json", f"destinations.{dest_id}.services", f"unknown service '{service_id}'"))
    for service_id, service in services.items():
        for key in ("max_parcel_kg", "transit_working_days", "rate_per_parcel"):
            if not _is_positive_number(service.get(key)):
                problems.append(("costing.json", f"shipping_services.{service_id}.{key}", "missing or not above 0"))
        if not _is_non_negative_number(service.get("customs_fee")):
            problems.append(("costing.json", f"shipping_services.{service_id}.customs_fee", "missing or negative"))
    parcel = costing.get("parcel", {})
    for key in ("cover_weight_g", "mounting_card_g_per_swatch", "packaging_g_per_parcel"):
        if not _is_non_negative_number(parcel.get(key)):
            problems.append(("costing.json", f"parcel.{key}", "missing or negative"))

    if problems:
        raise DataError(problems)
    return True


def data_versions(data):
    """Return the version of each dataset, recorded on every quote (FR-58)."""
    return {name: data[name].get("version") for name in DATA_FILES}
