# Brand images

Kale provides brand images two ways:

1. **Locally**, in [`custom_components/kale/brand/`](../../custom_components/kale/brand/). Since Home
   Assistant **2026.3** these are served by HA's brands proxy at
   `/api/brands/integration/kale/icon.png` and appear on HA's **Integrations page, device pages, and
   config flow** automatically — no submission required.

2. **On the central CDN**, via [`home-assistant/brands`](https://github.com/home-assistant/brands).
   **This is what the HACS "Downloads" listing uses.** HACS does not yet fall back to the local proxy
   (tracked in hacs/integration [#5171](https://github.com/hacs/integration/issues/5171) and
   [#5223](https://github.com/hacs/integration/issues/5223)), so until `kale` is in the brands repo,
   the HACS store row shows an "icon not available" placeholder even though the icon is correct in HA
   itself.

## Fixing the HACS icon — submit to home-assistant/brands

Submission-ready, spec-compliant files are in [`custom_integrations/kale/`](custom_integrations/kale/):

| File | Size | Notes |
|------|------|-------|
| `icon.png` | 256×256 | square, transparent, trimmed |
| `icon@2x.png` | 512×512 | square, transparent, trimmed |

Steps:

1. Fork <https://github.com/home-assistant/brands>.
2. Copy the `custom_integrations/kale/` folder from here into the fork at the same path.
3. Commit and open a PR. Brands CI checks dimensions, trimming, and PNG optimization.
4. After merge + CDN propagation (allow some time), the icon appears in HACS. Clear the HACS/browser
   cache if it lingers.

Notes:

- **No `logo.png` submitted** — the repo's `brand/logo.png` has a baked-in dark background, which the
  brands spec discourages (it prefers transparent, trimmed logos). An icon-only submission is valid.
- **No `dark_icon.png` needed** — the green leaf reads on both light and dark backgrounds.
