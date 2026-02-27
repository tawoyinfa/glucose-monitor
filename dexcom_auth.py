import os
import re
import webbrowser
import requests
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, urlencode
from dotenv import load_dotenv
from pathlib import Path

load_dotenv()

ENV_PATH = Path(__file__).parent / ".env"


def _save_tokens_to_env(access_token: str, refresh_token: str):
    """Write/update DEXCOM_ACCESS_TOKEN and DEXCOM_REFRESH_TOKEN in .env."""
    content = ENV_PATH.read_text() if ENV_PATH.exists() else ""

    for key, value in [("DEXCOM_ACCESS_TOKEN", access_token), ("DEXCOM_REFRESH_TOKEN", refresh_token)]:
        pattern = rf"^{key}=.*$"
        replacement = f"{key}={value}"
        if re.search(pattern, content, flags=re.MULTILINE):
            content = re.sub(pattern, replacement, content, flags=re.MULTILINE)
        else:
            content += f"\n{replacement}"

    ENV_PATH.write_text(content)
    print(f"Tokens saved to {ENV_PATH}")

# ── Configuration ────────────────────────────────────────────────────────────
CLIENT_ID     = os.environ.get("DEXCOM_CLIENT_ID", "YOUR_CLIENT_ID")
CLIENT_SECRET = os.environ.get("DEXCOM_CLIENT_SECRET", "YOUR_CLIENT_SECRET")
REDIRECT_URI  = "http://localhost:8080/callback"
SCOPE         = "offline_access"

# Swap to "api.dexcom.com" for production
BASE_URL = "https://sandbox-api.dexcom.com"

# ── OAuth URLs ───────────────────────────────────────────────────────────────
AUTH_URL  = f"{BASE_URL}/v2/oauth2/login"
TOKEN_URL = f"{BASE_URL}/v2/oauth2/token"


# ── Step 1: Local callback server ────────────────────────────────────────────
class _CallbackHandler(BaseHTTPRequestHandler):
    auth_code = None
    error     = None

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path != "/callback":
            self._respond(404, b"Not found")
            return

        params = parse_qs(parsed.query)

        if "error" in params:
            _CallbackHandler.error = params["error"][0]
            self._respond(200, b"Authorization failed. You can close this tab.")
        elif "code" in params:
            _CallbackHandler.auth_code = params["code"][0]
            self._respond(200, b"Authorization successful! You can close this tab.")
        else:
            self._respond(400, b"Missing code parameter.")

    def _respond(self, status: int, body: bytes):
        self.send_response(status)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass  # suppress default server logs


def _wait_for_callback() -> str:
    """Start a one-shot local server and block until the callback arrives."""
    server = HTTPServer(("localhost", 8080), _CallbackHandler)
    print("Waiting for OAuth callback on http://localhost:8080/callback …")
    server.handle_request()
    server.server_close()

    if _CallbackHandler.error:
        raise RuntimeError(f"OAuth error from Dexcom: {_CallbackHandler.error}")
    if not _CallbackHandler.auth_code:
        raise RuntimeError("No authorization code received.")

    return _CallbackHandler.auth_code


# ── Step 2: Open browser for user authorization ──────────────────────────────
def get_authorization_url() -> str:
    params = {
        "client_id":     CLIENT_ID,
        "redirect_uri":  REDIRECT_URI,
        "response_type": "code",
        "scope":         SCOPE,
    }
    return f"{AUTH_URL}?{urlencode(params)}"


# ── Step 3: Exchange auth code for tokens ────────────────────────────────────
def exchange_code_for_tokens(auth_code: str) -> dict:
    response = requests.post(
        TOKEN_URL,
        data={
            "client_id":     CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "code":          auth_code,
            "grant_type":    "authorization_code",
            "redirect_uri":  REDIRECT_URI,
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        timeout=10,
    )
    response.raise_for_status()
    return response.json()


# ── Step 4: Refresh access token ─────────────────────────────────────────────
def refresh_access_token(refresh_token: str) -> dict:
    response = requests.post(
        TOKEN_URL,
        data={
            "client_id":     CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "refresh_token": refresh_token,
            "grant_type":    "refresh_token",
            "redirect_uri":  REDIRECT_URI,
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        timeout=10,
    )
    response.raise_for_status()
    tokens = response.json()
    _save_tokens_to_env(tokens["access_token"], tokens.get("refresh_token", ""))
    return tokens


# ── Main flow ─────────────────────────────────────────────────────────────────
def authenticate() -> dict:
    """
    Full OAuth flow:
      1. Open browser → user logs in and authorises
      2. Catch the callback code on localhost
      3. Exchange code for access + refresh tokens
    Returns the token dict from Dexcom.
    """
    url = get_authorization_url()
    print(f"Opening browser for Dexcom authorisation …\n{url}\n")
    webbrowser.open(url)

    auth_code = _wait_for_callback()
    print(f"Received authorization code: {auth_code[:8]}…")

    tokens = exchange_code_for_tokens(auth_code)
    print("Token exchange successful.")
    return tokens


if __name__ == "__main__":
    tokens = authenticate()

    access_token  = tokens["access_token"]
    refresh_token = tokens.get("refresh_token", "")

    _save_tokens_to_env(access_token, refresh_token)

    print("\n── Tokens ──────────────────────────────────")
    print(f"Access token:  {access_token[:20]}…")
    print(f"Refresh token: {refresh_token[:20]}…")
    print(f"Expires in:    {tokens.get('expires_in')} seconds")
    print(f"Token type:    {tokens.get('token_type')}")
