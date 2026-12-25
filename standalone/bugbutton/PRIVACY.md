# What a bug report holds

Nothing is sent until you press **Send report**, and there is no such button unless the app has an upload address. **Close** keeps the capture on the device, unsent; **Delete** and **Delete all** remove it. Without an address, a report leaves only if you copy, download or share it.

| Field | What is in it | Why it is needed |
|---|---|---|
| `schema` | Format number | So the report can be read |
| `id` | Date, time (UTC) and 4 random characters | Names the report and stops duplicates |
| `time` | When the button was pressed | Orders reports, matches them to a build |
| `app`, `version` | App name and version | Which code to fix |
| `platform` | web, android or python | Which code to fix |
| `note` | What you typed | It is the bug report |
| `state` | What the app's `getState` returns | Reproduces the failing step. The app must return no personal data |
| `actions` | Last 20 steps the app logged | How you got there |
| `logs` | Web: last 30 errors and warnings, failed requests without their query. Python: logged steps and the crash. Android: none | The error itself |
| `device` | Web: browser family and screen small/medium/large. Android: Android version number, screen small/large. Python: Python version, system name, script file name, crash trace | Reproducing layout and version bugs |
| `seed` | Only if the app supplies one | Replays a game deal |
| `capture_errors` | Parts that could not be captured | So a missing part is not mistaken for the bug |
| `truncated` | Parts that were cut for size | Same |
| Picture | **Off unless the app sets `picture`** | For bugs you can only see |
| Page copy (web) | **Off unless the app sets `pageCopy` (layout and labels) or `pageText` (all text)** | For layout bugs |

**Removed automatically from text:** passwords, keys and tokens in known forms, email addresses, numbers of 10 or more digits such as phone numbers, logins inside web addresses, and home folder names.

**Not caught automatically:** names, street addresses, amounts, message text, or anything else an app puts in `state`, `log`, its console lines or an error message, and whatever you type. The app's developer must keep those out.

**Also true:** not sent are device or advertising ids, location, contacts, environment variables and command arguments. The upload server sees your network address to limit abuse and does not store it in the report. Copies saved by older versions of the button still hold what those collected.

Words used: **Sent** only when the upload server says it stored the report. **Download started** and **Share** mean a copy, not a send.
