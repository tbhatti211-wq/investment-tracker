# app/categories/routes.py
# ---------------------------------------------------------
# Interest category selection routes:
#   GET  /categories      - show category picker (pre-checked for user's existing selections)
#   POST /categories/save - replace user's categories with new selection
# ---------------------------------------------------------

from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from services.supabase_client import supabase
from app.dashboard.routes import login_required

categories_bp = Blueprint("categories", __name__)

AVAILABLE_CATEGORIES = [
    "Stocks",
    "Crypto",
    "IPOs",
    "Earnings Calendar",
    "Nuclear Energy",
    "AI/Tech Sector",
    "Oil & Commodities",
    "Pre-IPO/Speculative",
    "ETFs",
    "Real Estate (REITs)",
]


@categories_bp.route("/categories")
@login_required
def index():
    """Show the category picker with the user's current selections pre-checked."""
    user = session["user"]
    user_id = user["id"]

    try:
        result = (
            supabase.table("user_categories")
            .select("category_name")
            .eq("user_id", user_id)
            .execute()
        )
        selected = {row["category_name"] for row in (result.data or [])}
    except Exception as e:
        flash(f"Error loading categories: {str(e)}", "error")
        selected = set()

    return render_template(
        "categories/index.html",
        user=user,
        categories=AVAILABLE_CATEGORIES,
        selected=selected,
    )


@categories_bp.route("/categories/save", methods=["POST"])
@login_required
def save():
    """Replace the user's categories with the submitted selection."""
    user = session["user"]
    user_id = user["id"]

    chosen = request.form.getlist("categories")
    # Only accept known categories
    chosen = [c for c in chosen if c in AVAILABLE_CATEGORIES]

    try:
        # Delete existing selections, then insert new ones atomically
        supabase.table("user_categories").delete().eq("user_id", user_id).execute()

        if chosen:
            rows = [{"user_id": user_id, "category_name": cat} for cat in chosen]
            supabase.table("user_categories").insert(rows).execute()

        flash("Your interests have been saved.", "success")
    except Exception as e:
        flash(f"Error saving categories: {str(e)}", "error")

    return redirect(url_for("categories.index"))
