import os
import requests
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from dexcom_auth import refresh_access_token

load_dotenv()

BASE_URL = "https://sandbox-api.dexcom.com"  # swap to api.dexcom.com for production


def _headers() -> dict:
    token = os.environ.get("DEXCOM_ACCESS_TOKEN")
    if not token:
        raise RuntimeError("No access token found. Run dexcom_auth.py first.")
    return {"Authorization": f"Bearer {token}"}


def _get(endpoint: str, params: dict = None) -> dict:
    """Make an authenticated GET request, auto-refreshing the token if expired."""
    response = requests.get(
        f"{BASE_URL}{endpoint}",
        headers=_headers(),
        params=params,
        timeout=10,
    )

    if response.status_code == 401:
        print("Access token expired — refreshing …")
        stored_refresh = os.environ.get("DEXCOM_REFRESH_TOKEN")
        if not stored_refresh:
            raise RuntimeError("No refresh token found. Re-run dexcom_auth.py.")
        refresh_access_token(stored_refresh)
        load_dotenv(override=True)  # reload updated .env
        response = requests.get(
            f"{BASE_URL}{endpoint}",
            headers=_headers(),
            params=params,
            timeout=10,
        )

    response.raise_for_status()
    return response.json()


# ── Time helpers ─────────────────────────────────────────────────────────────
def _iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%S")

def _now_window(hours: int = 24) -> tuple[str, str]:
    end   = datetime.now(timezone.utc)
    start = end - timedelta(hours=hours)
    return _iso(start), _iso(end)


# ── Data endpoints ────────────────────────────────────────────────────────────
def get_glucose_readings(hours: int = 24) -> list[dict]:
    """Fetch estimated glucose values (EGVs) for the last N hours."""
    start, end = _now_window(hours)
    data = _get("/v3/users/self/egvs", params={"startDate": start, "endDate": end})
    return data.get("records", [])


def get_calibrations(hours: int = 24) -> list[dict]:
    """Fetch calibration events for the last N hours."""
    start, end = _now_window(hours)
    data = _get("/v3/users/self/calibrations", params={"startDate": start, "endDate": end})
    return data.get("records", [])


def get_devices() -> list[dict]:
    """Fetch the user's registered Dexcom devices."""
    start, end = _now_window(hours=24 * 30)  # devices endpoint needs a date range
    data = _get("/v3/users/self/devices", params={"startDate": start, "endDate": end})
    return data.get("records", [])


def get_events(hours: int = 24) -> list[dict]:
    """Fetch user-logged events (meals, exercise, insulin, health) for the last N hours."""
    start, end = _now_window(hours)
    data = _get("/v3/users/self/events", params={"startDate": start, "endDate": end})
    return data.get("records", [])


# ── Main ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("── Glucose readings (last 3 hours) ─────────────────")
    readings = get_glucose_readings(hours=3)
    if readings:
        for r in readings[:10]:  # show up to 10
            print(f"  {r['displayTime']}  {r['value']} {r.get('unit', 'mg/dL')}  trend: {r.get('trend', '-')}")
    else:
        print("  No readings found.")

    print("\n── Devices ──────────────────────────────────────────")
    devices = get_devices()
    if devices:
        for d in devices:
            print(f"  {d.get('displayDevice', d.get('model', 'Unknown'))}  SN: {d.get('lastUploadDate', '-')}")
    else:
        print("  No devices found.")

    print("\n── Events (last 24 hours) ───────────────────────────")
    events = get_events(hours=24)
    if events:
        for e in events:
            print(f"  {e.get('displayTime')}  type: {e.get('eventType')}  value: {e.get('value', '-')}")
    else:
        print("  No events found.")
