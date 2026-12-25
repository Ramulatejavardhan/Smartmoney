import os
import secrets

from flask import Flask, render_template
from flask_wtf.csrf import CSRFError
from sqlalchemy.exc import SQLAlchemyError

from config import CONFIG_MAP, build_database_uri, engine_options

from .extensions import csrf, db, login_manager
from .utils import money


def create_app(config_name=None, test_config=None):
    app = Flask(__name__)
    env = config_name or os.environ.get("APP_ENV", "development")
    if env not in CONFIG_MAP:
        raise RuntimeError(f"Unknown APP_ENV '{env}'. Use development, production or testing.")
    app.config.from_object(CONFIG_MAP[env])
    if test_config:
        app.config.update(test_config)

    if not app.config.get("SECRET_KEY"):
        if env == "production":
            raise RuntimeError("SECRET_KEY must be set in production.")
        app.config["SECRET_KEY"] = secrets.token_hex(32)  # development only: sessions reset on restart

    if not app.config.get("SQLALCHEMY_DATABASE_URI"):
        app.config["SQLALCHEMY_DATABASE_URI"] = build_database_uri()
    app.config.setdefault("SQLALCHEMY_ENGINE_OPTIONS", engine_options(app.config["SQLALCHEMY_DATABASE_URI"]))

    db.init_app(app)
    csrf.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please sign in to continue."
    login_manager.login_message_category = "info"

    app.jinja_env.filters["money"] = money

    from .routes import register_blueprints
    register_blueprints(app)

    from .cli import register_cli
    register_cli(app)

    register_error_handlers(app)

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        return response

    return app


def register_error_handlers(app):
    def render_error(code, title, message):
        return render_template("errors/error.html", code=code, title=title, message=message), code

    @app.errorhandler(403)
    def forbidden(_):
        return render_error(403, "Access denied", "You don't have permission to view this page.")

    @app.errorhandler(404)
    def not_found(_):
        return render_error(404, "Page not found", "That page or record doesn't exist.")

    @app.errorhandler(413)
    def too_large(_):
        return render_error(413, "Request too large", "The submitted data was too large.")

    @app.errorhandler(CSRFError)
    def csrf_failed(_):
        return render_error(400, "Session expired",
                            "Your form session expired. Go back, refresh the page and try again.")

    @app.errorhandler(SQLAlchemyError)
    def database_error(error):
        db.session.rollback()
        app.logger.exception("Database error: %s", error)
        return render_error(500, "Database problem",
                            "We couldn't complete that because of a database problem. Please try again.")

    @app.errorhandler(500)
    def server_error(_):
        db.session.rollback()
        return render_error(500, "Something went wrong", "An unexpected error occurred. Please try again.")
