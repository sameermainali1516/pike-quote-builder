"""The 10 critical acceptance tests (Requirements v1.3, section 9).

Most tests call the engine directly, without the web server, as shown in the technical architecture.

They cover: input checks, book capacity, lead time and rush, volume, margin,
the full priced order, the customer quote, bad data and a missing price.
TC-01 and TC-27 also go through the REST API, so the web layer is tested too.

Run from the 04-code folder:   pytest
Every test uses a fixed date (Mon 14 Dec 2026) so results never change (NFR-04).
"""

import copy
import random
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from engine import costing_engine, quote_service, rules_engine
from engine.data_loader import DataError, load_data, validate_data
from fastapi.testclient import TestClient

from web.main import create_app

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
TODAY = date(2026, 12, 14)
NOW = datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc)


@pytest.fixture(scope="module")
def data():
    """The real catalogue, rules and costing data, checked on load."""
    return load_data(DATA_DIR)


def velvet(n):
    """The first n velvet colour codes (velvet is thick/heavy: 1.5 slots each)."""
    return [f"VEL-{i:02d}" for i in range(1, n + 1)]


def make_order(**changes):
    """The TC-27 order by default. Pass keyword arguments to change parts of it."""
    order = {
        "customer": {"name": "Eleanor Marsh", "company": "Harlow Furniture Ltd",
                     "email": "e.marsh@harlow.example", "phone": "01945 000 123",
                     "customer_ref": "HF-SB-2027-03", "job_ref": "PK-J-10482"},
        "lines": [
            {"material_id": "velvet", "colours": velvet(4), "edge": "overlocked"},
            {"material_id": "plain_weave", "colours": ["PLW-01", "PLW-02", "PLW-03", "PLW-04"], "edge": "straight_cut"},
        ],
        "swatch_size": "medium", "cover": "printed", "books": 10,
        "destination": "uk", "service": "uk_express", "required_date": "2027-01-15",
        "notes": "", "manual_review": False,
    }
    order.update(changes)
    return order


def rule(checked, rule_id, severity=None):
    """Find the first result for a rule id (and severity, if given)."""
    for r in checked["results"]:
        if r["rule_id"] == rule_id and (severity is None or r["severity"] == severity):
            return r
    return None


def quote(order, data):
    """Create a quote with a fixed date, time and random suffix."""
    return quote_service.create_quote(order, data, today=TODAY, now=NOW, rng=random.Random(1))


@pytest.fixture(scope="module")
def client():
    """FastAPI TestClient; "with" runs the start-up that loads and checks the data."""
    with TestClient(create_app()) as test_client:
        yield test_client


# ---------------------------------------------------------------- input checks


def test_tc01_customer_name_blank_blocks_quote(data, client):
    """TC-01, FR-01: no customer name, no quote. The API answers 422 with the reason.
    The name must be letters only, the phone a UK number, and each field has a length limit."""
    order = make_order()
    order["customer"]["name"] = "  "
    result = quote(order, data)
    assert result["ok"] is False
    assert rule(result, "FR-01", "block")
    response = client.post("/api/v1/quotes", json=order)
    assert response.status_code == 422 and rule(response.json(), "FR-01", "block")

    def fr01_blocks(**customer):
        order = make_order()
        order["customer"].update(customer)
        return [r for r in quote(order, data)["results"] if r["rule_id"] == "FR-01" and r["severity"] == "block"]

    # Refused: digits in the name, a 7-digit phone number, a name over 100 characters.
    assert fr01_blocks(name="J0hn Smith")[0]["field"] == "customer.name"
    assert fr01_blocks(phone="1234567")[0]["field"] == "customer.phone"
    assert fr01_blocks(name="A" * 101)[0]["message"] == "Customer name is too long."
    # Accepted: real names with accents, hyphens and apostrophes; UK landline, mobile and +44 numbers.
    assert not fr01_blocks(name="Mary-Jane O'Neil", phone="01234 567890")
    assert not fr01_blocks(name="Zoë Ðurić", phone="07700 900123")
    assert not fr01_blocks(phone="+44 1234 567890")


def test_tc06_medium_book_with_31_slots_is_blocked_with_a_fix(data):
    """TC-06, FR-17, FR-19: 30 velvet slots + 1 plain weave slot = 31 > 30."""
    order = make_order(lines=[
        {"material_id": "velvet", "colours": velvet(20), "edge": "overlocked"},
        {"material_id": "plain_weave", "colours": ["PLW-01"], "edge": "straight_cut"},
    ])
    checked = quote_service.validate(order, data, TODAY)
    blocked = rule(checked, "FR-19", "block")
    assert blocked and "31.0 of 30" in blocked["message"]
    assert "Small" in blocked["suggested_fix"] and "separate quotes" in blocked["suggested_fix"]


def test_tc09_date_before_minimum_lead_time_is_blocked(data):
    """TC-09, FR-22: 3 working days is inside even the minimum lead time."""
    required = rules_engine.add_working_days(TODAY, 3, data["rules"])
    checked = quote_service.validate(make_order(required_date=required.isoformat()), data, TODAY)
    assert rule(checked, "FR-22", "block")


def test_tc24_date_in_rush_window_adds_20_percent(data):
    """TC-24, FR-22, FR-37: plain board, UK Express. Rush from 6 to 10 working days; 8 is a rush."""
    required = rules_engine.add_working_days(TODAY, 8, data["rules"])
    order = make_order(cover="plain_board", required_date=required.isoformat())
    result = quote(order, data)
    assert result["ok"] and result["rush"] is True
    assert rule(result, "FR-22", "warn")
    costs = result["internal_costing"]
    eligible = (Decimal(costs["cutting"]) + Decimal(costs["edge_finishing"]) + Decimal(costs["assembly"])
                + Decimal(costs["quality_check"]) + Decimal(costs["complexity"]) - Decimal(costs["volume_reduction"]))
    assert Decimal(costs["rush_surcharge"]) == costing_engine.money(eligible * Decimal("0.20"))
    assert Decimal(costs["rush_surcharge"]) > 0


def test_tc13_volume_efficiency_starts_at_25_books(data):
    """TC-13, FR-36: 24 books get no reduction; 25 books get 5% off assembly and QC."""
    at_24 = quote(make_order(books=24), data)["internal_costing"]
    at_25 = quote(make_order(books=25), data)["internal_costing"]
    assert Decimal(at_24["volume_reduction"]) == 0
    expected = costing_engine.money(Decimal("0.05") * (Decimal(at_25["assembly"]) + Decimal(at_25["quality_check"])))
    assert Decimal(at_25["volume_reduction"]) == expected > 0


def test_tc14_gross_margin_is_not_markup():
    """TC-14, FR-39: £100 at 35% margin = £153.85 (a markup would give £135.00)."""
    assert costing_engine.selling_price(Decimal("100"), Decimal("0.35")) == Decimal("153.85")


def test_tc27_full_order_reconciles_to_the_penny(data, client):
    """TC-27, FR-28 to FR-41, FR-43: every line, the base cost, the price and the total.

    The REST API (201 Created) must return the same total as the engine.
    """
    result = quote(make_order(), data)
    assert result["ok"] and result["rush"] is False
    c = result["internal_costing"]
    assert [l["materials"] for l in c["lines"]] == ["34.27", "17.82"]
    assert [l["cutting"] for l in c["lines"]] == ["10.20", "9.00"]
    assert [l["edge_finishing"] for l in c["lines"]] == ["18.00", "3.00"]
    expected = {"materials": "52.09", "cutting": "19.20", "edge_finishing": "21.00", "assembly": "24.80",
                "covers_and_tooling": "45.00", "quality_check": "6.00", "complexity": "0.00",
                "volume_reduction": "0.00", "rush_surcharge": "0.00", "base_cost": "168.09",
                "selling_price": "258.60", "total": "275.45", "price_per_book": "27.55"}
    for key, value in expected.items():
        assert c[key] == value, key
    assert c["shipping"]["parcels"] == 1 and c["shipping"]["charge"] == "16.85"
    assert result["data_versions"] == {"catalogue": "v1.2", "rules": "v1.2", "costing": "v1.2"}
    response = client.post("/api/v1/quotes", json=make_order(required_date="2027-03-01"))
    assert response.status_code == 201 and response.json()["internal_costing"]["total"] == "275.45"


def test_tc17_customer_quote_shows_prices_but_no_costs_or_margin(data):
    """TC-17, FR-49: the customer copy has a price breakdown at selling prices.

    The lines add up exactly to the total, and no cost, rate or margin appears.
    """
    customer = quote(make_order(), data)["customer_quote"]
    text = str(customer).lower()
    for hidden in ("margin", "base_cost", "hourly", "gross", "168.09"):
        assert hidden not in text
    lines = customer["price"]["lines"]
    assert sum(Decimal(l["amount"]) for l in lines) == Decimal("275.45")
    assert lines[0] == {"label": "Materials", "amount": "80.14"}  # cost £52.09 / (1 - 35%), rounded
    assert customer["price"]["total_excl_vat"] == "275.45" and customer["price"]["per_book"] == "27.55"


def test_tc18_invalid_material_rate_fails_data_check(data):
    """TC-18, FR-57: a negative price is caught and the file and field are named."""
    broken = copy.deepcopy(data)
    broken["costing"]["material_prices_per_m2"]["velvet"] = Decimal("-5")
    with pytest.raises(DataError) as error:
        validate_data(broken)
    assert "costing.json -> material_prices_per_m2.velvet" in str(error.value)


def test_tc20_missing_material_price_blocks_quote(data):
    """TC-20, FR-65: a missing price is never treated as zero; the quote is blocked."""
    broken = copy.deepcopy(data)
    del broken["costing"]["material_prices_per_m2"]["velvet"]
    result = quote(make_order(), broken)
    assert result["ok"] is False
    blocked = rule(result, "FR-65", "block")
    assert blocked and "Velvet" in blocked["message"]
