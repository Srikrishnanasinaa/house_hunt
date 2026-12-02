"""Demo data so the project looks alive straight away: `flask --app wsgi seed-demo`."""
import os

from flask import current_app
from werkzeug.security import generate_password_hash

from .db import get_db
from .repositories import FavoriteRepository, InquiryRepository, PropertyRepository, UserRepository

PASSWORD = "demo1234"
PALETTES = [("#cfe8e1", "#1f7a5c"), ("#f6e3c8", "#c97a1a"), ("#d8e3f5", "#35588f"),
            ("#f1d9d9", "#a64242"), ("#e4dcf0", "#6a4c93"), ("#dcebd2", "#4f7a28")]

# title, description, price (rent = per month), location, bedrooms, bathrooms, area, type, for
LISTINGS = [
    ("2BHK Apartment near Metro", "Bright flat with balcony, covered parking and 24x7 water.", 5200000, "Hyderabad", 2, 2, 1050, "apartment", "sale"),
    ("Modern 3BHK Villa with Garden", "Gated community villa with a private garden and solar water heating.", 18500000, "Bangalore", 3, 3, 2400, "villa", "sale"),
    ("Cozy Furnished Studio", "Fully furnished studio, five minutes from the IT park.", 18000, "Hyderabad", 0, 1, 420, "apartment", "rent"),
    ("Sea-Facing 3BHK Flat", "Top-floor flat with sea view and clubhouse access.", 32000000, "Mumbai", 3, 3, 1650, "apartment", "sale"),
    ("Family House with Courtyard", "Traditional house with a large courtyard in a quiet neighbourhood.", 9800000, "Chennai", 4, 3, 2100, "house", "sale"),
    ("East-Facing Residential Plot", "Approved layout plot close to the highway.", 3600000, "Pune", None, None, 1800, "plot", "sale"),
    ("Beach Cottage near Calangute", "Two-bedroom cottage, 300 metres from the beach.", 45000, "Goa", 2, 2, 980, "house", "rent"),
    ("Office Space in Business District", "Open-plan office for 20 people with power backup.", 85000, "Bangalore", 0, 2, 1500, "commercial", "rent"),
    ("Budget 1BHK for Rent", "Well-connected 1BHK, ideal for students and freshers.", 12500, "Pune", 1, 1, 560, "apartment", "rent"),
    ("Luxury Duplex Penthouse", "Duplex penthouse with a private terrace and plunge pool.", 42000000, "Mumbai", 4, 4, 3600, "apartment", "sale"),
    ("Lake-View Villa", "Villa overlooking the lake, ready to move in.", 24500000, "Hyderabad", 4, 4, 3100, "villa", "sale"),
    ("Compact 2BHK Flat", "Vastu-compliant flat in a new building with lift and gym.", 6400000, "Chennai", 2, 2, 980, "apartment", "sale"),
]


def _svg(i):
    sky, wall = PALETTES[i % len(PALETTES)]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 240"><rect width="400" height="240" fill="{sky}"/>'
            f'<rect y="190" width="400" height="50" fill="#9bb89a"/><rect x="110" y="100" width="180" height="95" fill="{wall}"/>'
            '<polygon points="95,102 200,40 305,102" fill="#40403f"/><rect x="185" y="140" width="30" height="55" fill="#fff"/>'
            '<rect x="128" y="120" width="34" height="30" fill="#fff"/><rect x="238" y="120" width="34" height="30" fill="#fff"/></svg>')


def seed_demo():
    if UserRepository.exists_by_username("demo_seller"):
        return f"Demo data is already loaded. Log in as demo_seller or demo_buyer (password {PASSWORD})."
    pw = generate_password_hash(PASSWORD)
    seller = UserRepository.save("demo_seller", "seller@example.com", pw)
    buyer = UserRepository.save("demo_buyer", "buyer@example.com", pw)
    ids = []
    for i, (title, desc, price, loc, beds, baths, area, ptype, ltype) in enumerate(LISTINGS):
        name = f"demo_{i + 1}.svg"
        with open(os.path.join(current_app.config["UPLOAD_DIR"], name), "w", encoding="utf-8") as f:
            f.write(_svg(i))
        fields = {"title": title, "description": desc, "price": price, "location": loc, "bedrooms": beds,
                  "bathrooms": baths, "area_sqft": area, "property_type": ptype, "listing_type": ltype}
        ids.append(PropertyRepository.insert(seller, fields, "/api/properties/images/" + name))
    db = get_db()
    for i, pid in enumerate(ids):
        db.execute("UPDATE properties SET views = ? WHERE id = ?", (18 + i * 7, pid))
    db.commit()
    PropertyRepository.set_status(ids[4], "closed")
    for pid in (ids[0], ids[1], ids[3]):
        FavoriteRepository.add(buyer, pid)
    InquiryRepository.insert(ids[0], buyer, "Hi, is the flat still available for a visit this weekend?")
    return f"Loaded {len(LISTINGS)} demo listings. Log in as demo_seller or demo_buyer (password {PASSWORD})."
