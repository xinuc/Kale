# Kale

A multi-account **Google Calendar** integration for **Home Assistant** — a unified calendar
plus the ability to drive automations off your events.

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
3. **Clients:** create an OAuth client of type **Web application**, add the redirect URL
   `https://my.home-assistant.io/redirect/oauth`, and copy the Client ID + Secret.
4. In HA: **Settings → Devices & services → Add integration → Kale**, paste the Client ID/Secret,
   and sign in with Google. Repeat the sign-in for each account.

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

- Python matches your HA (3.13+). Dependency pinned to `gcal-sync==9.1.0` (the same version HA
  core's built-in Google integration ships, to avoid a shared-environment conflict).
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
