import io
import os
import sqlite3
import tempfile
import unittest

from app import auth_controller, create_app

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


class Base(unittest.TestCase):
    def setUp(self):
        auth_controller.FAILURES.clear()
        self.tmp = tempfile.TemporaryDirectory()
        self.uploads = os.path.join(self.tmp.name, "uploads")
        self.db_path = os.path.join(self.tmp.name, "t.db")
        self.app = create_app({"DATABASE": self.db_path, "UPLOAD_DIR": self.uploads, "TESTING": True})
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmp.cleanup()

    def user(self, name="ravi"):
        self.client.post("/api/auth/register", json={"username": name, "email": name + "@x.com", "password": "secret1"})
        token = self.client.post("/api/auth/login", json={"username": name, "password": "secret1"}).get_json()["token"]
        return {"Authorization": "Bearer " + token}

    def add(self, h, title="2BHK Flat", price="4500000", location="Hyderabad", **extra):
        data = {"title": title, "description": "Nice", "price": price, "location": location, **extra}
        return self.client.post("/api/properties", headers=h, data=data, content_type="multipart/form-data")

    def titles(self, query="", headers=None):
        return [p["title"] for p in self.client.get("/api/properties" + query, headers=headers).get_json()["items"]]


class AuthTests(Base):
    def test_register_login_and_duplicates(self):
        self.user()
        dup = self.client.post("/api/auth/register", json={"username": "ravi", "email": "n@x.com", "password": "secret1"})
        self.assertEqual((dup.status_code, dup.get_data(as_text=True)), (400, "Error: Username is already taken!"))
        self.assertEqual(self.client.post("/api/auth/login", json={"username": "ravi", "password": "no"}).status_code, 401)

    def test_login_lockout_after_repeated_failures(self):
        self.user("lock_me")
        for _ in range(5):
            self.assertEqual(self.client.post("/api/auth/login", json={"username": "lock_me", "password": "bad"}).status_code, 401)
        locked = self.client.post("/api/auth/login", json={"username": "lock_me", "password": "secret1"})
        self.assertEqual(locked.status_code, 429)


class ListingTests(Base):
    def test_create_with_details_and_validation(self):
        self.assertEqual(self.add({}).status_code, 401)
        h = self.user()
        self.assertEqual(self.add(h, price="abc").status_code, 400)
        self.assertEqual(self.add(h, bedrooms="99").status_code, 400)
        self.assertEqual(self.add(h, property_type="castle").status_code, 400)
        body = self.add(h, bedrooms="3", bathrooms="2", area_sqft="1450", property_type="villa", listing_type="rent").get_json()
        self.assertEqual((body["bedrooms"], body["areaSqft"], body["propertyType"], body["listingType"]), (3, 1450, "villa", "rent"))
        self.assertTrue(body["isOwner"])
        self.assertNotIn("password", body["user"])

    def test_filters_sorting_and_pagination(self):
        h = self.user()
        self.add(h, "Cheap flat", "1000000", "Hyderabad", bedrooms="1", property_type="apartment")
        self.add(h, "Family house", "6000000", "Hyderabad", bedrooms="4", property_type="house")
        self.add(h, "Beach villa", "9000000", "Goa", bedrooms="5", property_type="villa", listing_type="rent")
        self.assertEqual(len(self.titles()), 3)
        self.assertEqual(self.titles("?location=hyd&sort=price_desc"), ["Family house", "Cheap flat"])
        self.assertEqual(self.titles("?minPrice=2000000&maxPrice=7000000"), ["Family house"])
        self.assertEqual(self.titles("?bedrooms=4&sort=price_asc"), ["Family house", "Beach villa"])
        self.assertEqual(self.titles("?type=villa"), ["Beach villa"])
        self.assertEqual(self.titles("?listing=rent"), ["Beach villa"])
        page = self.client.get("/api/properties?perPage=2&page=2").get_json()
        self.assertEqual((page["total"], page["pages"], len(page["items"])), (3, 2, 1))

    def test_percent_in_search_is_literal(self):
        h = self.user()
        self.add(h, "A", location="Hyderabad")
        self.assertEqual(self.titles("?location=%25"), [])

    def test_detail_counts_views_but_not_owner_views(self):
        owner, visitor = self.user("owner"), self.user("visitor")
        pid = self.add(owner).get_json()["id"]
        self.client.get(f"/api/properties/{pid}")
        self.client.get(f"/api/properties/{pid}", headers=visitor)
        self.client.get(f"/api/properties/{pid}", headers=owner)
        self.assertEqual(self.client.get("/api/properties/my-properties", headers=owner).get_json()[0]["views"], 2)
        self.assertEqual(self.client.get("/api/properties/9999").status_code, 404)

    def test_my_properties_requires_login(self):
        self.assertEqual(self.client.get("/api/properties/my-properties").status_code, 401)

    def test_image_upload_serve_and_keep_on_update(self):
        h = self.user()
        created = self.add(h, image=(io.BytesIO(PNG), "my house.png")).get_json()
        url = created["imageUrl"]
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        resp.close()
        upd = self.client.put(f"/api/properties/{created['id']}", headers=h, content_type="multipart/form-data",
                              data={"title": "New", "description": "d", "price": "1", "location": "X"}).get_json()
        self.assertEqual((upd["title"], upd["imageUrl"]), ("New", url))
        self.assertEqual(self.add(h, image=(io.BytesIO(b"x"), "evil.exe")).status_code, 400)

    def test_update_keeps_unsent_optional_fields(self):
        h = self.user()
        pid = self.add(h, bedrooms="3", property_type="house").get_json()["id"]
        upd = self.client.put(f"/api/properties/{pid}", headers=h, content_type="multipart/form-data",
                              data={"title": "T", "description": "d", "price": "5", "location": "Y"}).get_json()
        self.assertEqual((upd["bedrooms"], upd["propertyType"]), (3, "house"))

    def test_only_owner_can_update_or_delete(self):
        a, b = self.user("owner"), self.user("other")
        pid = self.add(a).get_json()["id"]
        form = {"title": "Hack", "description": "d", "price": "1", "location": "X"}
        self.assertEqual(self.client.put(f"/api/properties/{pid}", headers=b, data=form, content_type="multipart/form-data").status_code, 403)
        self.assertEqual(self.client.delete(f"/api/properties/{pid}", headers=b).status_code, 403)
        self.assertEqual(self.client.delete(f"/api/properties/{pid}", headers=a).status_code, 200)
        self.assertEqual(self.client.delete(f"/api/properties/{pid}", headers=a).status_code, 404)


class EngagementTests(Base):
    def test_favorites_flow(self):
        owner, fan = self.user("owner"), self.user("fan")
        pid = self.add(owner).get_json()["id"]
        self.assertEqual(self.client.post(f"/api/favorites/{pid}").status_code, 401)
        self.assertEqual(self.client.post("/api/favorites/999", headers=fan).status_code, 404)
        self.client.post(f"/api/favorites/{pid}", headers=fan)
        self.client.post(f"/api/favorites/{pid}", headers=fan)  # saving twice is harmless
        listed = self.client.get("/api/properties", headers=fan).get_json()["items"][0]
        self.assertEqual((listed["favorited"], listed["favoriteCount"]), (True, 1))
        self.assertFalse(self.client.get("/api/properties").get_json()["items"][0]["favorited"])
        self.assertEqual(len(self.client.get("/api/favorites", headers=fan).get_json()), 1)
        self.client.delete(f"/api/favorites/{pid}", headers=fan)
        self.assertEqual(self.client.get("/api/favorites", headers=fan).get_json(), [])

    def test_messaging_and_dashboard(self):
        owner, buyer = self.user("owner"), self.user("buyer")
        pid = self.add(owner).get_json()["id"]
        send = lambda h, text: self.client.post(f"/api/properties/{pid}/inquiries", headers=h, json={"message": text})
        self.assertEqual(send({}, "Is it available?").status_code, 401)
        self.assertEqual(send(buyer, "hi").status_code, 400)
        self.assertEqual(send(owner, "Talking to myself").status_code, 400)
        self.assertEqual(send(buyer, "Is it still available?").status_code, 201)
        inbox = self.client.get("/api/inquiries", headers=owner).get_json()
        self.assertEqual((len(inbox), inbox[0]["from"]["username"], inbox[0]["propertyTitle"]), (1, "buyer", "2BHK Flat"))
        self.assertEqual(self.client.get("/api/inquiries", headers=buyer).get_json(), [])
        self.client.post(f"/api/favorites/{pid}", headers=buyer)
        self.client.get(f"/api/properties/{pid}", headers=buyer)
        stats = self.client.get("/api/dashboard", headers=owner).get_json()
        self.assertEqual(stats, {"listings": 1, "views": 1, "saves": 1, "messages": 1})


class StatusAndSimilarTests(Base):
    def test_closed_listings_leave_search_and_block_messages(self):
        owner, buyer = self.user("owner"), self.user("buyer")
        pid = self.add(owner).get_json()["id"]
        self.add(owner, "Other flat")
        url = f"/api/properties/{pid}/status"
        self.assertEqual(self.client.patch(url, headers=buyer, json={"status": "closed"}).status_code, 403)
        self.assertEqual(self.client.patch(url, headers=owner, json={"status": "bogus"}).status_code, 400)
        self.assertEqual(self.client.patch(url, headers=owner, json={"status": "closed"}).get_json()["status"], "closed")
        self.assertEqual(self.titles(), ["Other flat"])
        self.assertEqual(len(self.client.get("/api/properties/my-properties", headers=owner).get_json()), 2)
        blocked = self.client.post(f"/api/properties/{pid}/inquiries", headers=buyer, json={"message": "Still free?"})
        self.assertEqual(blocked.status_code, 400)
        self.client.patch(url, headers=owner, json={"status": "available"})
        self.assertEqual(len(self.titles()), 2)

    def test_similar_listings(self):
        h = self.user()
        a = self.add(h, "Flat A", "1000000", "Pune", property_type="apartment").get_json()["id"]
        self.add(h, "Flat B", "1200000", "Goa", property_type="apartment")
        self.add(h, "Rental", "9000", "Pune", property_type="apartment", listing_type="rent")
        self.add(h, "Villa far away", "9000000", "Delhi", property_type="villa")
        names = [p["title"] for p in self.client.get(f"/api/properties/{a}/similar").get_json()]
        self.assertEqual(names, ["Flat B"])
        self.assertEqual(self.client.get("/api/properties/999/similar").status_code, 404)


class PlatformTests(Base):
    def test_security_headers_and_health(self):
        r = self.client.get("/api/health")
        self.assertEqual(r.get_json(), {"status": "ok"})
        self.assertEqual(r.headers["X-Content-Type-Options"], "nosniff")
        self.assertIn("default-src 'self'", r.headers["Content-Security-Policy"])

    def test_api_docs_list_every_route(self):
        from app.docs import ENDPOINTS
        documented = {(m, p) for m, p, _, _ in ENDPOINTS}
        real = {(m, rule.rule) for rule in self.app.url_map.iter_rules() if rule.rule.startswith("/api/")
                for m in rule.methods - {"HEAD", "OPTIONS"}}
        self.assertEqual(documented, real)
        page = self.client.get("/api/docs")
        self.assertEqual(page.status_code, 200)
        self.assertIn("/api/properties/{id}/similar", page.get_data(as_text=True))

    def test_seed_demo_command_is_repeatable(self):
        runner = self.app.test_cli_runner()
        first = runner.invoke(args=["seed-demo"])
        self.assertIn("Loaded 12 demo listings", first.output)
        self.assertIn("already loaded", runner.invoke(args=["seed-demo"]).output)
        self.assertEqual(self.client.get("/api/properties?perPage=50").get_json()["total"], 11)  # one demo listing is sold
        token = self.client.post("/api/auth/login", json={"username": "demo_seller", "password": "demo1234"}).get_json()["token"]
        mine = self.client.get("/api/properties/my-properties", headers={"Authorization": "Bearer " + token}).get_json()
        self.assertEqual(len(mine), 12)
        img = self.client.get(mine[0]["imageUrl"])
        self.assertEqual(img.status_code, 200)
        img.close()


class MigrationTests(unittest.TestCase):
    def test_old_database_is_upgraded_without_losing_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "old.db")
            old = sqlite3.connect(path)
            old.executescript("""
                CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, email TEXT, password TEXT NOT NULL);
                CREATE TABLE properties (id INTEGER PRIMARY KEY, title TEXT NOT NULL, description TEXT, price REAL NOT NULL,
                    location TEXT NOT NULL, image_url TEXT, user_id INTEGER REFERENCES users(id));
                INSERT INTO users VALUES (1, 'old', 'o@x.com', 'x');
                INSERT INTO properties(title, description, price, location, user_id) VALUES ('Old flat', 'd', 100, 'Pune', 1);""")
            old.commit()
            old.close()
            client = create_app({"DATABASE": path, "UPLOAD_DIR": os.path.join(tmp, "u"), "TESTING": True}).test_client()
            item = client.get("/api/properties").get_json()["items"][0]
            self.assertEqual((item["title"], item["propertyType"], item["listingType"], item["views"], item["status"]), ("Old flat", "apartment", "sale", 0, "available"))


class CorsTests(Base):
    def test_cors_header_for_react_dev_server(self):
        r = self.client.get("/api/properties", headers={"Origin": "http://localhost:5173"})
        self.assertEqual(r.headers["Access-Control-Allow-Origin"], "http://localhost:5173")


if __name__ == "__main__":
    unittest.main()
