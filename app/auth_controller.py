import time

from flask import Blueprint, current_app, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

from .errors import ApiError
from .repositories import UserRepository
from .security import generate_token

bp = Blueprint("auth", __name__, url_prefix="/api/auth")

LOCKOUT_SECONDS = 300
FAILURES = {}  # (ip, username) -> failure timestamps. In memory, so per process; use Redis in production.


def _body():
    return request.get_json(silent=True) or {}


def _recent_failures(key):
    now = time.time()
    FAILURES[key] = [t for t in FAILURES.get(key, []) if now - t < LOCKOUT_SECONDS]
    return FAILURES[key]


@bp.post("/register")
def register():
    data = _body()
    username, email, password = (str(data.get(k) or "").strip() for k in ("username", "email", "password"))
    if UserRepository.exists_by_username(username):
        return "Error: Username is already taken!", 400
    if not username or len(password) < 6:
        raise ApiError(400, "Username is required and password needs at least 6 characters.")
    if UserRepository.exists_by_email(email):
        return "Error: Email is already in use!", 400
    UserRepository.save(username, email, generate_password_hash(password))
    return "User registered successfully!"


@bp.post("/login")
def login():
    data = _body()
    username = str(data.get("username") or "")
    key = (request.remote_addr, username.lower())
    if len(_recent_failures(key)) >= current_app.config["LOGIN_MAX_FAILURES"]:
        raise ApiError(429, "Too many failed attempts. Please try again in a few minutes.")
    user = UserRepository.find_by_username(username)
    if not user or not check_password_hash(user["password"], str(data.get("password") or "")):
        FAILURES[key].append(time.time())
        raise ApiError(401, "Invalid username or password.")
    FAILURES.pop(key, None)
    return jsonify(token=generate_token(user["username"]))
