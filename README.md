# FoodDE — Smart Food Label Analyser

Take a photo of a packaged food's label (or paste the ingredients). FoodDE gives you:

* a **0–100 health score**, with the reason for every point shown
* **UK FSA nutrition traffic lights**
* **allergen detection**
* **personal alerts** based on your health profile
* an **AI chat** about that specific product

![Result page](docs/screenshots/result.png)

| Landing | Compare | Insights |
|---|---|---|
| ![](docs/screenshots/landing.png) | ![](docs/screenshots/compare.png) | ![](docs/screenshots/insights.png) |

*The screenshots come from the automated test run, which uses a stand-in AI. That's why the summary text reads "Test analysis…".*

## How it works

```
 Photo / text ──► FastAPI ──► Gemini (vision + JSON schema) ──► structured LabelAnalysis
                                                                     │
                     deterministic engine (our code) ◄───────────────┘
                     • health score + itemised breakdown
                     • FSA traffic lights (per 100 g / 100 ml, per-serving converted)
                     • allergen keyword scan (incl. maida, atta, ghee, paneer…)
                     • personal alerts from your health profile
                                   │
                         PostgreSQL ──► React UI ──► streaming chat (SSE) back through Gemini
```

**Why split AI and rules?** Gemini does what only an LLM can: it reads a messy, angled photo, identifies each ingredient and E-number/INS code, and explains them in plain English. The response must follow a **Pydantic JSON schema**, so it always parses.

The **score is not chosen by the AI.** A transparent formula calculates it from the AI's classifications and the nutrition table, so the same label always gets the same score, and the UI shows every point that was added or removed.

Personal alerts are recalculated each time you open a scan. If you add an allergy today, scans from last month warn you too.

### Scoring formula (start at 100, clamp to 0–100)

| Signal | Points |
|---|---|
| Each "avoid" ingredient (e.g. hydrogenated oil) | −12 (max −40) |
| Each "limit" ingredient (sugar, maida, palm oil…) | −4 (max −20) |
| Each beneficial whole-food ingredient | +2 (max +10) |
| Additives beyond the first three | −2 each (max −10) |
| Sugar / refined flour / fat among the first 3 ingredients | −4 each (max −8) |
| NOVA processing level 1 / 3 / 4 | +5 / −5 / −15 |
| Each red / amber / green traffic light | −7 / −3 / +2 |
| Fibre ≥ 3 g (≥ 6 g) per 100 g | +2 (+5) |
| Protein ≥ 10 g per 100 g | +3 |
| Trans fat > 0.2 g per 100 g | −10 |

The bands are 80–100 Excellent, 60–79 Good, 40–59 Fair, 20–39 Poor, 0–19 Very Poor.

## Features

- **Scanning:** take a photo with your phone camera, upload a file, or paste text. Photos are resized in the browser before upload. On the server they're checked by their actual content, straightened, stripped of EXIF/GPS data, and re-encoded.
- **Results:** score ring with breakdown, NOVA level, nutrition table, ingredient list with ratings and explanations, filter by rating, allergens ("contains" vs "may contain"), positives, concerns, advice and healthier swaps.
- **Health profile:** 14 allergens; vegan, vegetarian, Jain and halal diets; diabetes, hypertension, cholesterol, celiac, lactose intolerance, pregnancy, weight management and kidney disease; plus your own list of ingredients to avoid.
- **AI chat for each product:** answers stream in as they're written, take your profile into account, and are saved with the scan.
- **History:** search by name, brand or ingredient; filter saved scans or by rating; sort; load more.
- **Compare** two products side by side, and see trends on the **Insights** page.
- **Accounts:** Argon2id password hashing, a short-lived access token held in memory, and an httpOnly refresh cookie that rotates on each use (reusing an old one signs out every session). Also profile editing, password change and account deletion.
- **Safety and limits:** per-IP and per-user rate limits, daily scan and chat quotas (Gemini costs money), and other users' scans return 404 so they can't be found by guessing IDs. Errors have a consistent shape, security headers are set, and the API docs are at `/api/docs`.

**Stack:** Python 3.13, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL, google-genai, Pillow · React 19, TypeScript, Vite, Tailwind CSS v4, TanStack Query, Zustand, Recharts · pytest, Vitest, Playwright.

```
food-label-analyser/
├── backend/
│   ├── app/
│   │   ├── main.py            FastAPI app, error handlers, security headers
│   │   ├── config.py          settings (env vars, validated)
│   │   ├── models.py          SQLAlchemy models
│   │   ├── schemas.py         request/response validation
│   │   ├── security.py        Argon2, JWT, refresh-token rotation
│   │   ├── routers/           auth, me, scans, chat (SSE), stats
│   │   └── services/
│   │       ├── ai/            gemini.py (real), fake.py (tests only), schema.py, prompts.py
│   │       ├── scoring.py     transparent health score
│   │       ├── nutrition.py   FSA traffic lights
│   │       ├── personalize.py allergens + personal alerts
│   │       └── images.py      safe image handling
│   ├── alembic/               database migrations
│   └── tests/                 34 pytest tests
└── frontend/
    ├── src/pages/             Landing, Auth, Scan, Result, History, Compare, Insights, Profile
    ├── src/components/        Shell, Chat, UI kit
    └── e2e/                   Playwright journey (9 tests)
```

## Run it locally (macOS)

**You need:** Python 3.11+, Node 20+, PostgreSQL 14+ (Homebrew or Docker), and a **Gemini API key**.

1. **Get a Gemini key:** go to https://aistudio.google.com/apikey and choose *Create API key*. The free tier is enough for personal use.

2. **Create the database.** With the Homebrew Postgres you already run:
   ```bash
   psql postgres -c "CREATE ROLE foodde LOGIN PASSWORD 'foodde' CREATEDB;"
   psql postgres -c "CREATE DATABASE foodde OWNER foodde;"
   ```
   Or use Docker instead: `docker compose up -d`.

3. **Backend**
   ```bash
   cd backend
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r requirements-dev.txt
   cp .env.example .env
   ```
   Open `.env` (`open -e .env`), paste your key into `GEMINI_API_KEY=`, and set `JWT_SECRET` to the output of `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`. Then:
   ```bash
   alembic upgrade head
   uvicorn app.main:app --reload --port 8000
   ```
   The API runs at http://localhost:8000, with interactive docs at http://localhost:8000/api/docs.

4. **Frontend** (in a new terminal)
   ```bash
   cd frontend
   cp .env.example .env        # VITE_API_URL=http://localhost:8000
   npm install
   npm run dev
   ```
   Open http://localhost:5173, create an account, fill in your health profile, then scan a label.

**If Gemini returns an error:**
- `AI_AUTH`: the key is wrong.
- `AI_NO_MODEL`: your key can't use the configured model. Set `GEMINI_MODEL=gemini-2.5-flash`.
- `AI_RATE_LIMITED`: free-tier quota reached. Wait a minute.

## Tests

```bash
# backend: unit + API + mocked-Gemini tests (needs a test DB)
psql postgres -c "CREATE DATABASE foodde_test OWNER foodde;"
cd backend && pytest                      # 34 tests

# frontend
cd frontend && npm test                   # unit tests
npx playwright install chromium && npm run test:e2e   # 9-step browser journey
```

Automated tests use `AI_PROVIDER=fake`, a deterministic stand-in for Gemini, so they're free, offline and repeatable. The real Gemini client is tested against a mocked Google client: the request contains the image and the schema, unavailable models fall back to the next one, and 401/429/5xx errors map to clear messages. The app refuses to start with the fake provider when `ENV=production`.

## Deploy

- **Backend: Render.** Choose New → Blueprint, then pick this repo; `render.yaml` creates the API and Postgres. Set `GEMINI_API_KEY` and `CORS_ORIGINS=https://<your-app>.vercel.app`. Migrations run automatically before each deploy.
- **Frontend: Vercel.** Import the repo, set the root directory to `frontend`, and add `VITE_API_URL=https://foodde-api.onrender.com`.

## Disclaimer

FoodDE gives general nutrition information, not medical advice. AI can misread small print, so anyone with a severe allergy should always check the physical label.

## License

MIT
