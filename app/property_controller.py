import math

from flask import Blueprint, current_app, g, jsonify, request, send_from_directory

from .errors import ApiError
from .models import property_json
from .repositories import PropertyRepository, SORTS
from .security import login_required, optional_user
from .services import FileStorageService, PropertyService

bp = Blueprint("properties", __name__, url_prefix="/api/properties")

PROPERTY_TYPES = {"apartment", "house", "villa", "plot", "commercial"}
LISTING_TYPES = {"sale", "rent"}


def _whole_number(name, low, high, existing):
    raw = request.form.get(name)
    if raw is None:
        return existing
    raw = raw.strip()
    if raw == "":
        return None
    try:
        value = int(raw)
    except ValueError:
        raise ApiError(400, f"{name} must be a whole number.")
    if not low <= value <= high:
        raise ApiError(400, f"{name} must be between {low} and {high}.")
    return value


def _choice(name, allowed, existing):
    value = request.form.get(name, existing).strip().lower()
    if value not in allowed:
        raise ApiError(400, f"{name} must be one of: {', '.join(sorted(allowed))}.")
    return value


def _form_fields(existing=None):
    """Required: title, description, price, location. Optional fields fall back to the existing listing."""
    form = request.form
    missing = [k for k in ("title", "description", "price", "location") if k not in form]
    if missing:
        raise ApiError(400, "Missing field(s): " + ", ".join(missing))
    try:
        price = float(form["price"])
        if price < 0:
            raise ValueError
    except ValueError:
        raise ApiError(400, "Price must be a positive number.")
    title, location = form["title"].strip(), form["location"].strip()
    if not title or not location:
        raise ApiError(400, "Title and location are required.")
    old = existing or {}
    return {
        "title": title, "description": form["description"].strip(), "price": price, "location": location,
        "bedrooms": _whole_number("bedrooms", 0, 20, old.get("bedrooms")),
        "bathrooms": _whole_number("bathrooms", 0, 20, old.get("bathrooms")),
        "area_sqft": _whole_number("area_sqft", 1, 1_000_000, old.get("area_sqft")),
        "property_type": _choice("property_type", PROPERTY_TYPES, old.get("property_type", "apartment")),
        "listing_type": _choice("listing_type", LISTING_TYPES, old.get("listing_type", "sale")),
    }


def _store_image():
    image = request.files.get("image")
    return FileStorageService.store_file(image) if image and image.filename else None


@bp.get("", strict_slashes=False)
def list_properties():
    viewer = optional_user()
    a = request.args
    filters = {"location": (a.get("location") or "").strip() or None, "min_price": a.get("minPrice", type=float),
               "max_price": a.get("maxPrice", type=float), "min_bedrooms": a.get("bedrooms", type=int),
               "property_type": a.get("type") or None, "listing_type": a.get("listing") or None, "status": "available"}
    sort = a.get("sort", "newest") if a.get("sort") in SORTS else "newest"
    page = max(a.get("page", 1, type=int), 1)
    per_page = min(max(a.get("perPage", 9, type=int), 1), 50)
    rows, total = PropertyRepository.search(viewer["id"] if viewer else 0, filters, sort, page, per_page)
    return jsonify(items=[property_json(r) for r in rows], page=page, perPage=per_page, total=total,
                   pages=max(1, math.ceil(total / per_page)))


@bp.get("/my-properties")
@login_required
def my_properties():
    return jsonify([property_json(r) for r in PropertyRepository.find_by_user(g.user["id"], g.user["id"])])


@bp.get("/<int:property_id>")
def property_detail(property_id):
    return jsonify(property_json(PropertyService.view(property_id, optional_user())))


@bp.get("/images/<path:filename>")
def image(filename):
    return send_from_directory(current_app.config["UPLOAD_DIR"], filename)


@bp.post("", strict_slashes=False)
@login_required
def create_property():
    return jsonify(property_json(PropertyService.create(g.user, _form_fields(), _store_image())))


@bp.put("/<int:property_id>")
@login_required
def update_property(property_id):
    existing = dict(PropertyService._owned(property_id, g.user))
    fields = _form_fields(existing)
    return jsonify(property_json(PropertyService.update(property_id, g.user, fields, _store_image())))


@bp.patch("/<int:property_id>/status")
@login_required
def set_status(property_id):
    status = str((request.get_json(silent=True) or {}).get("status") or "")
    if status not in ("available", "closed"):
        raise ApiError(400, "status must be 'available' or 'closed'.")
    return jsonify(property_json(PropertyService.set_status(property_id, g.user, status)))


@bp.get("/<int:property_id>/similar")
def similar(property_id):
    viewer = optional_user()
    rows = PropertyService.similar(property_id, viewer["id"] if viewer else 0)
    return jsonify([property_json(r) for r in rows])


@bp.delete("/<int:property_id>")
@login_required
def delete_property(property_id):
    PropertyService.delete(property_id, g.user)
    return "Property deleted successfully"
