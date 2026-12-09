# Tech News Automation (Python + React)

A code version of the n8n workflow `Tech News Automation - Complete (All-in-One)`.

- **backend/**: Python (FastAPI). Fetches the news, has the AI write and fact-check 5 stories, builds the Cloudinary slides, posts to Instagram and Facebook, logs to the Google Sheet and sends the email. Posts on a schedule at 9 AM and 5 PM IST.
- **frontend/**: React dashboard. Shows each run step by step with its slides, caption and stories, and the posted log from the Sheet. Lets you run a preview (no posting) or publish now.

## n8n node → library

| n8n | Python |
|---|---|
| Schedule triggers, "When n8n Starts" catch-up | `APScheduler` (`app/scheduler.py`) |
| RSS Read nodes, daily.dev HTTP nodes | `feedparser` + `httpx` (`pipeline/feeds.py`) |
| Sanitize + Dedupe + Select | `pipeline/select.py` |
| Sarvam / Gemini HTTP nodes, Parse + Validate, Apply Fact-Check | `httpx` + `tenacity` for Sarvam, `google-genai` for Gemini (`pipeline/ai.py`) |
| Find Wikipedia Photo | `httpx` (`pipeline/images.py`) |
| Build Cloudinary Slide URL, Add Cover and Closing Slides | `pipeline/slides.py` (editorial style: full-colour photos, yellow brand tag, red buttons, white story panel) |
| Meta Graph HTTP nodes | `httpx` (`pipeline/meta.py`) |
| Google Sheets, Gmail nodes | `gspread`, `google-api-python-client` (`pipeline/google_services.py`) |
| Post Failure Alert workflow | failure email in `pipeline/runner.py` |
| (n8n editor) | FastAPI + React dashboard |

React side: Vite, `@tanstack/react-query` (data and live polling), Tailwind CSS, `lucide-react` icons, `date-fns`.

## Setup

### Backend
```powershell
cd backend
py -3.13 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env      # then fill in the keys
```

Keys in `.env`: `META_ACCESS_TOKEN`, `SARVAM_API_KEY`, `GEMINI_API_KEY`, `DAILYDEV_TOKEN`
(the same values as the n8n credentials).

Google login (Sheets + Gmail), once:
1. Copy the OAuth client JSON into `backend/client_secret.json`.
2. In Google Cloud console, add `http://localhost:8765/` to that client's **Authorized redirect URIs**.
3. Run `.venv\Scripts\python -m app.google_login` and sign in. This saves `google_token.json`.

Start the API:
```powershell
.venv\Scripts\uvicorn app.main:app --port 8000
```

### Frontend
```powershell
cd frontend
npm install
npm run dev
```
Open http://localhost:5173.

Or run `start.bat` to start both.

## Run on GitHub Actions (no laptop needed)
`.github/workflows/post-tech-news.yml` posts at 9 AM and 5 PM IST on GitHub's servers.

1. Push this folder to a **private** GitHub repo (`.gitignore` keeps `.env` and tokens out).
2. Repo → Settings → Secrets and variables → Actions → add: `META_ACCESS_TOKEN`, `SARVAM_API_KEY`,
   `GEMINI_API_KEY`, `DAILYDEV_TOKEN`, `GOOGLE_SHEET_ID`, `NOTIFY_EMAIL`, and `GOOGLE_TOKEN_JSON` (the full
   contents of `backend/google_token.json` after running `python -m app.google_login` once on the laptop).
3. Actions tab → "Post tech news" → Run workflow → `preview` to test. The slides and caption are in the run log
   and in the `run-…` artifact.
4. Switch off n8n and keep `AUTO_POST=false` on the laptop, so only GitHub posts.

Command line: `python -m app.cli preview | scheduled | publish`.

## Posting safety
- `AUTO_POST=false` by default, so nothing posts on a schedule. **Switch n8n off before you set `AUTO_POST=true`**, or both will post.
- **Preview** in the dashboard runs everything except posting, the Sheet log and the email.
- **Publish now** asks for confirmation, and the API refuses to publish without `confirm: true`.
- Run history is saved in `backend/data/runs.json`.
