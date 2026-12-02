"""Data access layer (UserRepository, PropertyRepository, ...)."""
from .db import get_db

# Every property query starts with two placeholders: viewer id (favorited) and viewer id (is_owner).
PROPERTY_SELECT = (
    "SELECT p.*, u.id AS owner_id, u.username AS owner_username, "
    "EXISTS(SELECT 1 FROM favorites f WHERE f.property_id = p.id AND f.user_id = ?) AS favorited, "
    "(SELECT COUNT(*) FROM favorites f2 WHERE f2.property_id = p.id) AS favorite_count, "
    "(p.user_id = ?) AS is_owner "
    "FROM properties p LEFT JOIN users u ON u.id = p.user_id")

SORTS = {"newest": "p.id DESC", "price_asc": "p.price ASC, p.id DESC", "price_desc": "p.price DESC, p.id DESC"}
FIELDS = ["title", "description", "price", "location", "bedrooms", "bathrooms", "area_sqft",
          "property_type", "listing_type"]


def _like(text):
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


class UserRepository:
    @staticmethod
    def find_by_username(username):
        return get_db().execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()

    @staticmethod
    def exists_by_username(username):
        return UserRepository.find_by_username(username) is not None

    @staticmethod
    def exists_by_email(email):
        return bool(email) and get_db().execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone() is not None

    @staticmethod
    def save(username, email, password_hash):
        db = get_db()
        cur = db.execute("INSERT INTO users(username, email, password) VALUES (?,?,?)", (username, email, password_hash))
        db.commit()
        return cur.lastrowid


class PropertyRepository:
    @staticmethod
    def find_by_id(viewer_id, property_id):
        return get_db().execute(PROPERTY_SELECT + " WHERE p.id = ?", (viewer_id, viewer_id, property_id)).fetchone()

    @staticmethod
    def find_by_user(viewer_id, user_id):
        return get_db().execute(PROPERTY_SELECT + " WHERE p.user_id = ? ORDER BY p.id DESC",
                                (viewer_id, viewer_id, user_id)).fetchall()

    @staticmethod
    def find_favorites(user_id):
        return get_db().execute(
            PROPERTY_SELECT + " WHERE p.id IN (SELECT property_id FROM favorites WHERE user_id = ?) ORDER BY p.id DESC",
            (user_id, user_id, user_id)).fetchall()

    @staticmethod
    def search(viewer_id, filters, sort="newest", page=1, per_page=9):
        where, args = [], []
        if filters.get("location"):
            where.append("p.location LIKE ? ESCAPE '\\'")
            args.append(_like(filters["location"]))
        if filters.get("min_price") is not None:
            where.append("p.price >= ?")
            args.append(filters["min_price"])
        if filters.get("max_price") is not None:
            where.append("p.price <= ?")
            args.append(filters["max_price"])
        if filters.get("min_bedrooms") is not None:
            where.append("p.bedrooms >= ?")
            args.append(filters["min_bedrooms"])
        if filters.get("property_type"):
            where.append("p.property_type = ?")
            args.append(filters["property_type"])
        if filters.get("listing_type"):
            where.append("p.listing_type = ?")
            args.append(filters["listing_type"])
        if filters.get("status"):
            where.append("p.status = ?")
            args.append(filters["status"])
        clause = (" WHERE " + " AND ".join(where)) if where else ""
        db = get_db()
        total = db.execute("SELECT COUNT(*) FROM properties p" + clause, args).fetchone()[0]
        rows = db.execute(PROPERTY_SELECT + clause + f" ORDER BY {SORTS.get(sort, SORTS['newest'])} LIMIT ? OFFSET ?",
                          [viewer_id, viewer_id] + args + [per_page, (page - 1) * per_page]).fetchall()
        return rows, total

    @staticmethod
    def insert(user_id, fields, image_url):
        db = get_db()
        cols = ", ".join(FIELDS)
        cur = db.execute(
            f"INSERT INTO properties({cols}, image_url, user_id, created_at) VALUES ({', '.join('?' * len(FIELDS))}, ?, ?, datetime('now'))",
            [fields[f] for f in FIELDS] + [image_url, user_id])
        db.commit()
        return cur.lastrowid

    @staticmethod
    def update(property_id, fields, image_url):
        db = get_db()
        sets = ", ".join(f"{f} = ?" for f in FIELDS)
        db.execute(f"UPDATE properties SET {sets}, image_url = ? WHERE id = ?",
                   [fields[f] for f in FIELDS] + [image_url, property_id])
        db.commit()

    @staticmethod
    def set_status(property_id, status):
        db = get_db()
        db.execute("UPDATE properties SET status = ? WHERE id = ?", (status, property_id))
        db.commit()

    @staticmethod
    def similar(viewer_id, row, limit=3):
        """Available listings of the same kind, in the same city or of the same type, nearest price first."""
        return get_db().execute(
            PROPERTY_SELECT + " WHERE p.id != ? AND p.status = 'available' AND p.listing_type = ? "
            "AND (p.property_type = ? OR LOWER(p.location) = LOWER(?)) ORDER BY ABS(p.price - ?) LIMIT ?",
            (viewer_id, viewer_id, row["id"], row["listing_type"], row["property_type"], row["location"],
             row["price"], limit)).fetchall()

    @staticmethod
    def add_view(property_id):
        db = get_db()
        db.execute("UPDATE properties SET views = views + 1 WHERE id = ?", (property_id,))
        db.commit()

    @staticmethod
    def delete(property_id):
        db = get_db()
        db.execute("DELETE FROM properties WHERE id = ?", (property_id,))
        db.commit()


class FavoriteRepository:
    @staticmethod
    def add(user_id, property_id):
        db = get_db()
        db.execute("INSERT OR IGNORE INTO favorites(user_id, property_id) VALUES (?,?)", (user_id, property_id))
        db.commit()

    @staticmethod
    def remove(user_id, property_id):
        db = get_db()
        db.execute("DELETE FROM favorites WHERE user_id = ? AND property_id = ?", (user_id, property_id))
        db.commit()


class InquiryRepository:
    @staticmethod
    def insert(property_id, sender_id, message):
        db = get_db()
        db.execute("INSERT INTO inquiries(property_id, sender_id, message) VALUES (?,?,?)",
                   (property_id, sender_id, message))
        db.commit()

    @staticmethod
    def received_by(owner_id):
        return get_db().execute(
            "SELECT i.id, i.message, i.created_at, p.id AS property_id, p.title, "
            "u.username AS sender_username, u.email AS sender_email "
            "FROM inquiries i JOIN properties p ON p.id = i.property_id JOIN users u ON u.id = i.sender_id "
            "WHERE p.user_id = ? ORDER BY i.id DESC", (owner_id,)).fetchall()

    @staticmethod
    def dashboard(owner_id):
        return get_db().execute(
            "SELECT (SELECT COUNT(*) FROM properties WHERE user_id = :u) AS listings, "
            "(SELECT COALESCE(SUM(views), 0) FROM properties WHERE user_id = :u) AS views, "
            "(SELECT COUNT(*) FROM favorites f JOIN properties p ON p.id = f.property_id WHERE p.user_id = :u) AS saves, "
            "(SELECT COUNT(*) FROM inquiries i JOIN properties p ON p.id = i.property_id WHERE p.user_id = :u) AS messages",
            {"u": owner_id}).fetchone()
