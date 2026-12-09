"""Upload story pictures to Cloudinary, so slides do not depend on Cloudinary fetching outside URLs."""
import hashlib
import logging
import time

import httpx

from ..config import get_settings

log = logging.getLogger(__name__)


def can_upload() -> bool:
    s = get_settings()
    return bool(s.cloudinary_api_key and s.cloudinary_api_secret)


def upload(url: str, client: httpx.Client) -> str | None:
    """Copy a picture into Cloudinary and return its Cloudinary URL. The same picture is stored once."""
    s = get_settings()
    params = {
        "overwrite": "false",
        "public_id": "news/" + hashlib.sha1(url.encode()).hexdigest()[:20],
        "timestamp": int(time.time()),
    }
    to_sign = "&".join(f"{k}={v}" for k, v in sorted(params.items())) + s.cloudinary_api_secret
    try:
        r = client.post(
            f"https://api.cloudinary.com/v1_1/{s.cloudinary_cloud_name}/image/upload",
            data={**params, "file": url, "api_key": s.cloudinary_api_key,
                  "signature": hashlib.sha1(to_sign.encode()).hexdigest()},
            timeout=60,
        )
        data = r.json()
    except (httpx.HTTPError, ValueError) as e:
        log.warning("Cloudinary upload failed for %s: %s", url, e)
        return None
    if "error" in data:
        log.warning("Cloudinary upload failed for %s: %s", url, data["error"].get("message"))
        return None
    return data["secure_url"]
