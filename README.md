# Dexcom API Integration

Python scripts to authenticate with the Dexcom API via OAuth 2.0 and retrieve CGM data.

## Setup

**1. Clone / download the project and activate the virtual environment:**

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

**2. Add your credentials to `.env`:**

```
DEXCOM_CLIENT_ID=your_client_id
DEXCOM_CLIENT_SECRET=your_client_secret
```

Get these from [developer.dexcom.com](https://developer.dexcom.com) after registering your app.

**3. Register the redirect URI in the Dexcom developer portal:**

```
http://localhost:8080/callback
```

---

## Usage

### Step 1 — Authenticate

```bash
python dexcom_auth.py
```

This will:
- Open your browser to the Dexcom login page
- Wait for the OAuth callback on `localhost:8080`
- Exchange the authorisation code for tokens
- Save `DEXCOM_ACCESS_TOKEN` and `DEXCOM_REFRESH_TOKEN` to `.env`

### Step 2 — Fetch data

```bash
python dexcom_data.py
```

Prints glucose readings, devices, and logged events to the terminal.

---

## Files

| File | Purpose |
|------|---------|
| `dexcom_auth.py` | OAuth 2.0 flow + token refresh |
| `dexcom_data.py` | API data retrieval |
| `.env` | Credentials and tokens (never commit this) |
| `requirements.txt` | Python dependencies |

---

## Available data functions (`dexcom_data.py`)

| Function | Description |
|----------|-------------|
| `get_glucose_readings(hours)` | Estimated glucose values (EGVs) |
| `get_calibrations(hours)` | Calibration events |
| `get_devices()` | Registered Dexcom sensors |
| `get_events(hours)` | Meals, insulin, exercise logs |

Tokens are refreshed automatically when expired.

---

## Environment variables

| Variable | Description |
|----------|-------------|
| `DEXCOM_CLIENT_ID` | App client ID from Dexcom developer portal |
| `DEXCOM_CLIENT_SECRET` | App client secret |
| `DEXCOM_ACCESS_TOKEN` | OAuth access token (auto-saved after auth) |
| `DEXCOM_REFRESH_TOKEN` | OAuth refresh token (auto-saved after auth) |

---

## Sandbox vs Production

The scripts default to the **sandbox** environment. To switch to production, change `BASE_URL` in both files:

```python
BASE_URL = "https://api.dexcom.com"  # production
```

---

## Security

- Never commit `.env` to version control — add it to `.gitignore`
- Access tokens expire after **30 minutes**; refresh tokens are long-lived
