# 📈 Investment Tracker AI Agent

> **A multi-user investment intelligence platform** that delivers personalized AI-generated daily briefs — covering live portfolio P&L, sector trends, earnings calendar, IPO watch, and news headlines for every holding.

[![Python](https://img.shields.io/badge/Python-3.11+-blue?logo=python)](https://python.org)
[![Flask](https://img.shields.io/badge/Flask-3.0-black?logo=flask)](https://flask.palletsprojects.com)
[![Supabase](https://img.shields.io/badge/Supabase-Database%20%26%20Auth-green?logo=supabase)](https://supabase.com)
[![Claude AI](https://img.shields.io/badge/Claude-Sonnet%204.6-orange?logo=anthropic)](https://anthropic.com)
[![GitHub Actions](https://img.shields.io/badge/Scheduler-GitHub%20Actions-blue?logo=githubactions)](https://github.com/features/actions)
[![License](https://img.shields.io/badge/License-MIT-green)](https://opensource.org/licenses/MIT)
[![Status](https://img.shields.io/badge/Status-Active-brightgreen)]()
[![Cost](https://img.shields.io/badge/Running%20Cost-%241--3%2Fmonth-lightgrey)]()

---

## 🧠 The Problem

Most investors hold positions across stocks, crypto, and ETFs — but staying informed requires checking multiple platforms, reading financial news, and manually tracking earnings dates. Important catalysts get missed. Positions drift without review. There's no single voice pulling it all together.

---

## 🚀 The Solution

Investment Tracker is an automated AI agent that runs every morning. It knows your portfolio, watches your sectors, and writes you a brief that reads like a senior analyst reviewed your specific holdings — not generic market noise.

Every user gets a personalized email at 7am covering:
- Live P&L vs their cost basis
- News headlines per holding
- Upcoming earnings in their watchlist
- IPO calendar for their sectors
- Sector trend watch
- One clear action item per holding

---

## 📬 Sample Brief Output

```
Portfolio -0.74% today. BTC only winner. ETH needs a decision.

TOP MOVERS
🟢 BTC  +9.06%  +$530    🔴 ETH  -22.07%  -$927

OKLO   $14.23  -0.46%  171 shares  -46% from cost  →  HOLD
📰 Oklo wins DOE approval for Aurora reactor site — Reuters, 2h ago
📰 Nuclear energy stocks pull back on profit taking — Bloomberg, 4h ago

NVDA   $887.42  +1.3%  83 shares  +17% from cost  →  HOLD
📰 Goldman Sachs: AI infrastructure demand remains uncontested — Yahoo Finance, 0h ago

ETH    $2,182  -1.13%  1.5 coins  -22% from cost  →  DECISION NEEDED
📰 Ethereum underperforms BTC for third consecutive week — CoinDesk, 3h ago

SECTOR WATCH — REITs
Rate pressure continues. Data center REITs outperforming.
Watch 10yr Treasury below 4.3% for entry signal.

EARNINGS THIS WEEK: None of your holdings report this week.
```

---

## 🏗️ Architecture

```
User logs in → adds holdings + picks interest categories
                        ↓
GitHub Actions wakes up every morning at 7am EST
                        ↓
Python pipeline fetches live data per user:
  ├── Stock prices + daily change (yfinance)
  ├── Crypto prices (CoinGecko)
  ├── News headlines per ticker (yfinance.news)
  ├── Earnings calendar 7-day lookahead
  └── IPO calendar upcoming listings
                        ↓
Claude AI receives data → writes personalized analyst brief
                        ↓
Gmail delivers brief to each user's inbox
```

---

## 🗂️ Project Structure

```
investment-tracker/
├── app/
│   ├── auth/               # Signup, login, logout (Supabase Auth)
│   ├── dashboard/          # Protected user dashboard
│   ├── holdings/           # Add, edit, delete investments + ticker lookup
│   ├── categories/         # Interest category selection
│   └── templates/          # HTML templates + base layout
├── services/
│   ├── market_data.py      # Live stock prices via yfinance
│   ├── crypto_data.py      # BTC/ETH via CoinGecko API
│   ├── earnings_calendar.py # 7-day earnings lookahead
│   ├── ipo_calendar.py     # Upcoming IPO listings
│   ├── claude_analyst.py   # AI brief generation (Claude API)
│   └── email_sender.py     # Gmail HTML email delivery
├── scheduler/
│   └── daily_brief.py      # Morning pipeline orchestrator
├── .github/
│   └── workflows/
│       └── daily_brief.yml # GitHub Actions cron job (7am EST daily)
├── migrations/
│   └── 001_initial_schema.sql
├── config.py
├── run.py
└── requirements.txt
```

---

## ⚙️ Tech Stack

| Layer | Technology | Cost |
|-------|-----------|------|
| Backend | Python 3.11 + Flask | Free |
| Database + Auth | Supabase (PostgreSQL + RLS) | Free tier |
| Stock data | yfinance | Free |
| Crypto data | CoinGecko API | Free |
| News headlines | yfinance.news | Free |
| AI analyst engine | Claude API (Anthropic) | ~$1–3/month |
| Email delivery | Gmail SMTP | Free |
| Cloud scheduling | GitHub Actions (cron) | Free |

**Total running cost: ~$1–3/month for up to 10 users**

---

## 🔐 Security Features

- Row Level Security (RLS) on all Supabase tables
- Users can only access their own data
- Passwords never stored — handled entirely by Supabase Auth
- API keys stored as GitHub Secrets — never in code
- `.env` excluded from version control via `.gitignore`

---

## 📦 Setup

### 1. Clone the repo
```bash
git clone https://github.com/kibraahsan/investment-tracker
cd investment-tracker
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure environment variables
```bash
cp .env.example .env
```

Fill in your `.env`:
```env
SUPABASE_URL=your_supabase_project_url
SUPABASE_ANON_KEY=your_publishable_key
SUPABASE_SERVICE_KEY=your_secret_key
ANTHROPIC_API_KEY=your_claude_api_key
GMAIL_ADDRESS=your_gmail_address
GMAIL_APP_PASSWORD=your_gmail_app_password
FLASK_SECRET_KEY=any_long_random_string
```

### 4. Run locally
```bash
python run.py
```

Visit `http://127.0.0.1:5000`

---

## ☁️ Automated Scheduling (GitHub Actions)

The daily brief runs automatically via `.github/workflows/daily_brief.yml` at **7:00 AM EST** every weekday. No server required.

### Add GitHub Secrets:

Go to your repo → **Settings** → **Secrets and variables** → **Actions** → **New repository secret**

Add each of these:
- `SUPABASE_URL`
- `SUPABASE_ANON_KEY`
- `SUPABASE_SERVICE_KEY`
- `ANTHROPIC_API_KEY`
- `GMAIL_ADDRESS`
- `GMAIL_APP_PASSWORD`
- `FLASK_SECRET_KEY`

### Trigger manually to test:
Go to **Actions** tab → **Daily Investment Brief** → **Run workflow**

---

## 📊 Interest Categories

Users subscribe to any combination of:

| Category | What it tracks |
|----------|---------------|
| 📈 Stocks | Individual equity positions |
| ₿ Crypto | BTC, ETH, and digital assets |
| 🚀 IPOs | Upcoming listings and debuts |
| 📅 Earnings Calendar | 7-day earnings lookahead |
| ⚡ Nuclear Energy | SMR, uranium, nuclear power plays |
| 🤖 AI / Tech Sector | AI infrastructure, semiconductors |
| 🛢️ Oil & Commodities | Energy macro, EIA data |
| 🔬 Pre-IPO / Speculative | Early stage, high conviction plays |
| 📊 ETFs | Thematic and index funds |
| 🏢 Real Estate (REITs) | Rate-sensitive yield plays |

---

## 🛣️ Roadmap

- [x] Multi-user auth (signup, login, logout)
- [x] Holdings management with live ticker lookup
- [x] Interest category selection
- [x] Live stock + crypto data pipeline
- [x] AI analyst brief generation
- [x] News headlines per holding
- [x] HTML email delivery
- [x] GitHub Actions daily scheduling
- [ ] Public brief generator (enter any tickers, get instant brief)
- [ ] Catalyst calendar (earnings, FDA dates, product launches)
- [ ] Sentiment layer (StockTwits + Reddit)
- [ ] Trading trends (volume spikes, unusual options activity)
- [ ] SMS delivery option
- [ ] Mobile-optimized dashboard

---

## 👤 Author

**Talib Hussain**
Data Quality Analyst → Data Engineer → AI-focused roles

[![LinkedIn](https://img.shields.io/badge/LinkedIn-Connect-blue?logo=linkedin)](https://linkedin.com/in/talhussain)
[![GitHub](https://img.shields.io/badge/GitHub-kibraahsan-black?logo=github)](https://github.com/kibraahsan)

---

## 📄 License

MIT License — free to use, modify, and build on.

---

> *Built during a career transition from enterprise Data Quality/QA at Optum/UnitedHealth Group toward Data Engineering and AI-focused roles. Built with Claude Code and Anthropic's Claude API.*
