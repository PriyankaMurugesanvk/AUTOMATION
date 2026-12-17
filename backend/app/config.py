from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    auto_post: bool = False
    timezone: str = "Asia/Kolkata"

    meta_access_token: str = ""
    instagram_business_account_id: str = "17841433054069724"
    facebook_page_id: str = "1275229762342033"
    graph_api_version: str = "v21.0"

    sarvam_api_key: str = ""
    sarvam_model: str = "sarvam-105b-conversations"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.1-flash-lite"

    dailydev_token: str = ""

    cloudinary_cloud_name: str = "daeznsmqt"
    # With a key and secret, photos are uploaded to Cloudinary instead of fetched by URL
    cloudinary_api_key: str = ""
    cloudinary_api_secret: str = ""
    # Gemini model that checks a picture really shows what the story is about.
    # gemini-3.5-flash judges better but its free tier allows only 20 checks a day
    vision_model: str = "gemini-3.1-flash-lite"
    brand_name: str = "BEUP.DATEBRO"
    brand_handle: str = "@beup_datebro"

    google_client_secret_file: str = "client_secret.json"
    google_token_file: str = "google_token.json"
    google_sheet_id: str = ""
    google_sheet_tab: str = "Posts"
    notify_email: str = ""

    wikimedia_contact: str = ""

    # PG360 company account: its own Meta token and IDs, so it can never post to the tech news account.
    # AI, Cloudinary and Google settings above are shared.
    pg360_auto_post: bool = False
    pg360_meta_access_token: str = ""
    pg360_facebook_page_id: str = "1566955163157397"
    pg360_instagram_business_account_id: str = ""
    pg360_brand_handle: str = "@pg360_official"
    pg360_sheet_tab: str = "PG360 Posts"
    # Success and failure emails for every PG360 post, sent from the PG360 Gmail account's own login
    # (python -m app.google_login --pg360). Without that token they fall back to the main login.
    pg360_notify_email: str = "pg360software@gmail.com"
    pg360_google_token_file: str = "pg360_google_token.json"

    # LinkedIn company page. Posting is on once the app keys and a login (python -m app.linkedin_login) exist.
    linkedin_client_id: str = ""
    linkedin_client_secret: str = ""
    linkedin_org_id: str = "109887453"
    linkedin_token_file: str = "linkedin_token.json"
    # Lets GitHub Actions log in without the token file (the refresh token lasts a year)
    linkedin_refresh_token: str = ""
    # LinkedIn API version (YYYYMM). Older versions are tried if this one is not live.
    linkedin_version: str = "202611"

    def path(self, name: str) -> Path:
        p = Path(name)
        return p if p.is_absolute() else BACKEND_DIR / p


@lru_cache
def get_settings() -> Settings:
    return Settings()
