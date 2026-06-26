# Water Monitoring System — Full Update Summary

A complete list of everything changed across all the recent updates.

## LOGIN PAGE
- Redesigned to a single centered glassmorphism card (removed the left
  branding panel with the fake 248 gauge / stat cards / trend chart).
- Animated water background: gradient, waves, glowing orbs, floating
  particles.
- Logo moved into the card header with a gentle float animation.
- Input icons (username/password) darkened so they're clearly visible.
- "Welcome back" pill removed (you hadn't logged in yet).
- Show/hide password (eye toggle), Remember Me, Forgot Password links.
- Light / Dark / Auto theme picker (Falcon-style) on every auth page.

## BRANDING
- ALL school references removed (no BSU / Batangas / Lipa / Campus /
  University anywhere in templates, JS, Python, or SVGs).
- New clean water-only logo (droplet + monitoring pulse line + wave on a
  blue gradient) in three sizes: logo.svg, logo-badge.svg, logo-mark.svg.
- Sidebar brand: "WATER MONITORING / Consumption dashboard".
- All "Live" / "real-time" wording removed from the visible UI.

## DASHBOARD LAYOUT
- 6 KPI cards (Falcon-style, 3×2 grid): Today's Usage, Total This Month,
  Latest Reading, Average Daily Use, Above Average Days, Devices Online —
  each with an inline sparkline / mini-visual.
- Topbar rebuilt as a 3-column grid so the clock is perfectly centered.
- Sidebar collapses to an icon rail on desktop (with hover tooltips) and
  becomes an off-canvas drawer on mobile — content reflows, no empty gap.
- Removed the duplicate Admin Panel button (kept the sidebar one).
- Removed the Device Controls section (Set IP and Set Baseline) — Set IP
  isn't needed in the push model, and baseline is now in Edit Submeter.

## SUBMETERS (fully scalable)
- KPIs, chart, meter ring, AND reports all switch per-submeter.
- Adding a 3rd / 4th / Nth submeter works automatically (dynamic data
  buckets) — no code changes needed.
- "+ Add Submeter" with auto-suggested next code, validation, loading state.
- "Edit current submeter" — change name, location, baseline; delete option.
- Active-submeter badge shown on the Consumption chart, Consumption
  Overview header, and the Reports page so you always know which submeter
  you're viewing.
- Location label shows as a sub-line under each submeter name + tooltip.
- Switching submeter B (or C, D…) now correctly drives that submeter's
  chart, KPIs, ring, and reports.

## METER RING (ESP capture display)
- The captured photo fills the ring and stays until the next capture.
- Removed the on-image timestamp overlay so the photo is unobstructed.
- The "Next Capture" time shows in the heading above the ring instead.
- Ring refreshes to the correct submeter's latest image on switch.

## REPORTS
- Daily / Monthly / Yearly chosen from the sidebar (the Reports button
  now navigates AND moves the blue highlight).
- Removed the redundant Report Type buttons from the reports page.
- Each report type shows ONLY its matching date input (daily=date,
  monthly=month, yearly=year).
- Reports are per-submeter automatically.
- Scrollable Consumption (m³) chart — every daily bar stays readable; the
  chart scrolls horizontally for long ranges.

## NOTIFICATIONS
- Header bell with live unread badge + dropdown panel (color-coded by
  severity), polling every 20 s for real-time alerts.
- Auto-alerts: OCR failure, below-baseline, backwards reading, abnormal
  spike, device offline (>10 h), and new access requests.
- Toasts pop for new alerts (with first-poll de-spam) + login success/error.
- Admin → Notification History (mark read, mark all, send test).
- Role-aware: admins see everything; regular users only see operational
  (reading/ESP) alerts, NOT admin tasks like access requests.
- Fixed notification timestamps (were showing "8h ago" for fresh alerts —
  a UTC-vs-local timezone bug, now corrected).

## ROLE-BASED ACCESS (RBAC)
- Non-admins see only: Dashboard, Reports, Submeters, Sign out.
- Add Submeter / Edit Submeter / Admin Panel hidden for non-admins.
- showPage() guard redirects non-admins away from the admin page.
- Every admin API route is @admin_required (enforced server-side too).

## ADMIN PANEL
- Clock absolutely centered.
- Logout works from the admin page (calls confirmLogout directly).

## BACKEND
- New Notification model + /api/notifications API (list, history,
  mark-read, mark-all, test) with device-offline sweep.
- Submeter PUT (edit name/location/baseline) + DELETE endpoints.
- Access-request notification created on new user registration.
- Resend AND Brevo email wired for password-reset OTP (HTTPS API on
  port 443 — Railway blocks SMTP).
- 4-layer reading validation: below-baseline, backwards (1.5 m³
  tolerance), forward-spike, and fallback-to-previous so bad OCR never
  corrupts totals.

## READING SAFETY (your "no backwards" concern)
- Backwards guard: a reading lower than the previous is rejected (meter
  can only count up), keeping the previous good value.
- Spike guard: an impossibly large jump up is rejected.
- Below-baseline guard: readings under the meter's baseline are rejected.
- Fallback: any rejected reading keeps the previous value (no gaps, no
  corruption).
- Note: a 1.5 m³ tolerance absorbs minor OCR fluctuation — fine for meters
  reading in m³; tell me if your meter reads tiny whole numbers and needs
  it tighter.

## DEPLOYMENT
- DEPLOYMENT.md: full Railway + PostgreSQL guide with every environment
  variable (DATABASE_URL, SECRET_KEY, ESP32_UPLOAD_KEY, OPENAI_API_KEY,
  OCR_MODEL, RESEND_* / BREVO_*) and ESP32 flashing steps.
- ESP firmware: PRODUCTION (8-hour interval, captures once on boot) and
  TEST (1-minute interval) builds, both with the rvalue compile error
  fixed and clear serial logging.
