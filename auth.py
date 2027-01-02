import base64
import binascii
import json
import os
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException
from supabase import Client, ClientOptions, SupabaseException, create_client

load_dotenv(Path(__file__).with_name(".env"))
router = APIRouter()


def is_public_key(key: str) -> bool:
    if key.startswith("sb_publishable_"):
        return True
    try:
        payload = key.split(".")[1]
        decoded = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        return isinstance(decoded, dict) and decoded.get("role") == "anon"
    except (IndexError, ValueError, binascii.Error):
        return False


def auth_client() -> Iterator[Client]:
    url = os.getenv("SUPABASE_URL", "").strip()
    key = os.getenv("SUPABASE_KEY", "").strip()
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or not is_public_key(key):
        raise HTTPException(503, "Configure Supabase with an HTTPS URL and a publishable or anon key")
    try:
        client = create_client(url, key, options=ClientOptions(
            persist_session=False, auto_refresh_token=False
        ))
    except SupabaseException:
        raise HTTPException(503, "Invalid Supabase configuration") from None
    try:
        yield client
    finally:
        client.auth.close()
