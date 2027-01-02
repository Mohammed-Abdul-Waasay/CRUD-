import base64
import binascii
import json
import os
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, SecretStr, field_validator
from supabase import AuthApiError, AuthError, Client, ClientOptions, SupabaseException, create_client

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
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
        or parsed.username
        or not is_public_key(key)
    ):
        raise HTTPException(503, "Configure Supabase with the HTTPS project URL and a publishable or anon key")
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


class Credentials(BaseModel):
    email: str = Field(min_length=1)
    password: SecretStr

    @field_validator("email")
    @classmethod
    def require_email(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Email is required")
        return value.strip()

    @field_validator("password")
    @classmethod
    def require_password(cls, value: SecretStr) -> SecretStr:
        if not value.get_secret_value().strip():
            raise ValueError("Password is required")
        return value


def auth_failure(error: AuthError, status: int, detail: str) -> HTTPException:
    upstream = getattr(error, "status", None)
    if upstream == 429:
        return HTTPException(429, "Too many authentication requests")
    if isinstance(error, AuthApiError) and upstream is not None and 400 <= upstream < 500:
        return HTTPException(status, detail)
    return HTTPException(503, "Supabase authentication is unavailable")


@router.post("/auth/signup", status_code=201, summary="Create a Supabase account")
def signup(data: Credentials, client: Client = Depends(auth_client)):
    try:
        result = client.auth.sign_up({
            "email": data.email, "password": data.password.get_secret_value()
        })
    except AuthError as error:
        raise auth_failure(error, 400, "Signup rejected by Supabase") from None
    if result.user is None:
        raise HTTPException(502, "Supabase did not return a user")
    return result.user


@router.post("/auth/login", summary="Get access and refresh tokens")
def login(data: Credentials, response: Response, client: Client = Depends(auth_client)):
    try:
        result = client.auth.sign_in_with_password({
            "email": data.email, "password": data.password.get_secret_value()
        })
    except AuthError as error:
        raise auth_failure(error, 401, "Invalid login credentials") from None
    if result.session is None:
        raise HTTPException(401, "Invalid login credentials")
    response.headers["Cache-Control"] = "no-store"
    return {
        "access_token": result.session.access_token,
        "refresh_token": result.session.refresh_token,
    }


bearer = HTTPBearer(auto_error=False, bearerFormat="JWT")


def access_token(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> str:
    if credentials is None or len(credentials.credentials.split()) != 1:
        raise HTTPException(401, "Access token required", headers={"WWW-Authenticate": "Bearer"})
    return credentials.credentials.strip()


@router.get("/public/info")
def public_info():
    return {"message": "Welcome stranger! This info is public."}



def verify_user(client: Client, token: str):
    try:
        result = client.auth.get_user(token)
    except AuthError as error:
        raise auth_failure(error, 401, "Invalid or expired token") from None
    if result is None or result.user is None:
        raise HTTPException(401, "Invalid or expired token")
    return result.user


def profile_data(user):
    return {"id": user.id, "email": user.email, "created_at": user.created_at}


def current_user(token: str = Depends(access_token), client: Client = Depends(auth_client)):
    return verify_user(client, token)


@router.get("/protected/profile", summary="Read your profile")
def profile(user=Depends(current_user)):
    return profile_data(user)


@router.get("/protected/dashboard", summary="Open the protected dashboard")
def dashboard(user=Depends(current_user)):
    return {"message": "Welcome to your dashboard", "user_id": user.id}


@router.post("/auth/logout", status_code=204, summary="Revoke this session's refresh token")
def logout(
    user=Depends(current_user),
    token: str = Depends(access_token),
    client: Client = Depends(auth_client),
):
    try:
        # The SDK's stateless sign-out uses the caller's JWT, not a service-role key.
        client.auth.admin.sign_out(token, scope="local")
    except AuthError as error:
        raise auth_failure(error, 401, "Invalid or expired token") from None
    return Response(status_code=204)
