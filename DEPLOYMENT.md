# Water Monitoring System — Deployment Guide

Complete step-by-step for deploying to **Railway** with **PostgreSQL**,
wiring up **OpenAI** meter reading, **Resend or Brevo** password-reset email,
and flashing the **ESP32-CAM**.

---

## PART 1 — Railway environment variables (the full list)

In Railway: open your project → your service → **Variables** tab → add each
of these. Variables marked **REQUIRED** must be set or that feature won't work.

### Core (REQUIRED)
| Variable | Value | Notes |
|---|---|---|
| `DATABASE_URL` | *(auto)* | Railway sets this automatically when you add a PostgreSQL plugin. Do **not** type it yourself. The app auto-converts `postgres://` → `postgresql://`. |
| `SECRET_KEY` | a long random string | Used to sign login sessions. Generate one: run `python -c "import secrets; print(secrets.token_hex(32))"` and paste the result. |
| `ESP32_UPLOAD_KEY` | a secret string you choose | The ESP32 must send this exact value to upload images. Pick something like `wm-esp-9f3k2j8x`. **This same value goes into the firmware** (see Part 4). |

### OpenAI meter reading (REQUIRED for OCR)
| Variable | Value | Notes |
|---|---|---|
| `OPENAI_API_KEY` | `sk-...` | Your paid OpenAI key. Get it at https://platform.openai.com/api-keys |
| `OCR_MODEL` | `gpt-4o` | Optional. The vision model used to read the meter. Defaults to a sensible model if omitted; `gpt-4o` is a good balance of cost/accuracy. |

### Password-reset email — pick ONE provider

**Option A — Resend (recommended, simplest)**
| Variable | Value | Notes |
|---|---|---|
| `RESEND_API_KEY` | `re_...` | From https://resend.com/api-keys |
| `RESEND_SENDER_EMAIL` | e.g. `noreply@yourdomain.com` | Must be a verified sender/domain on Resend. Until you verify a domain, Resend only delivers to your own signup email — fine for a demo. |
| `RESEND_SENDER_NAME` | `Water Monitoring` | Optional display name. |

**Option B — Brevo (300 emails/day free)**
| Variable | Value | Notes |
|---|---|---|
| `BREVO_API_KEY` | `xkeysib-...` | From https://app.brevo.com/settings/keys/api |
| `BREVO_SENDER_EMAIL` | a verified sender on Brevo | |
| `BREVO_SENDER_NAME` | `Water Monitoring` | Optional. |

> The app tries Resend first, then Brevo, then SMTP. Set only the provider you use.
> **Railway blocks outbound SMTP ports** (25/465/587) on most plans, which is
> exactly why we use Resend/Brevo's HTTPS API (port 443) instead.

### Not needed on Railway
- `PORT` — Railway sets this automatically.
- `SMTP_*` — only for local dev or non-Railway hosts (Railway blocks SMTP).

---

## PART 2 — Deploy the web app to Railway

1. **Push your code to GitHub** (or GitLab). Make sure the project root has
   `app.py`, `requirements.txt`, and `Procfile`.
2. In Railway: **New Project → Deploy from GitHub repo** → pick your repo.
3. Add the database: **New → Database → PostgreSQL**. Railway auto-injects
   `DATABASE_URL` into your service.
4. Go to the service **Variables** tab and add everything from Part 1.
5. Railway auto-builds and deploys. Watch the **Deploy Logs**. You want to see
   the app start without errors and the database tables get created.
6. Open the **Settings → Networking → Generate Domain** to get your public URL
   (e.g. `https://watermonitoring.up.railway.app`). **Copy this URL** — the
   ESP32 needs it.

> The app calls `db.create_all()` on startup, so all tables (including the new
> `notifications` table) are created automatically the first time it boots
> against the Postgres database. No manual migration needed.

---

## PART 3 — First login & changing default accounts

The database seeds two default accounts on first run:
- `admin` / `admin123`  (administrator)
- `boss` / `boss`       (administrator)

**Change these immediately before real use.** Log in as `admin`, go to
**Admin Panel → User Management**, and either delete the defaults after
creating your own admin, or change their passwords.

---

## PART 4 — Flash the ESP32-CAM

The firmware is `watermeter_esp32.ino` (Arduino IDE).

1. **Open the file in Arduino IDE.** Install board support for **AI Thinker
   ESP32-CAM** (Boards Manager → "esp32" by Espressif).
2. **Edit the top configuration block:**
   ```cpp
   const char* WIFI_SSID = "YourWiFiName";
   const char* WIFI_PASS = "YourWiFiPassword";
   const char* API_BASE_URL = "https://watermonitoring.up.railway.app";  // your Railway URL
   const char* API_KEY = "wm-esp-9f3k2j8x";   // MUST match ESP32_UPLOAD_KEY on Railway
   const int   SUBMETER_ID = 1;               // which submeter this camera is
   ```
   - `API_BASE_URL` = the public Railway domain from Part 2, step 6 (no trailing slash).
   - `API_KEY` = the **exact** value you set for `ESP32_UPLOAD_KEY` on Railway.
   - `SUBMETER_ID` = the submeter's database id. The first submeter is `1`.
     If you add a second submeter in the dashboard, give that camera the new id.
3. **Board settings:** Board = "AI Thinker ESP32-CAM", Partition Scheme =
   "Huge APP (3MB No OTA)", PSRAM = "Enabled".
4. **Connect the camera via an FTDI/USB-TTL adapter**, hold IO0→GND to enter
   flash mode, click Upload, release IO0 and press reset when done.
5. Open Serial Monitor (115200 baud) to confirm it connects to WiFi and
   uploads. It captures **every 8 hours** (3× per day) and retries 3× on
   failure.

### How the capture flow works (push model)
1. ESP32-CAM photographs the meter every 8 hours.
2. It POSTs the JPEG to `POST /api/esp32/image-upload` with headers
   `X-Api-Key: <ESP32_UPLOAD_KEY>` and `X-Submeter-ID: <id>`.
3. The server saves the image, then sends it to **OpenAI** which reads the
   digits and returns the meter value.
4. The reading is validated (rejected if lower than the previous reading),
   stored, and the dashboard updates automatically — the captured image
   appears in the ring and stays there until the next capture.

---

## PART 5 — Verifying everything works

1. **Login** — go to your Railway URL, sign in as admin.
2. **Submeter** — the sidebar shows Submeter A. Add more via **+ Add Submeter**.
3. **Manual capture test** — if your ESP32 is online, the ring fills with the
   photo and the OCR reading appears. (No timestamp is drawn on the image.)
4. **Password reset email** — on the login page click **Forgot password?**,
   enter a registered email, and confirm the 6-digit code arrives.
5. **Notifications** — Admin Panel → **Send test** under Notification History,
   and confirm the header bell shows it. Register a new account and confirm an
   "access request" notification appears.

---

## Quick env-var checklist (copy/paste into Railway)

```
DATABASE_URL            (auto from PostgreSQL plugin — do not set manually)
SECRET_KEY              <random 64-char hex>
ESP32_UPLOAD_KEY        <your secret, also in firmware>
OPENAI_API_KEY          sk-...
OCR_MODEL               gpt-4o
RESEND_API_KEY          re_...           (if using Resend)
RESEND_SENDER_EMAIL     noreply@yourdomain.com
RESEND_SENDER_NAME      Water Monitoring
# — or, if using Brevo instead of Resend —
BREVO_API_KEY           xkeysib-...
BREVO_SENDER_EMAIL      verified@sender.com
BREVO_SENDER_NAME       Water Monitoring
```
