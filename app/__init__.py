"""House Hunt API (Python/Flask port of the Spring Boot project)."""
import os

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

from . import db
from .auth_controller import bp as auth_bp
from .engagement_controller import bp as engagement_bp
from .docs import bp as docs_bp
from .errors import ApiError
from .property_controller import bp as property_bp


def create_app(config=None):
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-only-change-me"),
        DATABASE=os.environ.get("DATABASE_PATH", os.path.join(app.instance_path, "house_hunt.db")),
        UPLOAD_DIR=os.path.abspath(os.environ.get("UPLOAD_DIR", "uploads")),
        CORS_ORIGINS=os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(","),
        MAX_CONTENT_LENGTH=5 * 1024 * 1024,  # same 5MB limit as application.properties
        JWT_HOURS=24,
        LOGIN_MAX_FAILURES=5,
    )
    if config:
        app.config.update(config)
    os.makedirs(os.path.dirname(os.path.abspath(app.config["DATABASE"])), exist_ok=True)
    os.makedirs(app.config["UPLOAD_DIR"], exist_ok=True)

    db.init_app(app)
    app.register_blueprint(auth_bp)
    app.register_blueprint(property_bp)
    app.register_blueprint(engagement_bp)
    app.register_blueprint(docs_bp)

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.after_request
    def cors(response):  # equivalent of CorsConfig.java
        origin = request.headers.get("Origin")
        if origin and origin in app.config["CORS_ORIGINS"]:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Credentials"] = "true"
            response.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
            response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
            response.headers["Vary"] = "Origin"
        return response

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault("Content-Security-Policy",
                                    "default-src 'self'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'")
        return response

    @app.get("/api/health")
    def health():
        return jsonify(status="ok")

    @app.cli.command("seed-demo")
    def seed_demo_command():
        """Load demo users and listings (demo_seller / demo_buyer, password demo1234)."""
        from .seed import seed_demo
        print(seed_demo())

    @app.errorhandler(ApiError)
    def api_error(err):
        return jsonify(error=err.message), err.status

    @app.errorhandler(HTTPException)
    def http_error(err):
        if request.path.startswith("/api/"):
            msg = "Image is larger than 5MB." if err.code == 413 else err.name
            return jsonify(error=msg), err.code
        return err

    return app
