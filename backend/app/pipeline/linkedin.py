"""Post an image with a caption to a LinkedIn company page (Posts API + Images API).

Needs a LinkedIn app with the Community Management API and a login made with
`python -m app.linkedin_login`. The access token lasts 60 days; it is renewed from the refresh
token (1 year) whenever it is close to expiring, so nobody has to log in again until then.
"""
import json
import logging
import re
import time

import httpx

from ..config import get_settings

log = logging.getLogger(__name__)

API = "https://api.linkedin.com/rest"
TOKEN_URL = "https://www.linkedin.com/oauth/v2/accessToken"
SCOPES = ["w_organization_social", "r_organization_social", "rw_organization_admin"]


def is_configured() -> bool:
    s = get_settings()
    return bool(s.linkedin_client_id and s.linkedin_client_secret
                and (s.linkedin_refresh_token or s.path(s.linkedin_token_file).exists()))


def save_token(data: dict) -> dict:
    """Keep the token with absolute expiry times, so the next run knows when to refresh."""
    s = get_settings()
    now = int(time.time())
    token = {
        "access_token": data["access_token"],
        "expires_at": now + int(data.get("expires_in", 0)),
        "refresh_token": data.get("refresh_token", ""),
        "refresh_expires_at": now + int(data.get("refresh_token_expires_in", 0)) if data.get("refresh_token") else 0,
    }
    s.path(s.linkedin_token_file).write_text(json.dumps(token, indent=1), encoding="utf-8")
    return token


def access_token() -> str:
    s = get_settings()
    path = s.path(s.linkedin_token_file)
    token = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if token.get("access_token") and token.get("expires_at", 0) > time.time() + 3600:
        return token["access_token"]
    refresh = token.get("refresh_token") or s.linkedin_refresh_token
    if not refresh:
        raise RuntimeError("LinkedIn login expired. Run: python -m app.linkedin_login")
    r = httpx.post(TOKEN_URL, data={
        "grant_type": "refresh_token", "refresh_token": refresh,
        "client_id": s.linkedin_client_id, "client_secret": s.linkedin_client_secret,
    }, timeout=30)
    data = r.json()
    if "access_token" not in data:
        raise RuntimeError(f"LinkedIn could not renew the login ({data.get('error_description') or data}). "
                           "Run: python -m app.linkedin_login")
    data.setdefault("refresh_token", refresh)
    return save_token(data)["access_token"]


def _versions(start: str):
    """The configured YYYYMM version, then up to 11 earlier months (LinkedIn retires old ones)."""
    y, m = int(start[:4]), int(start[4:6])
    for _ in range(12):
        yield f"{y}{m:02d}"
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)


def escape(text: str) -> str:
    """LinkedIn's "little text" format reserves these characters; hashtags get its hashtag template."""
    text = re.sub(r"([\\|{}@\[\]()<>*_~])", r"\\\1", text)
    return re.sub(r"#(\w+)", r"{hashtag|\\#|\1}", text)


class LinkedInClient:
    def __init__(self) -> None:
        s = get_settings()
        self.author = f"urn:li:organization:{s.linkedin_org_id}"
        self.version = s.linkedin_version
        self.client = httpx.Client(timeout=120, headers={
            "Authorization": f"Bearer {access_token()}", "X-Restli-Protocol-Version": "2.0.0",
        })

    def close(self) -> None:
        self.client.close()

    def _call(self, method: str, path: str, **kwargs) -> httpx.Response:
        for version in _versions(self.version):
            r = self.client.request(method, f"{API}/{path}", headers={"LinkedIn-Version": version}, **kwargs)
            if r.status_code == 426 or "NONEXISTENT_VERSION" in r.text or "VERSION_MISSING" in r.text:
                continue  # that version is not live (yet, or any more): try the month before
            self.version = version
            if not r.is_success:
                raise RuntimeError(f"LinkedIn {path}: {r.status_code} {r.text[:300]}")
            return r
        raise RuntimeError("LinkedIn rejected every API version tried; set LINKEDIN_VERSION to a current YYYYMM")

    def check(self) -> dict:
        org = self._call("GET", f"organizations/{get_settings().linkedin_org_id}").json()
        return {"linkedin_page": org.get("localizedName"), "linkedin_page_id": org.get("id")}

    def publish_image(self, image_url: str, caption: str) -> dict:
        upload = self._call("POST", "images?action=initializeUpload",
                            json={"initializeUploadRequest": {"owner": self.author}}).json()["value"]
        picture = httpx.get(image_url, timeout=120, follow_redirects=True)
        picture.raise_for_status()
        httpx.put(upload["uploadUrl"], content=picture.content, timeout=120,
                  headers={"Authorization": self.client.headers["Authorization"]}).raise_for_status()
        r = self._call("POST", "posts", json={
            "author": self.author,
            "commentary": escape(caption),
            "visibility": "PUBLIC",
            "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [], "thirdPartyDistributionChannels": []},
            "content": {"media": {"id": upload["image"]}},
            "lifecycleState": "PUBLISHED",
            "isReshareDisabledByAuthor": False,
        })
        post_id = r.headers.get("x-restli-id", "")
        return {"post_id": post_id, "permalink": f"https://www.linkedin.com/feed/update/{post_id}/" if post_id else ""}
