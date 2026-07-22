# Brand assets

Home Assistant 2026.3+ lets a custom integration ship its own brand images here,
so `icon.png` / `logo.png` show up in the UI without a PR to `home-assistant/brands`.

Add:

- `icon.png` — square, 1:1, between 128×128 and 256×256 px (plus optional `icon@2x.png` at 256–512).
- `logo.png` — landscape, optional.

Requirements: PNG, transparent background, and **not** Home Assistant branding.
(Binary assets aren't included in this scaffold — drop the real files in this folder.)
