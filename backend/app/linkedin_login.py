"""One-time LinkedIn login for posting to the PG360 company page. Run from the backend folder:

    python -m app.linkedin_login               # opens the browser
    python -m app.linkedin_login --no-browser  # only prints the link

Sign in as an admin of the LinkedIn page. The LinkedIn app must list http://localhost:8765/ as an
Authorized redirect URL (developer portal > your app > Auth).
"""
import secrets
import sys
import webbrowser
from urllib.parse import urlencode

import httpx

from .config import get_settings
from .google_login import PORT, wait_for_code
from .pipeline.linkedin import SCOPES, TOKEN_URL, save_token

REDIRECT = f"http://localhost:{PORT}/"


def main() -> None:
    s = get_settings()
    if not (s.linkedin_client_id and s.linkedin_client_secret):
        raise SystemExit("Set LINKEDIN_CLIENT_ID and LINKEDIN_CLIENT_SECRET in backend/.env first.")
    url = "https://www.linkedin.com/oauth/v2/authorization?" + urlencode({
        "response_type": "code", "client_id": s.linkedin_client_id, "redirect_uri": REDIRECT,
        "state": secrets.token_urlsafe(16), "scope": " ".join(SCOPES),
    })
    print("Open this link to sign in:", url, flush=True)
    if "--no-browser" not in sys.argv:
        webbrowser.open(url)
    r = httpx.post(TOKEN_URL, data={
        "grant_type": "authorization_code", "code": wait_for_code(), "redirect_uri": REDIRECT,
        "client_id": s.linkedin_client_id, "client_secret": s.linkedin_client_secret,
    }, timeout=30)
    data = r.json()
    if "access_token" not in data:
        raise SystemExit(f"LinkedIn login failed: {data}")
    token = save_token(data)
    print("Saved", s.path(s.linkedin_token_file),
          "| refresh token:", "yes (valid 1 year)" if token["refresh_token"] else "no (log in again in 60 days)")


if __name__ == "__main__":
    main()
