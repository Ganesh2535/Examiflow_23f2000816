"""Flask application factory: creates the app, the database tables and the single admin."""

import os
from flask import Flask, render_template, send_from_directory
from config import Config
from extensions import db, cache
from utils import ApiError, err


def create_app(config_class=Config):
    here = os.path.dirname(os.path.abspath(__file__))
    frontend = os.path.join(here, "..", "frontend")
    app = Flask(
        __name__,
        template_folder=os.path.join(frontend, "templates"),
        static_folder=os.path.join(frontend, "static"),
    )
    src_dir = os.path.join(frontend, "src")
    app.config.from_object(config_class)
    for d in ("EXPORT_DIR", "REPORT_DIR", "OUTBOX_DIR"):
        os.makedirs(app.config[d], exist_ok=True)
    os.makedirs(os.path.join(os.path.dirname(os.path.abspath(__file__)), "instance"), exist_ok=True)

    db.init_app(app)
    cache.init_app(app)

    from routes import auth, common, admin, examiner, student

    for m in (auth, common, admin, examiner, student):
        app.register_blueprint(m.bp)

    @app.errorhandler(ApiError)
    def _api_error(e):
        db.session.rollback()
        return err(e.message, e.code)

    @app.errorhandler(404)
    def _404(e):
        from flask import request

        if request.path.startswith("/api/"):
            return err("Resource not found", 404)
        return render_template("index.html")

    @app.errorhandler(405)
    def _405(e):
        return err("Method not allowed", 405)

    @app.errorhandler(Exception)
    def _500(e):
        from werkzeug.exceptions import HTTPException

        if isinstance(e, HTTPException):
            return err(e.description, e.code)
        db.session.rollback()
        app.logger.exception(e)
        return err("Internal server error", 500)

    @app.after_request
    def _headers(resp):
        from flask import g

        if hasattr(g, "cache_status"):
            resp.headers["X-Cache"] = g.cache_status
        return resp

    @app.get("/src/<path:filename>")
    def frontend_src(filename):
        """Vue app code (frontend/src) - served as plain JS, no build step needed."""
        return send_from_directory(src_dir, filename)

    @app.get("/")
    def index():
        return render_template("index.html")  # Jinja2 only as the SPA entry point

    with app.app_context():
        db.create_all()  # database created programmatically
        seed_admin(app)
    return app


def seed_admin(app):
    """Exactly one admin, created programmatically (no admin registration)."""
    from models import User

    if not User.query.filter_by(role="admin").first():
        a = User(name=app.config["ADMIN_NAME"], email=app.config["ADMIN_EMAIL"], role="admin")
        a.set_password(app.config["ADMIN_PASSWORD"])
        db.session.add(a)
        db.session.commit()


if __name__ == "__main__":
    create_app().run(debug=True, port=5000)
