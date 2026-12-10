"""One-time Google login for Sheets and Gmail. Run from the backend folder: python -m app.google_login

    python -m app.google_login          # main login: Sheets + Gmail (tech news, PG360 Sheet log)
    python -m app.google_login --pg360  # sign in as pg360software@gmail.com: send-only, for PG360 emails
    add --no-browser to only print the link, for signing in from a browser of your choice

The OAuth client must allow the redirect URI http://localhost:8765/ (Google Cloud console >
APIs & Services > Credentials > your OAuth client > Authorized redirect URIs).
"""
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from google_auth_oauthlib.flow import InstalledAppFlow

from .config import get_settings
from .pipeline.google_services import SCOPES, SEND_ONLY_SCOPES

PORT = 8765


def wait_for_code() -> str:
    """Serve on localhost until Google redirects back with ?code=. Browsers often open empty
    connections or ask for /favicon.ico first, which the stock helper mistakes for the reply."""
    result: dict = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 - http.server's name
            query = parse_qs(urlparse(self.path).query)
            if "code" in query or "error" in query:
                result.update({k: v[0] for k, v in query.items()})
                body = "Login finished. You can close this tab." if "code" in query else "Login was cancelled."
            else:
                body = "Waiting for Google..."
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *args):
            pass

    server = HTTPServer(("localhost", PORT), Handler)
    server.timeout = 1
    while not result:
        server.handle_request()
    server.server_close()
    if "error" in result:
        raise RuntimeError(f"Google login failed: {result['error']}")
    return result["code"]


def main() -> None:
    s = get_settings()
    pg360 = "--pg360" in sys.argv
    scopes, token_name = (SEND_ONLY_SCOPES, s.pg360_google_token_file) if pg360 else (SCOPES, s.google_token_file)
    flow = InstalledAppFlow.from_client_secrets_file(str(s.path(s.google_client_secret_file)), scopes)
    flow.redirect_uri = f"http://localhost:{PORT}/"
    extra = {"login_hint": s.pg360_notify_email} if pg360 else {}
    url, _ = flow.authorization_url(access_type="offline", prompt="consent", **extra)
    print("Open this link to sign in:", url, flush=True)
    if "--no-browser" not in sys.argv:
        webbrowser.open(url)
    flow.fetch_token(code=wait_for_code())
    s.path(token_name).write_text(flow.credentials.to_json(), encoding="utf-8")
    print("Saved", s.path(token_name))


if __name__ == "__main__":
    main()
