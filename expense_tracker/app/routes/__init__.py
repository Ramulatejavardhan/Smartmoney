from .auth import bp as auth_bp
from .budgets import bp as budgets_bp
from .main import bp as main_bp
from .records import expenses_bp, income_bp
from .reports import bp as reports_bp


def register_blueprints(app):
    for blueprint in (main_bp, auth_bp, expenses_bp, income_bp, budgets_bp, reports_bp):
        app.register_blueprint(blueprint)
