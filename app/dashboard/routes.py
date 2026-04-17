# app/dashboard/routes.py
# ---------------------------------------------------------
# Dashboard route — the home screen after login.
# Protected: redirects to login if user is not in session.
# ---------------------------------------------------------

from flask import Blueprint, render_template, redirect, url_for, session

dashboard_bp = Blueprint("dashboard", __name__)


def login_required(f):
    """Decorator that redirects unauthenticated users to login."""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("user"):
            return redirect(url_for("auth.login"))
        return f(*args, **kwargs)
    return decorated


@dashboard_bp.route("/dashboard")
@login_required
def index():
    """Render the main dashboard for the logged-in user."""
    user = session["user"]
    return render_template("dashboard/index.html", user=user)
