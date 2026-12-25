from flask import Blueprint, redirect, render_template, url_for
from flask_login import current_user, login_required

from .. import services

bp = Blueprint("main", __name__)


@bp.route("/")
def index():
    return redirect(url_for("main.dashboard" if current_user.is_authenticated else "auth.login"))


@bp.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", d=services.dashboard_data(current_user.id))
