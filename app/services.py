"""Business rules (PropertyService and FileStorageService in Java)."""
import os
import uuid

from flask import current_app
from werkzeug.utils import secure_filename

from .errors import ApiError
from .repositories import PropertyRepository

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}


class FileStorageService:
    @staticmethod
    def store_file(file):
        name = secure_filename(file.filename or "")
        if "." not in name or name.rsplit(".", 1)[-1].lower() not in ALLOWED_EXTENSIONS:
            raise ApiError(400, "Only PNG, JPG, GIF or WEBP images are allowed.")
        stored = f"{uuid.uuid4()}_{name}"  # UUID prefix prevents name collisions
        file.save(os.path.join(current_app.config["UPLOAD_DIR"], stored))
        return "/api/properties/images/" + stored


class PropertyService:
    @staticmethod
    def get_by_id(property_id, viewer_id=0):
        row = PropertyRepository.find_by_id(viewer_id, property_id)
        if row is None:
            raise ApiError(404, f"Property not found with id: {property_id}")
        return row

    @staticmethod
    def view(property_id, viewer):
        """Open a listing page: counts a view unless the owner is looking."""
        viewer_id = viewer["id"] if viewer else 0
        row = PropertyService.get_by_id(property_id, viewer_id)
        if row["user_id"] != viewer_id:
            PropertyRepository.add_view(property_id)
            row = PropertyService.get_by_id(property_id, viewer_id)
        return row

    @staticmethod
    def _owned(property_id, user):
        row = PropertyService.get_by_id(property_id, user["id"])
        if row["user_id"] != user["id"]:
            raise ApiError(403, "You are not authorized to change this property.")
        return row

    @staticmethod
    def create(user, fields, image_url):
        new_id = PropertyRepository.insert(user["id"], fields, image_url)
        return PropertyService.get_by_id(new_id, user["id"])

    @staticmethod
    def update(property_id, user, fields, image_url):
        existing = PropertyService._owned(property_id, user)
        PropertyRepository.update(property_id, fields, image_url or existing["image_url"])  # keep old photo
        return PropertyService.get_by_id(property_id, user["id"])

    @staticmethod
    def set_status(property_id, user, status):
        PropertyService._owned(property_id, user)
        PropertyRepository.set_status(property_id, status)
        return PropertyService.get_by_id(property_id, user["id"])

    @staticmethod
    def similar(property_id, viewer_id):
        return PropertyRepository.similar(viewer_id, PropertyService.get_by_id(property_id, viewer_id))

    @staticmethod
    def delete(property_id, user):
        PropertyService._owned(property_id, user)
        PropertyRepository.delete(property_id)
