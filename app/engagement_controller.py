"""Saved homes, messages to sellers, and the seller dashboard."""
from flask import Blueprint, g, jsonify, request

from .errors import ApiError
from .models import property_json
from .repositories import FavoriteRepository, InquiryRepository, PropertyRepository
from .security import login_required
from .services import PropertyService

bp = Blueprint("engagement", __name__, url_prefix="/api")


@bp.get("/favorites")
@login_required
def list_favorites():
    return jsonify([property_json(r) for r in PropertyRepository.find_favorites(g.user["id"])])


@bp.post("/favorites/<int:property_id>")
@login_required
def add_favorite(property_id):
    PropertyService.get_by_id(property_id)  # 404 if it does not exist
    FavoriteRepository.add(g.user["id"], property_id)
    return jsonify(favorited=True)


@bp.delete("/favorites/<int:property_id>")
@login_required
def remove_favorite(property_id):
    FavoriteRepository.remove(g.user["id"], property_id)
    return jsonify(favorited=False)


@bp.post("/properties/<int:property_id>/inquiries")
@login_required
def send_inquiry(property_id):
    listing = PropertyService.get_by_id(property_id, g.user["id"])
    if listing["user_id"] == g.user["id"]:
        raise ApiError(400, "You cannot send a message to your own listing.")
    if listing["status"] == "closed":
        raise ApiError(400, "This listing is no longer available.")
    message = str((request.get_json(silent=True) or {}).get("message") or "").strip()
    if not 5 <= len(message) <= 1000:
        raise ApiError(400, "Message must be between 5 and 1000 characters.")
    InquiryRepository.insert(property_id, g.user["id"], message)
    return jsonify(message="Your message was sent to the seller."), 201


@bp.get("/inquiries")
@login_required
def inbox():
    return jsonify([{"id": r["id"], "propertyId": r["property_id"], "propertyTitle": r["title"],
                     "message": r["message"], "createdAt": r["created_at"],
                     "from": {"username": r["sender_username"], "email": r["sender_email"]}}
                    for r in InquiryRepository.received_by(g.user["id"])])


@bp.get("/dashboard")
@login_required
def dashboard():
    return jsonify(dict(InquiryRepository.dashboard(g.user["id"])))
