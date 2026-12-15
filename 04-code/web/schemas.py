"""Pydantic request and response schemas for the FastAPI layer.

Layer 2 (the web server): the 'order shape check' box in the technical architecture.

These describe the shape of the JSON only, so FastAPI can document the API
at /docs. They hold no business rules: every field is optional and loosely
typed, so a half-filled form still reaches the rules engine, which gives the
field-specific messages (FR-16). The server stays authoritative.
"""

from typing import Any, Optional, Union

from pydantic import BaseModel, ConfigDict, Field


# Hard size limits. They only stop oversized requests sent straight to the API.
# The rules engine has the real, smaller limits and gives the friendly messages.
def _text():
    return Field(default="", max_length=1000)


class CustomerIn(BaseModel):
    """FR-01: customer details. Only the name is required, and the rules engine checks that."""
    name: str = _text()
    company: str = _text()
    email: str = _text()
    phone: str = _text()
    customer_ref: str = _text()
    job_ref: str = _text()


class LineIn(BaseModel):
    """FR-02, FR-03, FR-06: one material line with its colours and edge treatment."""
    material_id: Optional[str] = None
    colours: list[str] = Field(default_factory=list, max_length=100)
    edge: Optional[str] = None


class OrderIn(BaseModel):
    """The order the screen sends to /api/v1/validations and /api/v1/quotes."""
    model_config = ConfigDict(json_schema_extra={"example": {
        "customer": {"name": "Alex Taylor", "company": "Example Interiors Ltd", "email": "", "phone": "",
                     "customer_ref": "", "job_ref": "JOB-001"},
        "lines": [{"material_id": "velvet", "colours": ["VEL-01", "VEL-02"], "edge": "overlocked"}],
        "swatch_size": "medium", "cover": "printed", "books": 10,
        "destination": "uk", "service": "uk_express", "required_date": "2027-03-01",
        "notes": "", "manual_review": False,
    }})

    customer: CustomerIn = Field(default_factory=CustomerIn)
    lines: list[LineIn] = Field(default_factory=list, max_length=20)
    swatch_size: Optional[str] = None
    cover: Optional[str] = None
    # Kept loose on purpose: "2.5" or "" must reach the rules engine for its FR-09 message.
    books: Union[int, float, str, None] = None
    destination: Optional[str] = None
    service: Optional[str] = None
    required_date: Optional[str] = None  # ISO date; the rules engine parses and checks it (FR-10)
    notes: Optional[str] = Field(default="", max_length=5000)
    manual_review: bool = False


class _Open(BaseModel):
    """Responses keep every field the engine returns; the schema documents the main ones."""
    model_config = ConfigDict(extra="allow")


class RuleResult(_Open):
    """FR-27: one structured rule result."""
    rule_id: str
    severity: str  # "block" or "warn"
    message: str
    suggested_fix: Optional[str] = None
    field: Optional[str] = None


class OptionsOut(_Open):
    """FR-15: every option list for the form, from the data stores."""
    versions: dict[str, Any]
    materials: list[dict[str, Any]]
    edge_treatments: dict[str, Any]
    swatch_sizes: dict[str, Any]
    covers: dict[str, Any]
    destinations: dict[str, Any]
    services: dict[str, Any]
    max_materials_per_book: int
    notes_max_characters: int


class ValidationOut(_Open):
    """FR-13, FR-27: live slot usage and rule results."""
    results: list[RuleResult]
    slots: Optional[dict[str, Any]] = None
    lead_time: Optional[dict[str, Any]] = None
    rush: bool = False
    blocked: bool


class QuoteOut(_Open):
    """FR-43 to FR-49: the quote, or ok=false with the blocking results.

    Money is returned as fixed-point decimal strings, e.g. "275.45" (FR-41).
    """
    ok: bool
    results: list[RuleResult]
    quote_id: Optional[str] = None
    issued: Optional[str] = None
    valid_until: Optional[str] = None
    data_versions: Optional[dict[str, Any]] = None  # FR-58
    order_fingerprint: Optional[str] = None  # FR-64
    slots: Optional[dict[str, Any]] = None
    rush: Optional[bool] = None
    delivery: Optional[dict[str, Any]] = None  # FR-46
    internal_costing: Optional[dict[str, Any]] = None  # FR-44: staff only
    customer_quote: Optional[dict[str, Any]] = None  # FR-49: no costs or margin
