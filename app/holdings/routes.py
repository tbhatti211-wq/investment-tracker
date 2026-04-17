# app/holdings/routes.py
# ---------------------------------------------------------
# Holdings management routes:
#   GET  /holdings        - list all holdings for the user
#   POST /holdings/add    - add a new holding
#   POST /holdings/edit   - update an existing holding
#   POST /holdings/delete - remove a holding
# ---------------------------------------------------------

from flask import Blueprint, render_template, request, redirect, url_for, session, flash, jsonify
from services.supabase_client import supabase
from services.market_data import get_stock_data
from app.dashboard.routes import login_required
import yfinance as yf

holdings_bp = Blueprint("holdings", __name__)


@holdings_bp.route("/holdings")
@login_required
def index():
    """List all holdings for the logged-in user."""
    user = session["user"]
    user_id = user["id"]

    try:
        result = (
            supabase.table("holdings")
            .select("*")
            .eq("user_id", user_id)
            .order("created_at", desc=False)
            .execute()
        )
        holdings = result.data or []
    except Exception as e:
        flash(f"Error loading holdings: {str(e)}", "error")
        holdings = []

    return render_template("holdings/index.html", user=user, holdings=holdings)


@holdings_bp.route("/holdings/add", methods=["POST"])
@login_required
def add():
    """Insert a new holding row for the logged-in user."""
    user = session["user"]
    user_id = user["id"]

    ticker = request.form.get("ticker", "").strip().upper()
    shares = request.form.get("shares", "").strip()
    cost_basis = request.form.get("cost_basis", "").strip()
    asset_type = request.form.get("asset_type", "").strip()

    # Validation
    if not ticker or not shares or not cost_basis or not asset_type:
        flash("All fields are required.", "error")
        return redirect(url_for("holdings.index"))

    if asset_type not in ("stock", "crypto", "ETF"):
        flash("Invalid asset type.", "error")
        return redirect(url_for("holdings.index"))

    try:
        shares_f = float(shares)
        cost_f = float(cost_basis)
        if shares_f <= 0 or cost_f <= 0:
            raise ValueError
    except ValueError:
        flash("Shares and cost basis must be positive numbers.", "error")
        return redirect(url_for("holdings.index"))

    # Duplicate check — block if ticker already exists for this user
    try:
        existing = (
            supabase.table("holdings")
            .select("id")
            .eq("user_id", user_id)
            .eq("ticker", ticker)
            .execute()
        )
        if existing.data:
            flash(f"You already have {ticker} in your portfolio. Edit your existing position instead.", "error")
            return redirect(url_for("holdings.index"))
    except Exception as e:
        flash(f"Error checking for duplicates: {str(e)}", "error")
        return redirect(url_for("holdings.index"))

    try:
        supabase.table("holdings").insert({
            "user_id": user_id,
            "ticker": ticker,
            "shares": shares_f,
            "cost_basis": cost_f,
            "asset_type": asset_type,
        }).execute()
        flash(f"{ticker} added to your holdings.", "success")
    except Exception as e:
        flash(f"Error adding holding: {str(e)}", "error")

    return redirect(url_for("holdings.index"))


@holdings_bp.route("/holdings/edit", methods=["POST"])
@login_required
def edit():
    """Update an existing holding. User may only edit their own rows."""
    user = session["user"]
    user_id = user["id"]

    holding_id = request.form.get("holding_id", "").strip()
    ticker = request.form.get("ticker", "").strip().upper()
    shares = request.form.get("shares", "").strip()
    cost_basis = request.form.get("cost_basis", "").strip()
    asset_type = request.form.get("asset_type", "").strip()

    if not holding_id or not ticker or not shares or not cost_basis or not asset_type:
        flash("All fields are required.", "error")
        return redirect(url_for("holdings.index"))

    if asset_type not in ("stock", "crypto", "ETF"):
        flash("Invalid asset type.", "error")
        return redirect(url_for("holdings.index"))

    try:
        shares_f = float(shares)
        cost_f = float(cost_basis)
        if shares_f <= 0 or cost_f <= 0:
            raise ValueError
    except ValueError:
        flash("Shares and cost basis must be positive numbers.", "error")
        return redirect(url_for("holdings.index"))

    try:
        supabase.table("holdings").update({
            "ticker": ticker,
            "shares": shares_f,
            "cost_basis": cost_f,
            "asset_type": asset_type,
        }).eq("id", holding_id).eq("user_id", user_id).execute()
        flash(f"{ticker} updated.", "success")
    except Exception as e:
        flash(f"Error updating holding: {str(e)}", "error")

    return redirect(url_for("holdings.index"))


@holdings_bp.route("/holdings/delete", methods=["POST"])
@login_required
def delete():
    """Delete a holding. The user_id check prevents deleting another user's row."""
    user = session["user"]
    user_id = user["id"]

    holding_id = request.form.get("holding_id", "").strip()

    if not holding_id:
        flash("No holding specified.", "error")
        return redirect(url_for("holdings.index"))

    try:
        supabase.table("holdings").delete().eq("id", holding_id).eq("user_id", user_id).execute()
        flash("Holding removed.", "success")
    except Exception as e:
        flash(f"Error deleting holding: {str(e)}", "error")

    return redirect(url_for("holdings.index"))


@holdings_bp.route("/holdings/lookup")
@login_required
def lookup():
    """
    GET /holdings/lookup?ticker=NVDA
    Validates a ticker via yfinance and returns JSON:
      {
        "valid": true,
        "ticker": "NVDA",
        "company_name": "NVIDIA Corporation",
        "current_price": 188.63,
        "asset_type": "stock"   # "stock", "ETF", or "unknown"
      }
    """
    ticker = request.args.get("ticker", "").strip().upper()

    if not ticker:
        return jsonify({"valid": False, "error": "No ticker provided."})

    try:
        data = yf.Ticker(ticker)
        info = data.fast_info

        price = info.last_price
        if price is None or price == 0:
            return jsonify({"valid": False, "error": "Ticker not found. Please check the symbol."})

        full_info  = data.info
        name       = full_info.get("shortName") or full_info.get("longName") or ticker
        quote_type = full_info.get("quoteType", "").upper()

        if quote_type == "ETF":
            asset_type = "ETF"
        elif quote_type in ("EQUITY", "STOCK"):
            asset_type = "stock"
        else:
            asset_type = "stock"  # sensible default for unknowns

        return jsonify({
            "valid":         True,
            "ticker":        ticker,
            "company_name":  name,
            "current_price": round(price, 2),
            "asset_type":    asset_type,
        })

    except Exception:
        return jsonify({"valid": False, "error": "Ticker not found. Please check the symbol."})
