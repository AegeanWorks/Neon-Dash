# Asset Manifest

Assets listed here are offered under the Aegean Game License 1.1 (AGL-1.1) as part of the game.
Assets not listed remain proprietary: they may be used only to play the game and may not be
extracted, redistributed or included in a mod without a grant.

| Path or pattern | Type | Rights holder | License | Notes |
|---|---|---|---|---|
| `assets/logo.svg`, `assets/social-preview.svg` | vector art | AegeanWorks | AGL-1.1 | Generated branding candidates |
| `evidence/neon-dash-*.png` | screenshots | AegeanWorks | AGL-1.1 | Headless frame captures (start, gameplay, zone, hunter, Warden, victory, game over) |
| `evidence/neon-dash-*.json` | frame reports | AegeanWorks | AGL-1.1 | Render metadata paired with each screenshot |
| `evidence/neon-dash-loop.wav` | audio | AegeanWorks | AGL-1.1 | Deterministic 16-step soundtrack rendered by `scripts/music.py` |
| `evidence/replays/*.json` | replay data | AegeanWorks | AGL-1.1 | Player action logs; generated per run |
| `LICENSES/LicenseRef-AGL-1.1.txt` | license text | AegeanWorks | AGL-1.1 | Canonical license copy |

Runtime state under `saves/` and AIKit memory under `.aikit/` are not game assets and are excluded.
