# Bug Button

## What it does
A "report a bug" button for your own apps: web, Android and Python. It saves a report (note, app state, recent actions, optional picture), removes common secrets, and never claims a send that did not happen. Optionally a small Cloudflare Worker files each report as an issue in your private GitHub repo.

## Works on
| Part | macOS | Windows |
|---|---|---|
| Web button, Python, pull script | tested (unit tests) | should work, not tested |
| Relay (Cloudflare Worker) | tested with fake GitHub only, never deployed from this copy | same |
| Android library | unit tests passed for the author's source; not rebuilt for this copy, and never tried on a phone | should work, not tested |

## You need
- Nothing extra for the web button or Python (3.9 or newer; standard library only).
- Node.js 20 or newer, only to run the JavaScript tests: https://nodejs.org (free, macOS and Windows installers).
- Android only: JDK 17, the Android SDK and Gradle (Android Gradle plugin 9.3.3, Kotlin 2.4.21).
- Upload only, both free: a Cloudflare account and a GitHub account with a fine-grained token. Numbered steps in [SETUP.md](SETUP.md). You type the token into Cloudflare yourself.

## Set up
Paste into your Claude Code:

> Read standalone/bugbutton/README.md, INTEGRATION.md and PRIVACY.md. Add the bug button to my app, asking first. Keep capture off on screens with personal data. Leave upload off unless I ask; if I do, walk me through SETUP.md and never ask me to paste a token into chat.

## Check it works
From this folder:
```bash
node --test web/*.test.js relay/*.test.mjs
python3 -m unittest discover -s python
python3 -m unittest discover -s tools
```
On Windows use `python`. Success: no failures.

## Parts
| Folder | Use |
|---|---|
| `web/` | include `bugbutton.js`, serve `bugbutton-core.js` beside it; `demo.html` shows it |
| `python/bugbutton.py` | `install(app=..., version=...)`; reports go to `~/.bugreports/<app>/` |
| `android/` | Kotlin library, no third-party runtime code (no Gradle wrapper script is included) |
| `relay/worker.js` | optional upload, `POST /report` only |
| `tools/pull.py` | unpacks downloaded or shared reports into `~/.bugreports/` |

The full list of what a report holds is in [PRIVACY.md](PRIVACY.md).

## If something breaks
See [CLAUDE.md](../../CLAUDE.md): fix small things and send a pull request, otherwise open an issue.
