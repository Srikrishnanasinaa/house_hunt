"""JWT utilities and auth helpers (JwtUtils + JwtAuthenticationFilter in Java)."""
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from flask import current_app, g, request

from .errors import ApiError
from .repositories import UserRepository


def generate_token(username):
    now = datetime.now(timezone.utc)
    claims = {"sub": username, "iat": now, "exp": now + timedelta(hours=current_app.config["JWT_HOURS"])}
    return jwt.encode(claims, current_app.config["SECRET_KEY"], algorithm="HS512")


def _user_from_header(strict):
    header = request.headers.get("Authorization", "")
    problem = None
    user = None
    if not header.startswith("Bearer "):
        problem = "Login required."
    else:
        try:
            claims = jwt.decode(header[7:], current_app.config["SECRET_KEY"], algorithms=["HS512"])
            user = UserRepository.find_by_username(claims.get("sub"))
            problem = None if user else "User not found."
        except jwt.PyJWTError:
            problem = "Invalid or expired token."
    if problem and strict:
        raise ApiError(401, problem)
    return user


def optional_user():
    """The logged-in user, or None. Used by public pages that show extra info to members."""
    return _user_from_header(strict=False)


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        g.user = _user_from_header(strict=True)
        return fn(*args, **kwargs)
    return wrapper
