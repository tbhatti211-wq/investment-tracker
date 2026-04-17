# services/claude_analyst.py
# ---------------------------------------------------------
# Uses the Claude API to generate a personalized daily
# investment brief for each user.
# ---------------------------------------------------------

import os
import anthropic
from dotenv import load_dotenv

load_dotenv()

MODEL = "claude-sonnet-4-6"


def _format_data_for_prompt(brief_data: dict) -> str:
    """
    Convert the brief_data dict into a clean text block
    the analyst prompt can reference directly.
    """
    lines = []

    # ── Portfolio holdings ────────────────────────────────
    lines.append("=== PORTFOLIO HOLDINGS ===")
    holdings = brief_data.get("holdings", {})
    if holdings:
        for ticker, h in holdings.items():
            price      = h.get("price")
            change_pct = h.get("change_pct")
            cost       = h.get("cost_basis")
            shares     = h.get("shares")
            curr_val   = h.get("current_value")
            gl         = h.get("gain_loss")
            gl_pct     = h.get("gain_loss_pct")
            name       = h.get("name", ticker)
            atype      = h.get("asset_type", "stock")

            price_str   = f"${price:,.2f}"      if price      is not None else "N/A"
            change_str  = f"{change_pct:+.2f}%" if change_pct is not None else "N/A"
            cost_str    = f"${cost:,.2f}"        if cost       is not None else "N/A"
            val_str     = f"${curr_val:,.2f}"    if curr_val   is not None else "N/A"
            gl_str      = f"${gl:+,.2f}"         if gl         is not None else "N/A"
            gl_pct_str  = f"{gl_pct:+.2f}%"     if gl_pct     is not None else "N/A"

            lines.append(
                f"  {ticker} ({name}, {atype})\n"
                f"    Shares: {shares}\n"
                f"    Cost basis: {cost_str}/share\n"
                f"    Current price: {price_str}  |  Today: {change_str}\n"
                f"    Current value: {val_str}  |  P&L: {gl_str} ({gl_pct_str})"
            )
    else:
        lines.append("  No holdings on record.")

    # ── Portfolio summary ─────────────────────────────────
    lines.append("\n=== PORTFOLIO SUMMARY ===")
    ps = brief_data.get("portfolio_summary", {})
    total_cost    = ps.get("total_cost", 0)
    curr_val      = ps.get("current_value", 0)
    total_gl      = ps.get("total_gain_loss", 0)
    total_gl_pct  = ps.get("total_gain_loss_pct", 0)
    lines.append(
        f"  Total invested: ${total_cost:,.2f}\n"
        f"  Current value:  ${curr_val:,.2f}\n"
        f"  Total P&L:      ${total_gl:+,.2f} ({total_gl_pct:+.2f}%)"
    )

    # ── Interest categories ───────────────────────────────
    interests = brief_data.get("interests", [])
    lines.append("\n=== USER INTERESTS / SECTORS TO WATCH ===")
    if interests:
        lines.append("  " + ", ".join(interests))
    else:
        lines.append("  None selected.")

    # ── Earnings ──────────────────────────────────────────
    earnings = brief_data.get("earnings", [])
    lines.append("\n=== UPCOMING EARNINGS (next 7 days) ===")
    if earnings:
        for e in earnings:
            lines.append(f"  {e['ticker']} ({e['name']}) — reports {e['report_date']} ({e['days_away']} days)")
    else:
        lines.append("  No earnings from held tickers in the next 7 days.")

    # ── IPOs ──────────────────────────────────────────────
    ipos = brief_data.get("ipos", [])
    lines.append("\n=== UPCOMING IPOs (next 30 days) ===")
    if ipos:
        for ipo in ipos:
            price_range = f" | Price: ${ipo['price_range']}" if ipo.get("price_range") else ""
            lines.append(
                f"  {ipo['ticker']} — {ipo['name']} ({ipo['exchange']})\n"
                f"    Expected: {ipo['expected_date']}{price_range} | Shares: {ipo['shares']}"
            )
    else:
        lines.append("  No IPO data (either not in user interests or none upcoming).")

    return "\n".join(lines)


def _build_prompt(brief_data: dict) -> str:
    data_block = _format_data_for_prompt(brief_data)

    return f"""You are a senior investment analyst writing a private morning brief for a single client.
Your job is to give them exactly what they need to start their trading day — nothing more, nothing less.

RULES:
- Write like a real analyst, not an AI. Direct, confident, no hedging language.
- No disclaimers, no "please consult a financial advisor", no robotic summaries.
- Use the client's exact numbers — cost basis, shares, P&L. Show your work.
- Flag urgency where it exists. If something needs attention, say so clearly.
- Be concise. A busy investor reads this in 3 minutes.
- If a position has no price data, note it briefly and move on.
- Do NOT make up news or events. Base commentary on price action and what the data shows.
- For "Analyst Commentary" — focus on what the price action tells us and what to watch for.
- Tone: Bloomberg terminal meets a trusted advisor. Sharp, professional, human.

CLIENT DATA (as of today):
{data_block}

---

Write the brief in this exact format. Use plain text only — no markdown, no asterisks, no bullet symbols.
Use ALL CAPS for section headers. Use dashes for sub-items.

Format:

GOOD MORNING

[One sentence on overall portfolio direction today — up/down, by how much, tone.]

---

PORTFOLIO SNAPSHOT

[For each holding:]
TICKER — Company Name
  Price: $X.XX  |  Today: +/-X.XX%
  Your position: X shares @ $X.XX cost basis = $X,XXX invested
  Current value: $X,XXX  |  P&L: $+/-X,XXX (+/-X.XX%)
  [One line: what today's move means. Is this normal volatility or something to watch?]

Portfolio total: $X,XXX invested → $X,XXX today (+/-X.XX%)

---

ANALYST COMMENTARY

[For each holding, 2-4 sentences:]
TICKER — [Short thesis statement. What does the price action say? Any specific levels to watch?
Is the original thesis intact? What would change your view?]

---

SECTOR AND TREND WATCH

[Cover each of the user's selected interest categories.
3 bullet points maximum. One sentence each. No long paragraphs.
Format each as: - [Sector]: [One sharp observation]
If no interests selected, skip this section entirely.]

---

EARNINGS THIS WEEK

[Cover any earnings from held tickers in the next 7 days.
What to watch: key metrics, consensus expectations, how to interpret a beat vs miss.
If none, write: "None of your holdings report this week."]

---

IPO WATCH

[Only include if user selected IPOs as an interest.
For each upcoming IPO: company, date, price range, one line on what they do and why it matters.
If not applicable, skip this section entirely.]

---

ACTION ITEMS

[For EVERY holding listed above, without exception, one line in this exact format:]
TICKER — [Hold / Watch / Add / Research / Consider Selling / Decision Needed] — [One sentence reason]

Rules:
- Every single holding must appear here. Never skip one.
- The action word must be one of: Hold, Watch, Add, Research, Consider Selling, Decision Needed.
- Never use a dash, blank, or any other placeholder as the action.
- If a position has no price data, write: TICKER — Research — No live price data available; verify position manually.

---

[Close with one sentence — overall market posture for today. Confident, not wishy-washy.]"""


def generate_brief(brief_data: dict) -> dict:
    """
    Generate a personalized investment brief using Claude.

    Args:
        brief_data: the assembled dict from daily_brief.build_brief_data()

    Returns:
        {
            "subject": str,
            "text":    str,   # plain text brief
            "html":    str,   # HTML version for email
        }
    """
    api_key = os.getenv("CLAUDE_API_KEY")
    if not api_key:
        raise RuntimeError("CLAUDE_API_KEY not set in .env")

    client = anthropic.Anthropic(api_key=api_key)

    prompt = _build_prompt(brief_data)

    message = client.messages.create(
        model=MODEL,
        max_tokens=2048,
        system=(
            "You are a senior investment analyst. "
            "Write sharp, direct, human financial briefs. "
            "No disclaimers. No fluff. Real analysis only."
        ),
        messages=[
            {"role": "user", "content": prompt}
        ],
    )

    brief_text = message.content[0].text.strip()

    # Build a simple HTML version for email (preserves line breaks)
    html_lines = []
    for line in brief_text.split("\n"):
        stripped = line.strip()
        if stripped == "---":
            html_lines.append("<hr>")
        elif stripped and stripped == stripped.upper() and len(stripped) > 3 and not stripped.startswith("$"):
            # All-caps line = section header
            html_lines.append(f"<h3>{stripped}</h3>")
        elif stripped:
            html_lines.append(f"<p>{stripped}</p>")
        else:
            html_lines.append("<br>")

    html_body = "\n".join(html_lines)
    html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<style>
  body {{ font-family: Georgia, serif; max-width: 680px; margin: 0 auto; padding: 2rem; color: #1a1a2e; line-height: 1.6; }}
  h3   {{ font-size: 0.85rem; text-transform: uppercase; letter-spacing: 0.08em; color: #4f46e5; margin: 1.5rem 0 0.5rem; }}
  p    {{ margin: 0.4rem 0; font-size: 0.95rem; }}
  hr   {{ border: none; border-top: 1px solid #e2e8f0; margin: 1.2rem 0; }}
</style>
</head>
<body>
{html_body}
</body>
</html>"""

    # Build email subject from portfolio direction
    ps       = brief_data.get("portfolio_summary", {})
    gl_pct   = ps.get("total_gain_loss_pct", 0) or 0
    arrow    = "▲" if gl_pct >= 0 else "▼"
    subject  = f"Your Daily Brief — Portfolio {arrow} {abs(gl_pct):.2f}% today"

    return {
        "subject": subject,
        "text":    brief_text,
        "html":    html,
    }


if __name__ == "__main__":
    # Test with real portfolio data pulled live from Supabase
    import sys, json
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

    from scheduler.daily_brief import fetch_all_users, build_brief_data

    users = fetch_all_users()
    if not users:
        print("No confirmed users found.")
        sys.exit(1)

    user = users[0]
    print(f"Generating brief for {user['email']}...\n")
    brief_data = build_brief_data(user)
    result     = generate_brief(brief_data)

    print(f"Subject: {result['subject']}\n")
    print("=" * 60)
    print(result["text"])
    print("=" * 60)
