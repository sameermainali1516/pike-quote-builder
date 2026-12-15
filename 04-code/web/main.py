"""REST API and web screen, built with FastAPI (FR-54).

Layer 2 (the web server) in the technical architecture.

This file holds no prices, rules or formulas. It loads the data once at
start-up, passes each request to engine/quote_service.py and returns JSON.

REST endpoints (version 1):
    GET  /api/v1/options      form options from the data files       200
    POST /api/v1/validations  check an order while it is being typed  200
    POST /api/v1/quotes       create a quote                          201, or 422 if a rule blocks it
    GET  /health              liveness check for the load balancer    200

Run from the 04-code folder:   python -m web.main
                          or:   uvicorn web.main:app --port 8001
API documentation is generated at /docs.
"""

import logging
import os
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

from fastapi import Depends, FastAPI, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from engine import quote_service
from engine.data_loader import load_data
from web.schemas import OptionsOut, OrderIn, QuoteOut, ValidationOut

WEB_DIR = Path(__file__).resolve().parent
DATA_DIR = WEB_DIR.parent / "data"
log = logging.getLogger("pike_quote_builder")


def create_app(data_dir=DATA_DIR):
    """Build the FastAPI app. Data is checked at start-up; bad data stops the app (FR-57)."""

    @asynccontextmanager
    async def lifespan(app):
        """Load and check the three data files once, before the first request."""
        app.state.data = load_data(data_dir)  # raises DataError naming the file and field
        yield

    app = FastAPI(title="Pike Quote Builder API", version="1.0",
                  description="Configure, price and quote for Pike Textiles sample books (Requirements v1.3).",
                  lifespan=lifespan)
    app.mount("/static", StaticFiles(directory=WEB_DIR / "static"), name="static")
    templates = Jinja2Templates(directory=WEB_DIR / "templates")

    def get_data(request: Request):
        """Hand the loaded data to each route. Routes keep nothing between requests (NFR-09)."""
        return request.app.state.data

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception):
        """NFR-17: a controlled message; details go to the server log, never to the browser."""
        log.exception("Unexpected error on %s", request.url.path)
        return JSONResponse(status_code=500, content={
            "ok": False, "results": [{"rule_id": "SYSTEM", "severity": "block",
                                      "message": "Something went wrong. Please try again.",
                                      "suggested_fix": None, "field": None}]})

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    def index(request: Request):
        """Serve the quote screen (Frame 1) with the print view (Frame 2) inside it."""
        # ?v=<last change time> makes the browser fetch app.js and style.css again after every edit.
        version = int(max(f.stat().st_mtime for f in (WEB_DIR / "static").iterdir()))
        return templates.TemplateResponse(request, "index.html", {"version": version},
                                          headers={"Cache-Control": "no-cache"})

    @app.get("/health", include_in_schema=False)
    def health():
        """Liveness check for containers and the load balancer (target design)."""
        return {"status": "ok"}

    @app.get("/api/v1/options", response_model=OptionsOut)
    def options(data=Depends(get_data)):
        """FR-15: every form option comes from the data stores."""
        return quote_service.get_options(data)

    @app.post("/api/v1/validations", response_model=ValidationOut)
    def validate(order: OrderIn, data=Depends(get_data)):
        """FR-13, FR-27: live slot usage and rule results while the designer edits."""
        checked = quote_service.validate(order.model_dump(), data, date.today())
        return quote_service.serialise({
            "results": checked["results"], "slots": checked["slots"],
            "lead_time": checked["lead_time"], "rush": checked["rush"], "blocked": checked["blocked"],
        })

    @app.post("/api/v1/quotes", response_model=QuoteOut, status_code=201,
              responses={422: {"model": QuoteOut, "description": "A business rule blocks the quote"}})
    def quote(order: OrderIn, response: Response, data=Depends(get_data)):
        """FR-43 to FR-49: create a quote (201), or return the blocking rules (422)."""
        body = quote_service.create_quote(order.model_dump(), data)
        if not body["ok"]:
            response.status_code = 422
        return body

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("web.main:app", host="0.0.0.0", port=int(os.environ.get("PORT", "8001")))
