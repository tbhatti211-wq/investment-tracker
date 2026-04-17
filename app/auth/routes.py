# app/auth/routes.py
# ---------------------------------------------------------
# Authentication routes: signup, login, logout.
# Uses Supabase Auth — we never store passwords ourselves.
# ---------------------------------------------------------

from flask import Blueprint, render_template, request, redirect, url_for, session, flash, jsonify
from services.supabase_client import supabase

auth_bp = Blueprint("auth", __name__)

# Where Supabase redirects after email confirmation.
# Must also be added to Supabase Dashboard → Auth → URL Configuration → Redirect URLs.
AUTH_CALLBACK_URL = "http://localhost:5000/auth/callback"


@auth_bp.route("/")
def index():
    """Redirect root URL to dashboard if logged in, else to login."""
    if session.get("user"):
        return redirect(url_for("dashboard.index"))
    return redirect(url_for("auth.login"))


@auth_bp.route("/signup", methods=["GET", "POST"])
def signup():
    if session.get("user"):
        return redirect(url_for("dashboard.index"))

    ctx = {}   # template context — controls which banner shows

    if request.method == "POST":
        email   = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        confirm  = request.form.get("confirm_password", "")

        # Always pass email back so the field retains its value on error
        ctx["email"] = email

        # Client-side validation (never reaches Supabase)
        if not email or not password or not confirm:
            ctx["error"] = "Please fill in all fields."
        elif password != confirm:
            ctx["error"] = "Passwords do not match. Please try again."
        elif len(password) < 8:
            ctx["error"] = "Password must be at least 8 characters."
        else:
            try:
                response = supabase.auth.sign_up({
                    "email": email,
                    "password": password,
                    "options": {"email_redirect_to": AUTH_CALLBACK_URL},
                })
                if response.user:
                    # Success — template shows banner + JS redirect after 2 s
                    ctx["signup_success"] = True
                else:
                    ctx["error"] = "Sign-up failed. Please try again."

            except Exception as e:
                msg = str(e).lower()
                if any(k in msg for k in ("already registered", "already exists",
                                           "email address already", "user already",
                                           "email in use")):
                    ctx["error_duplicate"] = True
                    ctx["email"] = email
                elif any(k in msg for k in ("rate limit", "too many", "429",
                                             "over_email_send")):
                    ctx["warning"] = "Too many attempts. Please wait a few minutes and try again."
                else:
                    ctx["error"] = "Sign-up failed. Please try again."

    return render_template("auth/signup.html", **ctx)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user"):
        return redirect(url_for("dashboard.index"))

    ctx = {}

    if request.method == "POST":
        email    = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        if not email or not password:
            ctx["error"] = "Please fill in all fields."
        else:
            try:
                response = supabase.auth.sign_in_with_password(
                    {"email": email, "password": password}
                )
                if response.user:
                    session["user"] = {
                        "id":           response.user.id,
                        "email":        response.user.email,
                        "access_token": response.session.access_token,
                    }
                    flash("Welcome back! Here is your portfolio.", "success")
                    return redirect(url_for("dashboard.index"))
                else:
                    ctx["error"] = "Incorrect email or password. Please try again."

            except Exception as e:
                msg = str(e).lower()
                if any(k in msg for k in ("invalid login", "invalid credentials",
                                           "wrong password", "user not found",
                                           "no user found", "email not found")):
                    ctx["error"] = "Incorrect email or password. Please try again."
                elif any(k in msg for k in ("rate limit", "too many", "429")):
                    ctx["warning"] = "Too many attempts. Please wait a few minutes and try again."
                elif "email not confirmed" in msg:
                    ctx["error"] = "Please confirm your email before logging in."
                else:
                    ctx["error"] = "Incorrect email or password. Please try again."

    return render_template("auth/login.html", **ctx)




@auth_bp.route("/logout")
def logout():
    """Clear the Flask session and redirect to login."""
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("auth.login"))


@auth_bp.route("/auth/callback")
def callback():
    """
    Landing page after Supabase email confirmation.
    Supabase redirects here with the session tokens in the URL fragment
    (e.g. #access_token=...&refresh_token=...).
    Fragments are not sent to the server, so we serve a tiny JS page
    that reads them and POSTs them to /auth/session.
    """
    return render_template("auth/callback.html")


@auth_bp.route("/auth/session", methods=["POST"])
def create_session():
    """
    Receives access_token + refresh_token from the callback page JS.
    Validates the token with Supabase, then stores the user in Flask session.
    """
    data = request.get_json()
    access_token = (data or {}).get("access_token", "")
    error = (data or {}).get("error", "")
    error_description = (data or {}).get("error_description", "")

    if error:
        return jsonify({"redirect": url_for("auth.login") + f"?msg={error_description}"}), 200

    if not access_token:
        return jsonify({"redirect": url_for("auth.login")}), 200

    try:
        user_response = supabase.auth.get_user(access_token)
        user = user_response.user

        if user:
            session["user"] = {
                "id": user.id,
                "email": user.email,
                "access_token": access_token,
            }
            return jsonify({"redirect": url_for("dashboard.index")}), 200
        else:
            return jsonify({"redirect": url_for("auth.login")}), 200

    except Exception as e:
        return jsonify({"redirect": url_for("auth.login")}), 200
