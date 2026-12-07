"""One-time Google login for Sheets and Gmail. Run from the backend folder: python -m app.google_login

The OAuth client must allow the redirect URI http://localhost:8765/ (Google Cloud console >
APIs & Services > Credentials > your OAuth client > Authorized redirect URIs).
"""
from google_auth_oauthlib.flow import InstalledAppFlow

from .config import get_settings
from .pipeline.google_services import SCOPES

PORT = 8765


def main() -> None:
    s = get_settings()
    flow = InstalledAppFlow.from_client_secrets_file(str(s.path(s.google_client_secret_file)), SCOPES)
    creds = flow.run_local_server(port=PORT, access_type="offline", prompt="consent")
    s.path(s.google_token_file).write_text(creds.to_json(), encoding="utf-8")
    print("Saved", s.path(s.google_token_file))


if __name__ == "__main__":
    main()
