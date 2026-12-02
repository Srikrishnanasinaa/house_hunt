"""Row -> JSON."""


def property_json(r):
    owner = {"id": r["owner_id"], "username": r["owner_username"]} if r["owner_id"] else None
    return {
        "id": r["id"], "title": r["title"], "description": r["description"], "price": r["price"],
        "location": r["location"], "imageUrl": r["image_url"], "bedrooms": r["bedrooms"],
        "bathrooms": r["bathrooms"], "areaSqft": r["area_sqft"], "propertyType": r["property_type"],
        "listingType": r["listing_type"], "views": r["views"], "status": r["status"], "createdAt": r["created_at"],
        "favorited": bool(r["favorited"]), "favoriteCount": r["favorite_count"],
        "isOwner": bool(r["is_owner"]), "user": owner,
    }
