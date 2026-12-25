# Adding the bug button to an app

Copy the files you need into your app's repo so it builds on its own.

## The most important rule: screens with personal data

A bug report is about the software, but it can carry whatever is on screen to GitHub. **Every app with a profile, settings, account or "my details" screen must deal with this before shipping the button.**

Example: a report raised on a profile screen could carry salary or contact details into a report about the software. Switch capture off for such screens, then check that none of the values appears in a saved report.

Every field, and why it is there, is listed in [PRIVACY.md](PRIVACY.md).

| Part of a report | Default | What you must do |
|---|---|---|
| Picture | **Off** | Set `picture: true` (web or Android) only if screens hold nothing personal, and mark those that do with `isPrivate` |
| Web page copy | **Off** | `pageCopy: true` adds layout and labels only; `pageText: true` adds all visible text, for apps with no personal data |
| `getState`, `log`, console lines | Whatever you give or print | Send field names, never values: `{ filled: ['salary', 'notice'] }` |
| The typed note | Sent as typed, emails and long numbers removed | Nothing to do |

Names-only is not a guarantee: a heading or button that itself contains a name ("Hello, Asha") is kept. A WebView app must set the web `isPrivate`, which also stops the bridge screenshot. **Check it:** report a bug on that screen, then search `report.json`, `page.html` and the picture for each real value. None may appear.

## Before any account or token exists

You can add the button today. It saves reports and says they are not sent; nothing pretends to be delivered.

| App | What the person sees | How you get the reports |
|---|---|---|
| Web, `endpoint: ''` | "Cannot send from here. Copy or download it." | **Download reports** or **Copy report**, then `python3 tools/pull.py bug-reports-<app>.json` |
| Android (native or WebView), no address | "Cannot send from here: no upload address is set. Use Share." on native screens; WebView apps follow their `endpoint` | **Share**, or `adb` (below) |
| Python | Nothing is shown; files are written | `~/.bugreports/<app>/` |

## What the buttons do

| Button | When shown | Does |
|---|---|---|
| Send report | An upload address is set | The only thing that sends. Off while the report is completely empty |
| Close | Always | Keeps the capture and any note on the device. Sends nothing |
| Copy report | No address, or a WebView app | Puts the report text on the clipboard |
| Download reports | Web without the Android bridge | A file for `pull.py` |
| Share | Android; a WebView app only with an address | Sends the zip through a chat app |
| Delete, Delete all | Saved reports list (web); in the box (Android) | Press twice. Cannot be undone |

## Rules for every app

- **Test builds only.** Leave the button out of release builds. Exception: where the owner asks for it in a release build. With no upload address, its users cannot send you anything; they can only copy, download or share.
- **App name:** short, letters, digits, `-` or `_` (e.g. `myapp`). It chooses the folder and the private repo, so it must match a key in the relay's `REPOS`.
- **`getState` returns only what the reporting person may see.** No other users' data, no passwords. It should return plain data.
- **What gets removed:** anything stored under a name containing `key`, `token`, `secret`, `password`, `cookie` or `authorization`, even if harmless, and common token formats in text. Screenshots and visible page text are **not** scrubbed.
- **Where reports go:** nowhere until you give an address (`endpoint`). Without one they stay on the device. **A new app name is rejected until the owner adds it: show them [SETUP.md](SETUP.md), "Adding another app".**
- **Pause and resume** are your own functions. Leave them empty if the app cannot pause.

| Your app | Use | Screenshot | Sends to the relay |
|---|---|---|---|
| Web page | `web/bugbutton.js` + `bugbutton-core.js` | Page copy; a picture only if you supply one | Yes |
| Android, own screens | `android/bugbutton` | Yes | Yes |
| Android WebView | Both | Yes, through the bridge | Through your own code |
| Python script | `python/bugbutton.py` | No | No: collect with `tools/pull.py` |

## Web page

Copy **both** `web/bugbutton.js` and `web/bugbutton-core.js` into the same folder, and serve both (an app with its own server or an asset list must add the second file). Include only `bugbutton.js`: it loads the other, and keeps `start` and `log` calls made while it does. If you bundle files or your page forbids added scripts, include `bugbutton-core.js` first, then `bugbutton.js`. Replace both together.

```html
<script src="bugbutton.js"></script>
<script>
  BugButton.start({
    app: 'myapp',
    version: '1.0.0',
    endpoint: '',                    // later: 'https://<relay address>/report'
    getState: () => ({ screen: currentScreen, score }),
    pause: () => {},
    resume: () => {},
    screenshot: async () => null,    // optional: return a base64 PNG
    isPrivate: () => false,          // true on screens showing personal data
    picture: false                   // true only if no screen holds personal data
  });
  BugButton.log('move_sent', { id: 7 });   // call at each meaningful action
</script>
```

- Load it after your app's own script. The button is a small bug icon in the bottom right corner (32px to look at, 48px to touch); `Ctrl+Shift+B` also opens it. To move it, style `[data-bugbutton-host]::part(button)`.
- The last 20 actions are kept, plus console errors and warnings, uncaught errors and failed `fetch` calls.
- Unsent reports are all kept; past 10, the oldest lose their screenshots. They are sent again on reload, when back online, or with the next report. No timer.
- A report over 2 MB, or refused as too large, is marked failed, kept, and never re-sent. **Download reports** still includes it.
- The page copy keeps names only unless you set `pageText: true` (see the first section).
- A WebView may ignore downloads: there, use the Android bridge and **Share**.

## Android app (native screens)

Needs `minSdk 26`, `compileSdk 36`, Java 17, Android Gradle plugin 9.3.3. No AndroidX.

`settings.gradle.kts`:

```kotlin
include(":bugbutton")
project(":bugbutton").projectDir = file("<where you copied android/bugbutton>")
```

Root `build.gradle.kts`, beside the Android plugin lines: `kotlin("jvm") version "2.4.21" apply false`.
App module: `debugImplementation(project(":bugbutton"))`, with the code below in the `debug` source set (or `implementation` plus a `FLAG_DEBUGGABLE` check).

```kotlin
val store = BugStore(File(filesDir, BugFileProvider.DEFAULT_ROOT_DIR))
val bugs = BugButton.attach(
    this, store,
    BugButtonConfig(
        app = "myapp", version = "1.0.0",
        endpoint = "",                       // later: "https://<relay address>/report"
        getState = { mapOf("screen" to currentScreen) },
    ),
)
bugs.log("move_sent", mapOf("id" to "7"))
```

- Call `attach` in each Activity that should show the button, after `setContentView`.
- To use `Ctrl+Shift+B`, pass key events to `bugs.handleKeyEvent(event)`.
- If you set an `endpoint`, the app needs `<uses-permission android:name="android.permission.INTERNET" />`; the library does not add it.
- The library adds its own private file provider for **Share**.

## Android app that shows a web page (WebView)

The web script draws the button; the Android library adds the screenshot and **Share**. Do not also call `BugButton.attach`.

```kotlin
BugWeb.attach(activity, webView, store)   // before the page loads
```

- **Share** is shown only when the page is served from `http://127.0.0.1` and `endpoint` is your own route there.
- Do not attach the bridge to a WebView that can open other people's sites.
- To collect reports on the phone, add a route on your app's own server (e.g. `POST /bugs`) that takes the multipart text fields `report`, `screenshot` (optional) and `page` (optional), limits the body to 2 MB, calls `store.save(report, screenshot, page)`, and answers 2xx **only if it saved**. Set the web `endpoint: '/bugs'`. The page then says "Saved on the receiving device, not uploaded yet". It says "Sent" only when the reply is JSON with `"delivered": true`, which the relay sends and your route must not.
- To forward them to GitHub, call `store.upload("https://<relay address>/report")` on a background thread. It returns how many were sent and how many remain.

## Python script

```python
import bugbutton

bugbutton.install(app="myscript", version="1.0.0", get_state=lambda: {"step": step})
bugbutton.log("opened_file", {"name": "demo.txt"})
bugbutton.report("totals look wrong")      # a report you raise yourself
```

Copy `python/bugbutton.py` beside your script. Crashes are recorded automatically, in the main thread and in other threads (not in child processes or `asyncio` tasks whose errors you never collect). Reports are written to `~/.bugreports/myscript/` and are never uploaded. Environment variables and arguments are included; values under secret-looking names, `--password x` style arguments and logins inside addresses are removed. Other secrets are not recognised, so check a report before sharing it.

## Getting reports to your computer

A debug Android app on a connected phone:

```bash
mkdir -p /tmp/pull-bugs && adb exec-out run-as <application id> tar c files/bugreports | tar x -C /tmp/pull-bugs
```

```bash
python3 tools/pull.py /tmp/pull-bugs/files/bugreports/<app name>
```

`pull.py` also takes a `.zip` received through **Share** and the `.json` from **Download reports**. Give it the folder for one app, not `bugreports` itself.

## Ways it goes wrong

| Symptom | Cause | Do |
|---|---|---|
| Button cannot be pressed while a pop-up is open | A modal dialog blocks everything behind it | On a keyboard use `Ctrl+Shift+B`; on phones close the pop-up first |
| Button covers a control | A 48px icon sits bottom right | Move it: `[data-bugbutton-host]::part(button)` (web) |
| "the upload token has expired or was refused" | The GitHub token ran out | New token, [SETUP.md](SETUP.md) B and C |
| "the report repository was not found" | `REPOS` typo, or the token cannot see the repo | SETUP B3 and C3 |
| "the upload server does not know this app" | `app` is not a key in `REPOS` | Add it, or fix the name |
| "cannot reach the upload server" | Offline, wrong address, or relay deleted | Open `<address>/report` in a browser: it should answer `method not allowed` |
| "too large to send" | Huge picture or page | Kept on the device; get it with Download or Share |
| "Saved on the receiving device, not uploaded yet" | Your `/bugs` route has it; GitHub does not | Call `store.upload` |
| App stays paused | `pause` without a matching `resume` | Supply both |

## After adding it, check

1. The button appears and does not cover a control.
2. Press it and close: nothing is sent. Press it, type a note, **Send report**: you see "Sent", "Saved on the receiving device" or the reason it was not sent.
3. Open `report.json`: the state is right and holds nothing private.
4. With a phone, confirm the screenshot shows the screen you were on.

## Checked and not checked

Checked: unit tests (JavaScript, Python, Android storage), Kotlin compiles, web button open and save in a desktop browser at phone width.
Not checked: anything on a phone, the native Android button, the WebView screenshot and Share bridge, the relay against real Cloudflare and GitHub.

Keep one copy of the button and fix faults there, so every app gets the fix.
