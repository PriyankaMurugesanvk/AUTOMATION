"""Publish the carousel to Instagram and Facebook through the Meta Graph API (replaces the Graph API nodes)."""
import json
import logging
import time

import httpx

from ..config import get_settings

log = logging.getLogger(__name__)


class MetaClient:
    def __init__(self) -> None:
        s = get_settings()
        self.ig_id = s.instagram_business_account_id
        self.page_id = s.facebook_page_id
        self.base = f"https://graph.facebook.com/{s.graph_api_version}"
        self.client = httpx.Client(timeout=120, headers={"Authorization": f"Bearer {s.meta_access_token}"})
        self._page_token: str | None = None

    def close(self) -> None:
        self.client.close()

    def _call(self, method: str, path: str, token: str | None = None, **kwargs) -> dict:
        headers = {"Authorization": f"Bearer {token}"} if token else None
        r = self.client.request(method, f"{self.base}/{path}", headers=headers, **kwargs)
        data = r.json()
        if not r.is_success or "error" in data:
            raise RuntimeError(f"Meta {path}: {json.dumps(data.get('error', data))}")
        return data

    @property
    def page_token(self) -> str:
        if self._page_token is None:
            self._page_token = self._call("GET", self.page_id, params={"fields": "access_token"})["access_token"]
        return self._page_token

    def check(self) -> dict:
        """Read-only check that the token can see the Page and the Instagram account."""
        page = self._call("GET", self.page_id, params={"fields": "name"})
        ig = self._call("GET", self.ig_id, params={"fields": "username"})
        return {"facebook_page": page.get("name"), "instagram": ig.get("username")}

    def publish_instagram(self, image_urls: list[str], caption: str) -> dict:
        children = [
            self._call("POST", f"{self.ig_id}/media", data={"image_url": u, "is_carousel_item": "true"})["id"]
            for u in image_urls
        ]
        time.sleep(3)  # let the item containers finalize
        container = self._call(
            "POST", f"{self.ig_id}/media",
            data={"media_type": "CAROUSEL", "children": ",".join(children), "caption": caption},
        )["id"]
        post_id = self._call("POST", f"{self.ig_id}/media_publish", data={"creation_id": container})["id"]
        permalink = self._call("GET", post_id, params={"fields": "permalink"}).get("permalink", "")
        return {"post_id": post_id, "permalink": permalink}

    def publish_facebook(self, image_urls: list[str], caption: str) -> dict:
        token = self.page_token
        photo_ids = [
            self._call("POST", f"{self.page_id}/photos", token=token, data={"url": u, "published": "false"})["id"]
            for u in image_urls
        ]
        post_id = self._call(
            "POST", f"{self.page_id}/feed", token=token,
            data={"message": caption, "attached_media": json.dumps([{"media_fbid": i} for i in photo_ids])},
        )["id"]
        permalink = self._call("GET", post_id, token=token, params={"fields": "permalink_url"}).get("permalink_url", "")
        return {"post_id": post_id, "permalink": permalink}
