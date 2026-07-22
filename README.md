# Kale

A multi-account **Google Calendar** integration for **Home Assistant** — a unified calendar
plus the ability to drive automations off your events.

## Screenshots

All your Google accounts in one grid, with per-calendar colors. The panel follows your Home
Assistant theme — light or dark, on desktop and mobile.

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/kale-desktop-light.png" alt="Kale panel on desktop in light theme — monthly calendar view across two Google accounts"></td>
    <td width="50%"><img src="docs/screenshots/kale-desktop-dark.png" alt="Kale panel on desktop in dark theme — monthly calendar view across two Google accounts"></td>
  </tr>
</table>

<p align="center">
  <img src="docs/screenshots/kale-mobile-light.png" width="270" alt="Kale panel on mobile in light theme">
  &nbsp;&nbsp;
  <img src="docs/screenshots/kale-mobile-dark.png" width="270" alt="Kale panel on mobile in dark theme">
</p>

**Filtered calendars** turn a saved search into its own `calendar.*` entity you can automate on —
build it with live matching, then point a native Home Assistant trigger at it:

<p align="center">
  <img src="docs/screenshots/kale-filtered-light.png" width="820" alt="Kale filtered-calendar builder: a saved search on the Work calendar for events whose title contains 'meeting', producing the entity calendar.kale_work_meetings, with a live preview of the next matching events">
</p>

## What it does

- **Multiple Google accounts** — connect as many as you like; each is a config entry.
- **Efficient sync** — incremental sync (sync tokens) via [`gcal_sync`](https://github.com/allenporter/gcal_sync), ~2 min default; changes flow both ways (read + create/delete write-back).
- **Calendar entities** — one `calendar.*` per Google calendar, in HA's built-in Calendar dashboard, editable there (create/delete), and usable with HA's native calendar triggers.
- **Filtered calendars** — saved searches (by title/keyword, busy-only, your RSVP, event type, …) that become their own `calendar.kale_<name>` entities.
- **Kale panel** — a sidebar panel (calendar / accounts / filtered-calendar builder) that follows your HA theme.

## Install (HACS custom repository)

1. HACS → ⋮ → **Custom repositories** → add `https://github.com/xinuc/kale`, category **Integration**.
2. Install **Kale**, then restart Home Assistant.

(Or copy `custom_components/kale/` into your HA config's `custom_components/` and restart.)

## One-time Google setup

Because Kale is self-hosted, you provide your own Google OAuth credentials once (a self-hosted
app can't safely ship shared ones). In [Google Cloud](https://console.cloud.google.com/):

1. Create a project and **enable the Google Calendar API**.
2. **Google Auth Platform → Audience:** set publishing status to **In production**
   (Workspace accounts can use **Internal**). This avoids Google expiring your sign-in every 7 days.
3. **Clients:** create an OAuth client of type **Web application**. Under **Authorized redirect URIs**
   add this URL **exactly as written** — it is *not* your own instance address:

   ```
   https://my.home-assistant.io/redirect/oauth
   ```

   Then copy the Client ID + Secret. Home Assistant relays the Google sign-in through
   `my.home-assistant.io`, which hands the result back to your instance — so registering your own
   address (Nabu Casa, Tailscale, or a LAN URL) causes **`Error 400: redirect_uri_mismatch`**.
4. In HA: **Settings → Devices & services → Add integration → Kale**, paste the Client ID/Secret,
   and sign in with Google. Repeat the sign-in for each account.

> **Prefer not to route through `my.home-assistant.io`?** Remove the **My Home Assistant** integration;
> Home Assistant then uses `https://<your-instance>/auth/external/callback` as the redirect URI (note
> the path — `/auth/external/callback`, not `/redirect/oauth`). Register *that* in Google instead.

## Using it: automate off event titles

Kale exposes calendars; **Home Assistant's native calendar trigger provides the offset**
("minutes before/after"). Example — remind you 30 minutes before any event with "school" in the title:

1. In the **Kale** panel → *Filtered calendars* → **New**: name `School`, *Title contains* `school`.
   This creates `calendar.kale_school` containing only matching events.
2. Create an automation:

   ```yaml
   triggers:
     - trigger: calendar
       entity_id: calendar.kale_school
       event: start
       offset: "-00:30:00"        # 30 minutes before
   actions:
     - action: notify.mobile_app_yourphone
       data:
         message: "Starting soon: {{ trigger.calendar_event.summary }}"
   ```

## Development

- Python matches your HA (3.13+). Dependency pinned to `gcal-sync==8.0.0` — the exact version HA
  core's built-in Google integration ships on current releases (2026.2–2026.7), to avoid a
  shared-environment conflict. **Re-check this at HA upgrades:** when core bumps `gcal-sync`
  (the `dev` branch is already on 9.1.0), bump this pin to match.
- Run the tests:
  ```bash
  pip install -r requirements-dev.txt
  pytest -q
  ```
  The suite exercises setup, multi-account, event write, filtered calendars, the WebSocket API,
  the config flow (incl. the full OAuth handshake), and diagnostics — against a real Home
  Assistant instance with a mocked Google API.
- CI runs HACS validation, Hassfest, and the tests (`.github/workflows/`).
- **Not yet verified:** the panel's rendering (needs a live HA), the real Google OAuth handshake
  end-to-end, and in-place event editing (create/delete work; edit is a delete + recreate for now).

## Roadmap

M1 sync chain · M2 multi-account + write · M3 filtered calendars · M4 panel · **M5 hardening** — done.
Next: real brand icon, submit to HACS default, week/day panel views, in-place event update.

### Publishing to the HACS default store (later)

Custom-repo install works today. For default-store discoverability: add repo topics + description,
publish a GitHub **release**, ensure the HACS Action + Hassfest checks pass, then open a PR to
[`hacs/default`](https://github.com/hacs/default) (review takes weeks). Add real brand images at
`custom_components/kale/brand/icon.png` (see that folder's README).

## License

MIT.
