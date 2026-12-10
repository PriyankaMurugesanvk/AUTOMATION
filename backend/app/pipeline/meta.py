"""Publish the carousel to Instagram and Facebook through the Meta Graph API (replaces the Graph API nodes)."""
import json
import logging
import time

import httpx

from ..config import get_settings

log = logging.getLogger(__name__)


class MetaClient:
    """Defaults to the tech news account; pass token and IDs to post to another account (PG360)."""

    def __init__(self, token: str | None = None, ig_id: str | None = None, page_id: str | None = None) -> None:
        s = get_settings()
        token = token if token is not None else s.meta_access_token
        self.ig_id = ig_id if ig_id is not None else s.instagram_business_account_id
        self.page_id = page_id if page_id is not None else s.facebook_page_id
        self.base = f"https://graph.facebook.com/{s.graph_api_version}"
        self.client = httpx.Client(timeout=120, headers={"Authorization": f"Bearer {token}"})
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

    def linked_instagram(self) -> dict | None:
        """The Instagram business account linked to the Page, or None if it is not linked yet."""
        return self._call(
            "GET", self.page_id, params={"fields": "name,instagram_business_account{id,username}"}
        ).get("instagram_business_account")

    def instagram_stats(self, limit: int = 20) -> dict:
        """Likes and comments for recent posts, plus shares, saves, reach and views when the token
        has instagram_manage_insights."""
        posts = self._call(
            "GET", f"{self.ig_id}/media",
            params={"fields": "id,caption,timestamp,permalink,media_type,media_url,thumbnail_url,like_count,comments_count",
                    "limit": limit},
        )["data"]
        missing = None
        for p in posts:
            p["title"] = (p.pop("caption", "") or "").split("\n", 1)[0]
            p["image"] = p.pop("thumbnail_url", None) or p.pop("media_url", None)
            if missing:
                continue
            try:
                metrics = self._call("GET", f"{p['id']}/insights", params={"metric": "reach,saved,shares,views"})["data"]
                p.update({m["name"]: m["values"][0]["value"] for m in metrics})
            except RuntimeError as e:
                if "(#10)" not in str(e):
                    raise
                missing = "instagram_manage_insights"
        return {"posts": posts, "missing_permission": missing}

    def facebook_stats(self, limit: int = 20) -> dict:
        """Reactions, comments and shares for recent Page posts (needs pages_read_user_content)."""
        try:
            posts = self._call(
                "GET", f"{self.page_id}/published_posts", token=self.page_token,
                params={"fields": "id,message,created_time,permalink_url,full_picture,shares,"
                                  "reactions.summary(true).limit(0),comments.summary(true).limit(0)",
                        "limit": limit},
            )["data"]
        except RuntimeError as e:
            if "(#10)" not in str(e):
                raise
            return {"posts": [], "missing_permission": "pages_read_user_content"}
        return {
            "posts": [{
                "id": p["id"],
                "title": (p.get("message") or "").split("\n", 1)[0],
                "timestamp": p["created_time"],
                "permalink": p.get("permalink_url"),
                "image": p.get("full_picture"),
                "reactions": p.get("reactions", {}).get("summary", {}).get("total_count", 0),
                "comments": p.get("comments", {}).get("summary", {}).get("total_count", 0),
                "shares": p.get("shares", {}).get("count", 0),
            } for p in posts],
            "missing_permission": None,
        }

    def _wait_until_ready(self, container_id: str, timeout: int = 120) -> None:
        """Instagram downloads and processes each image first; publishing before that fails."""
        deadline = time.monotonic() + timeout
        while True:
            status = self._call("GET", container_id, params={"fields": "status_code"}).get("status_code")
            if status == "FINISHED":
                return
            if status in ("ERROR", "EXPIRED"):
                raise RuntimeError(f"Instagram could not process media {container_id}: {status}")
            if time.monotonic() > deadline:
                raise RuntimeError(f"Instagram was still processing media {container_id} after {timeout}s")
            time.sleep(3)

    def publish_instagram(self, image_urls: list[str], caption: str) -> dict:
        children = [
            self._call("POST", f"{self.ig_id}/media", data={"image_url": u, "is_carousel_item": "true"})["id"]
            for u in image_urls
        ]
        for child in children:
            self._wait_until_ready(child)
        container = self._call(
            "POST", f"{self.ig_id}/media",
            data={"media_type": "CAROUSEL", "children": ",".join(children), "caption": caption},
        )["id"]
        self._wait_until_ready(container)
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

    def publish_instagram_image(self, image_url: str, caption: str) -> dict:
        container = self._call("POST", f"{self.ig_id}/media", data={"image_url": image_url, "caption": caption})["id"]
        self._wait_until_ready(container)
        post_id = self._call("POST", f"{self.ig_id}/media_publish", data={"creation_id": container})["id"]
        permalink = self._call("GET", post_id, params={"fields": "permalink"}).get("permalink", "")
        return {"post_id": post_id, "permalink": permalink}

    def publish_facebook_image(self, image_url: str, caption: str) -> dict:
        token = self.page_token
        r = self._call("POST", f"{self.page_id}/photos", token=token, data={"url": image_url, "caption": caption})
        post_id = r.get("post_id") or r["id"]
        permalink = self._call("GET", post_id, token=token, params={"fields": "permalink_url"}).get("permalink_url", "")
        return {"post_id": post_id, "permalink": permalink}
