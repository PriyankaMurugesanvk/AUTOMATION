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

## PG360 company account
A second, separate posting stream for **PG360** (Instagram `@pg360_official`, Facebook Page `PG360`,
id `1566955163157397`): one single-image post at **10 AM** and one at **6 PM IST**.

- What gets posted (`app/pg360/calendar.py`): greetings on festival / national days (10 AM slot), otherwise
  10 AM rotates daily tip → feature spotlight → security spotlight, and 6 PM rotates product update → security.
  No topic repeats within 14 days. Lunar festival dates (`LUNAR_GREETINGS`) must be updated each year.
- Content comes only from `app/pg360/knowledge.py` (copied from the PG360 Client Overview and Security PDFs).
  The AI sees one topic at a time; a post with numbers not in the facts, or a roadmap item without its
  "Coming soon / Planned / In development" status, is rejected.
- Image: `app/pg360/card.py`, Cloudinary, in the brochure colours (rust for product, teal for security).
- Log: the `PG360 Posts` tab of the same Google Sheet (created automatically).

Setup:
1. PG360 Instagram must be a Business account linked to the PG360 Facebook Page.
2. Graph API Explorer → permissions `pages_show_list, pages_read_engagement, pages_manage_posts,
   pages_manage_metadata, pages_read_user_content, instagram_basic, instagram_content_publish,
   instagram_manage_insights, instagram_manage_comments, business_management` → Generate token (pick PG360 and
   pg360_official) → Access Token Debugger → Extend. Put it in `backend/.env` as `PG360_META_ACCESS_TOKEN`.
3. `python -m app.cli pg360 check` → copy the printed `instagram_business_account_id` to
   `PG360_INSTAGRAM_BUSINESS_ACCOUNT_ID`.
4. `python -m app.cli pg360 preview --type feature` (also `daily`, `security`, `update`, `greeting`) and check the image.
5. GitHub: add secrets `PG360_META_ACCESS_TOKEN`, `PG360_INSTAGRAM_BUSINESS_ACCOUNT_ID` (the shared secrets are
   already there). Run "Post PG360" with `check`, then `preview`. Turn on the schedule with the repository
   **variable** `PG360_AUTO_POST=true` (Settings → Secrets and variables → Actions → Variables).

## Posting safety
- `AUTO_POST=false` by default, so nothing posts on a schedule. **Switch n8n off before you set `AUTO_POST=true`**, or both will post.
- **Preview** in the dashboard runs everything except posting, the Sheet log and the email.
- **Publish now** asks for confirmation, and the API refuses to publish without `confirm: true`.
- Run history is saved in `backend/data/runs.json`.
