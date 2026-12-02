"""Human-readable API docs at /api/docs. tests/test_api.py checks this list matches the real routes."""
import re
from html import escape

from flask import Blueprint, Response

bp = Blueprint("docs", __name__)

ENDPOINTS = [
    ("POST", "/api/auth/register", "no", "Create an account (username, email, password)."),
    ("POST", "/api/auth/login", "no", "Log in and receive a JWT. Locked for 5 minutes after 5 failures."),
    ("GET", "/api/properties", "optional", "Search: location, minPrice, maxPrice, bedrooms, type, listing, sort, page, perPage."),
    ("POST", "/api/properties", "yes", "Create a listing (multipart form with optional photo)."),
    ("GET", "/api/properties/my-properties", "yes", "Your own listings, including sold or rented ones."),
    ("GET", "/api/properties/<int:property_id>", "optional", "Listing details. Counts a view unless you own it."),
    ("PUT", "/api/properties/<int:property_id>", "owner", "Update a listing. The old photo is kept if no new one is sent."),
    ("DELETE", "/api/properties/<int:property_id>", "owner", "Delete a listing."),
    ("PATCH", "/api/properties/<int:property_id>/status", "owner", "Mark as available or closed (sold or rented)."),
    ("GET", "/api/properties/<int:property_id>/similar", "optional", "Up to 3 similar available listings."),
    ("GET", "/api/properties/images/<path:filename>", "no", "Serve an uploaded photo."),
    ("POST", "/api/properties/<int:property_id>/inquiries", "yes", "Send a message to the seller."),
    ("GET", "/api/favorites", "yes", "Your saved listings."),
    ("POST", "/api/favorites/<int:property_id>", "yes", "Save a listing."),
    ("DELETE", "/api/favorites/<int:property_id>", "yes", "Remove a saved listing."),
    ("GET", "/api/inquiries", "yes", "Messages sent to your listings."),
    ("GET", "/api/dashboard", "yes", "Your totals: listings, views, saves, messages."),
    ("GET", "/api/health", "no", "Health check for deployment platforms."),
    ("GET", "/api/docs", "no", "This page."),
]


def pretty(rule):
    return re.sub(r"<path:\w+>", "{file}", re.sub(r"<int:\w+>", "{id}", rule))


@bp.get("/api/docs")
def docs():
    rows = "".join(f"<tr><td>{m}</td><td><code>{escape(pretty(p))}</code></td><td>{a}</td><td>{escape(d)}</td></tr>"
                   for m, p, a, d in ENDPOINTS)
    page = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            '<title>House Hunt API</title><link rel="stylesheet" href="/static/app.css"></head><body>'
            '<header><h1>House Hunt API</h1></header><main><div class="card"><p>Authenticated routes need the header '
            '<code>Authorization: Bearer &lt;token&gt;</code>.</p><table><thead><tr><th>Method</th><th>Path</th><th>Auth</th>'
            f'<th>Description</th></tr></thead><tbody>{rows}</tbody></table></div></main></body></html>')
    return Response(page, mimetype="text/html")
