# services/email_sender.py
# ---------------------------------------------------------
# Sends the daily investment brief via Gmail SMTP.
# Builds a rich HTML email from brief_data + Claude text.
# ---------------------------------------------------------

import os
import re
import smtplib
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from datetime import datetime, timezone
from dotenv import load_dotenv

load_dotenv()
log = logging.getLogger(__name__)

SMTP_HOST      = "smtp.gmail.com"
SMTP_PORT      = 587
DASHBOARD_URL  = "http://localhost:5000/holdings"   # update for production


# ---------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------

def _color(value, pos="#16a34a", neg="#dc2626", zero="#64748b"):
    if value is None:  return zero
    if value > 0:      return pos
    if value < 0:      return neg
    return zero

def _fmt_pct(v):
    if v is None: return "—"
    return f"{'+'if v>=0 else ''}{v:.2f}%"

def _fmt_dollar(v, signed=False):
    if v is None: return "—"
    if signed:
        sign = "+" if v >= 0 else "-"
        return f"{sign}${abs(v):,.2f}"
    return f"${v:,.2f}"

def _action_badge(action: str) -> tuple[str, str]:
    """Return (label, css) for an action keyword."""
    a = action.lower()
    if   "hold"     in a: return "Hold",            "background:#fef3c7;color:#92400e;"
    elif "watch"    in a: return "Watch",           "background:#dbeafe;color:#1e40af;"
    elif "add"      in a: return "Add",             "background:#d1fae5;color:#065f46;"
    elif "decision" in a or "resolve" in a:
                           return "Decision Needed","background:#fee2e2;color:#991b1b;"
    elif "research" in a: return "Research",        "background:#ede9fe;color:#5b21b6;"
    elif "sell"     in a or "exit" in a or "cut" in a:
                           return "Consider Selling","background:#fee2e2;color:#991b1b;"
    else:                  return action[:18],       "background:#f1f5f9;color:#475569;"


# ---------------------------------------------------------
# Parse Claude text → structured sections + action items
# ---------------------------------------------------------

def _parse_sections(text: str) -> dict[str, str]:
    """Split Claude text into {HEADER: body} dict."""
    sections       = {}
    current_header = "OPENING"
    current_lines  = []

    for line in text.split("\n"):
        stripped = line.strip()
        if stripped == "---":
            sections[current_header] = "\n".join(current_lines).strip()
            current_header = ""
            current_lines  = []
            continue
        is_header = (
            stripped
            and stripped == stripped.upper()
            and len(stripped) > 4
            and not stripped.startswith("$")
            and "—" not in stripped
            and "|" not in stripped
        )
        # Ignore blank lines between a --- separator and the next header
        has_real_content = any(l.strip() for l in current_lines)
        if is_header and not has_real_content:
            current_header = stripped
            current_lines  = []   # drop any blank padding lines
        else:
            current_lines.append(line)

    if current_lines:
        sections[current_header] = "\n".join(current_lines).strip()
    return sections


def _parse_action_items(text: str) -> dict[str, dict]:
    """
    Extract {TICKER: {action, badge, badge_css, reason}} from ACTION ITEMS section.
    Claude format: TICKER — Hold/Watch/Add — reason sentence
    """
    actions    = {}
    in_section = False
    for line in text.split("\n"):
        stripped = line.strip()
        if "ACTION ITEMS" in stripped:
            in_section = True
            continue
        if in_section and stripped == "---":
            break
        if in_section and "—" in stripped:
            parts  = [p.strip() for p in stripped.split("—")]
            if len(parts) >= 2:
                ticker = parts[0].upper()
                raw    = parts[1]
                reason = " — ".join(parts[2:]) if len(parts) > 2 else ""
                label, css = _action_badge(raw)
                actions[ticker] = {"action": label, "badge_css": css, "reason": reason}
    return actions


# ---------------------------------------------------------
# Email HTML builder
# ---------------------------------------------------------

def _inline_p(text: str, style: str = "") -> str:
    base = "margin:3px 0;font-size:14px;color:#374151;line-height:1.65;"
    return f'<p style="{base}{style}">{text}</p>'


def _section_box(header: str, body_html: str, accent: str = "#4f46e5") -> str:
    return f"""
<div style="background:#fff;border-radius:8px;padding:20px 24px;
            margin-bottom:14px;border:1px solid #e2e8f0;">
  <h2 style="margin:0 0 12px;font-size:10px;font-weight:700;
             text-transform:uppercase;letter-spacing:0.09em;
             color:{accent};border-bottom:2px solid #e0e7ff;padding-bottom:6px;">
    {header}
  </h2>
  {body_html}
</div>"""


def _one_line_summary(holdings: dict, summary: dict) -> str:
    """Build the top summary line."""
    gl_pct = summary.get("total_gain_loss_pct", 0) or 0
    arrow  = "▲" if gl_pct >= 0 else "▼"
    col    = "#16a34a" if gl_pct >= 0 else "#dc2626"

    # Find best gainer and worst loser by change_pct
    priced = {t: h for t, h in holdings.items() if h.get("change_pct") is not None}
    if priced:
        best  = max(priced, key=lambda t: priced[t]["change_pct"])
        worst = min(priced, key=lambda t: priced[t]["change_pct"])
        best_pct  = priced[best]["change_pct"]
        worst_pct = priced[worst]["change_pct"]

        best_str  = f"{best} up {best_pct:+.2f}%"
        worst_str = f"{worst} needs attention ({worst_pct:+.2f}%)"

        # Don't duplicate if best == worst (single holding)
        if best == worst:
            detail = best_str
        else:
            detail = f"{best_str}. {worst_str}."
    else:
        detail = "No live price data available."

    return f"""
<div style="background:#1e293b;border-radius:8px;padding:14px 20px;
            margin-bottom:14px;text-align:center;">
  <p style="margin:0;font-size:16px;font-weight:700;color:{col};">
    Portfolio {arrow} {_fmt_pct(gl_pct)} today
  </p>
  <p style="margin:4px 0 0;font-size:13px;color:#94a3b8;">{detail}</p>
</div>"""


def _top_movers_grid(holdings: dict) -> str:
    """2×2 grid: top 2 gainers left, top 2 losers right."""
    priced = {t: h for t, h in holdings.items() if h.get("change_pct") is not None}
    if not priced:
        return ""

    sorted_h  = sorted(priced.items(), key=lambda x: x[1]["change_pct"], reverse=True)
    gainers   = sorted_h[:2]
    losers    = sorted_h[-2:][::-1]   # worst first

    def mover_cell(ticker, h, is_gain):
        pct    = h.get("change_pct", 0)
        gl     = h.get("gain_loss")
        gl_str = _fmt_dollar(gl, signed=True) if gl is not None else "—"
        bg     = "#f0fdf4" if is_gain else "#fff1f2"
        border = "#bbf7d0" if is_gain else "#fecdd3"
        col    = "#15803d" if is_gain else "#be123c"
        return f"""
<td style="width:50%;padding:6px;">
  <div style="background:{bg};border:1px solid {border};border-radius:8px;padding:12px 14px;">
    <div style="font-size:15px;font-weight:700;color:#1e293b;">{ticker}</div>
    <div style="font-size:12px;color:#64748b;margin-bottom:6px;">{h.get('name', ticker)}</div>
    <div style="font-size:18px;font-weight:800;color:{col};">{_fmt_pct(pct)}</div>
    <div style="font-size:12px;color:{col};margin-top:2px;">{gl_str}</div>
  </div>
</td>"""

    gainer_cells = "".join(mover_cell(t, h, True)  for t, h in gainers)
    loser_cells  = "".join(mover_cell(t, h, False) for t, h in losers)

    def half(label, cells, col):
        return f"""
<td style="width:50%;vertical-align:top;padding:4px;">
  <div style="font-size:9px;font-weight:700;text-transform:uppercase;
              letter-spacing:0.07em;color:{col};margin-bottom:4px;">{label}</div>
  <table style="width:100%;border-collapse:collapse;"><tr>{cells}</tr></table>
</td>"""

    left  = half("Top Gainers",  gainer_cells, "#15803d")
    right = half("Needs Attention", loser_cells, "#be123c")

    body = f"""
<table style="width:100%;border-collapse:collapse;">
  <tr>{left}{right}</tr>
</table>"""
    return _section_box("Top Movers", body)


def _holdings_table(holdings: dict, actions: dict) -> str:
    """Holdings table with ACTION column + news rows per ticker."""
    th = ("padding:8px 10px;font-size:9px;font-weight:700;text-transform:uppercase;"
          "letter-spacing:0.06em;color:#64748b;background:#f8fafc;"
          "border-bottom:2px solid #e2e8f0;white-space:nowrap;")
    th_r = th + "text-align:right;"

    # FIX 3 — 7 columns: merged Cost/Unit + Price into one "Cost → Price" column
    header_row = f"""
<tr>
  <th style="{th}">Ticker</th>
  <th style="{th}">Shares</th>
  <th style="{th_r}">Cost → Price</th>
  <th style="{th_r}">Today</th>
  <th style="{th_r}">Value</th>
  <th style="{th_r}">P&amp;L</th>
  <th style="{th}">Action</th>
</tr>"""

    badge_colors = {
        "stock":  "background:#dbeafe;color:#1e40af;",
        "crypto": "background:#ede9fe;color:#5b21b6;",
        "ETF":    "background:#d1fae5;color:#065f46;",
    }

    rows_html = ""
    for ticker, h in holdings.items():
        atype      = h.get("asset_type", "")
        badge_css  = badge_colors.get(atype, "background:#f1f5f9;color:#475569;")
        chg_col    = _color(h.get("change_pct"))
        gl_col     = _color(h.get("gain_loss"))

        act        = actions.get(ticker, {})
        # FIX 2 — never show dash; default to Hold if action not parsed
        act_label  = act.get("action", "Hold")
        act_css    = act.get("badge_css", "background:#fef3c7;color:#92400e;")

        td   = "padding:10px;border-bottom:1px solid #f1f5f9;font-size:13px;vertical-align:top;"
        td_r = td + "text-align:right;"

        # FIX 3 — combined cost basis → current price cell
        cost_str  = _fmt_dollar(h.get('cost_basis'))
        price_str = _fmt_dollar(h.get('price'))
        cost_price_cell = f"{cost_str}&nbsp;→&nbsp;<strong>{price_str}</strong>"

        rows_html += f"""
<tr>
  <td style="{td}">
    <span style="font-weight:700;color:#1e293b;">{ticker}</span>
    <span style="display:block;font-size:9px;font-weight:700;padding:2px 5px;
                 border-radius:20px;margin-top:2px;display:inline-block;{badge_css}">
      {atype.upper()}
    </span>
  </td>
  <td style="{td}">{h.get('shares', 0):g}</td>
  <td style="{td_r};white-space:nowrap;">{cost_price_cell}</td>
  <td style="{td_r};font-weight:600;color:{chg_col};">{_fmt_pct(h.get('change_pct'))}</td>
  <td style="{td_r}">{_fmt_dollar(h.get('current_value'))}</td>
  <td style="{td_r};font-weight:700;color:{gl_col};">
    {_fmt_dollar(h.get('gain_loss'), signed=True)}<br>
    <span style="font-size:11px;">({_fmt_pct(h.get('gain_loss_pct'))})</span>
  </td>
  <td style="{td}">
    <span style="font-size:11px;font-weight:700;padding:3px 7px;border-radius:4px;{act_css}">
      {act_label}
    </span>
  </td>
</tr>"""

        # FIX 1 — News rows: spacing, left accent border, last-row bottom padding
        news_items = h.get("news", [])
        for i, item in enumerate(news_items):
            title     = item.get("title", "")[:90]
            publisher = item.get("publisher", "")
            time_str  = item.get("time_str", "")
            source    = f" — {publisher}, {time_str}" if publisher else ""
            is_last   = (i == len(news_items) - 1)
            bottom_pad = "8px" if is_last else "4px"
            rows_html += f"""
<tr style="background:#fafafa;">
  <td colspan="7" style="padding:6px 10px {bottom_pad} 22px;border-bottom:1px solid #f1f5f9;
                          border-left:3px solid #e2e8f0;
                          font-size:11px;color:#64748b;line-height:1.5;">
    📰 {title}{source}
  </td>
</tr>"""

    body = f"""
<div style="overflow-x:auto;">
  <table style="width:100%;border-collapse:collapse;font-family:-apple-system,sans-serif;">
    <thead>{header_row}</thead>
    <tbody>{rows_html}</tbody>
  </table>
</div>"""
    return _section_box("Holdings", body)


def _market_headlines_section(headlines: list[dict]) -> str:
    if not headlines:
        return ""
    items_html = ""
    for h in headlines:
        ticker    = h.get("ticker", "")
        title     = h.get("title", "")[:100]
        publisher = h.get("publisher", "")
        time_str  = h.get("time_str", "")
        source    = f" — {publisher}, {time_str}" if publisher else ""
        items_html += f"""
<p style="margin:4px 0;font-size:13px;color:#374151;">
  <span style="font-size:10px;font-weight:700;padding:1px 5px;border-radius:3px;
               background:#e0e7ff;color:#3730a3;margin-right:5px;">{ticker}</span>
  📰 {title}{source}
</p>"""
    return _section_box("What The Market Is Watching", items_html, accent="#7c3aed")


def _sector_watch_section(text: str) -> str:
    """Render sector watch as tight bullets, 3 max."""
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    items = []
    for line in lines:
        if line.startswith("-"):
            items.append(line[1:].strip())
        elif items or len(items) == 0:
            items.append(line)
        if len(items) >= 3:
            break
    if not items:
        return ""
    bullets = "".join(
        f'<p style="margin:4px 0;font-size:13px;color:#374151;">• {i}</p>'
        for i in items
    )
    return _section_box("Sector Watch", bullets, accent="#0369a1")


def _earnings_section(earnings: list[dict]) -> str:
    if not earnings:
        body = _inline_p("None of your holdings report this week.")
    else:
        body = "".join(
            _inline_p(f"<strong>{e['ticker']}</strong> — {e['name']} reports {e['report_date']} ({e['days_away']} days away)")
            for e in earnings
        )
    return _section_box("Earnings This Week", body, accent="#0891b2")


def _button(url: str, label: str) -> str:
    return f"""
<div style="text-align:center;margin:20px 0;">
  <a href="{url}" style="display:inline-block;background:#4f46e5;color:#fff;
     font-weight:700;font-size:14px;padding:12px 28px;border-radius:8px;
     text-decoration:none;letter-spacing:0.02em;">{label}</a>
</div>"""


def _disclaimer() -> str:
    return """
<div style="background:#1e293b;border-radius:8px;padding:16px 20px;margin-top:20px;
            text-align:center;">
  <p style="margin:0;font-size:11px;font-weight:700;color:#f59e0b;line-height:1.6;">
    This brief is generated by an AI agent for informational purposes only.
    Nothing here is financial advice. Always do your own research before making
    any investment decisions. Past performance does not guarantee future results.
  </p>
</div>"""


def build_html_email(brief: dict, brief_data: dict) -> str:
    today     = datetime.now(tz=timezone.utc).strftime("%A, %B %-d, %Y")
    holdings  = brief_data.get("holdings", {})
    summary   = brief_data.get("portfolio_summary", {})
    earnings  = brief_data.get("earnings", [])
    headlines = brief_data.get("market_headlines", [])
    text      = brief.get("text", "")

    sections = _parse_sections(text)
    actions  = _parse_action_items(text)

    # Sector watch body
    sector_body  = sections.get("SECTOR AND TREND WATCH", "")
    # Analyst commentary body
    analyst_body = sections.get("ANALYST COMMENTARY", "")
    analyst_lines = [l.strip() for l in analyst_body.split("\n") if l.strip()]
    analyst_html  = "".join(
        f'<p style="margin:4px 0;font-size:13px;color:#374151;line-height:1.65;">{l}</p>'
        for l in analyst_lines
    )

    gl_pct  = summary.get("total_gain_loss_pct", 0) or 0
    gl      = summary.get("total_gain_loss", 0) or 0
    arr_col = "#16a34a" if gl_pct >= 0 else "#dc2626"
    arrow   = "▲" if gl_pct >= 0 else "▼"

    body_html = (
        _one_line_summary(holdings, summary)
        + _top_movers_grid(holdings)
        + _holdings_table(holdings, actions)
        + _market_headlines_section(headlines)
        + (_sector_watch_section(sector_body) if sector_body else "")
        + (_section_box("Analyst Commentary", analyst_html) if analyst_html else "")
        + _earnings_section(earnings)
        + _button(DASHBOARD_URL, "View Full Portfolio →")
        + _disclaimer()
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>Investment Brief — {today}</title>
</head>
<body style="margin:0;padding:0;background:#f1f5f9;
             font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;">

  <div style="background:#0f172a;padding:24px 32px;text-align:center;">
    <p style="margin:0 0 2px;font-size:10px;font-weight:700;letter-spacing:0.12em;
              text-transform:uppercase;color:#64748b;">Investment Tracker</p>
    <h1 style="margin:0 0 4px;font-size:22px;font-weight:800;color:#fff;">
      Your Daily Brief
    </h1>
    <p style="margin:0 0 8px;font-size:12px;color:#64748b;">{today}</p>
    <p style="margin:0;font-size:20px;font-weight:800;color:{arr_col};">
      Portfolio {arrow} {_fmt_pct(gl_pct)}
      <span style="font-size:14px;font-weight:600;">
        &nbsp;({_fmt_dollar(gl, signed=True)})
      </span>
    </p>
  </div>

  <div style="max-width:700px;margin:0 auto;padding:20px 12px;">
    {body_html}
  </div>

  <div style="text-align:center;padding:16px;color:#94a3b8;font-size:10px;">
    Generated {today} &mdash; Investment Tracker
  </div>

</body>
</html>"""


# ---------------------------------------------------------
# Send
# ---------------------------------------------------------

def send_brief(to_email: str, brief: dict, brief_data: dict = None) -> None:
    sender   = os.getenv("GMAIL_SENDER_ADDRESS")
    password = os.getenv("GMAIL_APP_PASSWORD")

    if not sender or not password:
        raise RuntimeError("GMAIL_SENDER_ADDRESS or GMAIL_APP_PASSWORD not set in .env")

    today   = datetime.now(tz=timezone.utc).strftime("%B %-d, %Y")
    subject = f"Your Investment Brief — {today}"

    html_body  = build_html_email(brief, brief_data) if brief_data else brief.get("html", "")
    plain_body = brief.get("text", "")

    msg            = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"]    = f"Investment Tracker <{sender}>"
    msg["To"]      = to_email

    msg.attach(MIMEText(plain_body, "plain"))
    msg.attach(MIMEText(html_body,  "html"))

    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as smtp:
        smtp.ehlo()
        smtp.starttls()
        smtp.login(sender, password)
        smtp.sendmail(sender, to_email, msg.as_string())

    log.info(f"  Email sent → {to_email} | Subject: {subject}")


# ---------------------------------------------------------
# Test runner
# ---------------------------------------------------------

if __name__ == "__main__":
    import sys
    import logging
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)s  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    from scheduler.daily_brief import fetch_all_users, build_brief_data
    from services.claude_analyst import generate_brief

    TEST_RECIPIENT = "tbhatti211@gmail.com"

    users = fetch_all_users()
    if not users:
        print("No confirmed users found.")
        sys.exit(1)

    # Pick the first user that has holdings; fall back to users[0]
    from services.supabase_client import supabase as _sb
    user = users[0]
    for u in users:
        rows = _sb.table("holdings").select("id").eq("user_id", u["id"]).limit(1).execute()
        if rows.data:
            user = u
            break

    print(f"Building brief for {user['email']}...")
    brief_data = build_brief_data(user)

    # Confirm live prices before sending
    print("\nLive prices check:")
    for ticker, h in brief_data["holdings"].items():
        price  = h.get("price")
        change = h.get("change_pct")
        gl_pct = h.get("gain_loss_pct")
        print(f"  {ticker}: ${price}  {_fmt_pct(change)} today  |  P&L {_fmt_pct(gl_pct)}")

    print("\nGenerating Claude brief...")
    brief = generate_brief(brief_data)

    print(f"\nSending to {TEST_RECIPIENT}...")
    send_brief(TEST_RECIPIENT, brief, brief_data)

    today = datetime.now(tz=timezone.utc).strftime("%B %-d, %Y")
    print(f"\nDone. Email sent to {TEST_RECIPIENT}")
    print(f"Subject: Your Investment Brief — {today}")
