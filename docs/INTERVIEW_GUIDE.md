# Interview and resume guide for House Hunt

## Be upfront about the origin
Say it like this: "I started from a friend's Java Spring Boot project. I ported the backend to Python and Flask, found and fixed several bugs, and then added features of my own: filters, favourites, messaging, a dashboard, an EMI calculator, and tests."
This is a strength, because it shows you can read unfamiliar code, compare two stacks and improve them. Also ask your friend's permission and credit him in the README.

## Resume bullets (pick 3 or 4)
- Built **House Hunt**, a full stack property marketplace in Python (Flask, SQLite, JavaScript) with JWT authentication, photo uploads, search filters, pagination, favourites and seller messaging.
- Ported a Java Spring Boot backend to Flask, preserving its controller-service-repository layers while fixing security bugs (password hashes exposed in API responses, missing ownership checks).
- Designed a REST API with 19 endpoints, auto-checked API documentation, login lockout, security headers and parameterised SQL.
- Wrote 19 automated tests (including a database-migration test), containerised the app with Docker and added a GitHub Actions CI pipeline.

## 60-second pitch
"House Hunt is a property listing site. Sellers post homes with photos, buyers filter by city, price and bedrooms, save favourites and message the seller. I built the backend in Flask with three layers: controllers handle HTTP, services hold the rules like 'only the owner can edit', and repositories hold the SQL. Login uses JWT tokens with hashed passwords. I wrote 19 tests, and the app runs in Docker with CI on GitHub."

## Questions you may get, with short answers
1. **Why Flask?** It is small and explicit, so I could show each layer clearly. For a bigger team I would consider FastAPI or Django.
2. **How does login work?** The password is hashed when you register. On login the hash is checked and the server returns a JWT with the username and an expiry. The browser sends it in the Authorization header on every request.
3. **How are passwords stored?** Only as salted hashes (Werkzeug), never as plain text.
4. **How do you stop SQL injection?** Every query uses `?` placeholders. The search text is also escaped so `%` and `_` are treated literally.
5. **How do you stop one user editing another's listing?** The service layer compares the listing's owner with the logged-in user and returns 403. Tests cover it.
6. **What is pagination and why use it?** The API returns 9 results per page using `LIMIT` and `OFFSET` plus a total count, so large lists stay fast.
7. **How did you upgrade the database without losing data?** On startup, `migrate()` checks existing columns and adds missing ones with `ALTER TABLE`. A test builds an old database and checks it upgrades.
8. **What bugs did you find in the Java version?** It returned password hashes inside listing JSON, erased the photo when editing without a new one, and crashed on `/my-properties` when logged out.
9. **How do you prevent brute-force logins?** After 5 failures for a username and IP, login returns 429 for 5 minutes. The limit is in memory, so for several servers I would use Redis.
10. **How are uploads kept safe?** Only image extensions are allowed, file names are cleaned and prefixed with a random UUID, and size is capped at 5 MB.
11. **What would you improve next?** PostgreSQL with SQLAlchemy migrations, S3 for photos, full-text search, email notifications, and multiple photos per listing.
12. **Hardest part?** Pick a real one, for example: keeping the SQL placeholders in the right order for the combined filter query, or making the database upgrade safe for old data.

## Upload to GitHub (VS Code terminal, inside the project folder)
```
git init
git add .
git commit -m "Initial commit: Flask port of House Hunt"
```
Create an empty repository on github.com named `house-hunt` (no README), then run the two lines GitHub shows:
```
git remote add origin https://github.com/YOUR-USERNAME/house-hunt.git
git push -u origin main
```
Tips: add screenshots to the README, make a few small commits over several days, pin the repository on your profile, and replace `YOUR-USERNAME` in the README badge.

## Demo script (2 minutes)
1. Run `flask --app wsgi seed-demo`, then start the app.
2. Browse, filter by Hyderabad and 2+ bedrooms, sort by price.
3. Open a listing: show the EMI calculator and similar listings.
4. Log in as `demo_buyer`, save a listing and send a message.
5. Log in as `demo_seller`: show Messages, the dashboard tiles, and "Mark as sold".
6. Open `/api/docs` and run `python -m pytest -q`.
