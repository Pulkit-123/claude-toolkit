# Switch on bug report upload (about 5 to 10 minutes)

Result: a report sent to one web address is saved in your private GitHub repo and opens an issue there.

You need a GitHub account. First make a **private** repo for each app, for example `myapp-bug-reports`, with a README so it has a first commit. Below, `OWNER` is your GitHub username.

**Never paste the token into a chat, a file or a message.** It goes into one Cloudflare box only.

## A. Cloudflare: create the relay

1. Open <https://dash.cloudflare.com/sign-up>, create a free account and confirm the email they send.
2. In the left menu open **Workers & Pages**.
3. Click **Create application**, then **Create Worker** (it may say **Start with Hello World!**).
4. Name it `bugbutton-relay` and click **Deploy**. If asked to pick a `workers.dev` subdomain, pick any.
5. Open `relay/worker.js` from this folder and copy all of it (macOS, from this folder: `pbcopy < relay/worker.js`; Windows: `Get-Content relay\worker.js -Raw | Set-Clipboard`).

6. Back on the Worker's page, click **Edit code**. Select all the sample code, paste, and click **Deploy**.
7. Note the address shown, like `https://bugbutton-relay.<your-subdomain>.workers.dev`.

## B. GitHub: create the token

1. Open <https://github.com/settings/personal-access-tokens/new> (signed in as `OWNER`).
2. **Token name:** `bugbutton-relay`. **Expiration:** 90 days. **Resource owner:** `OWNER`.
3. **Repository access:** **Only select repositories**, then pick your `-bug-reports` repo or repos.
4. **Permissions** (repository): **Contents** = Read and write. **Issues** = Read and write. Nothing else.
5. Click **Generate token** and copy it. GitHub shows it only once.

## C. Cloudflare: give the relay the token

1. On the Worker's page open **Settings**, find **Variables and Secrets**, click **Add**.
2. **Type:** **Secret**. **Variable name:** `GITHUB_TOKEN`. **Value:** paste the token.
3. Add a second one. **Type:** **Text**. **Variable name:** `REPOS`. **Value:**

```text
{"myapp":"OWNER/myapp-bug-reports"}
```

4. Click **Deploy**.

## D. Check it works

Replace `ADDRESS` with your address from A7, then run:

```bash
curl --form-string 'report={"schema":1,"id":"20261223-000000-test","app":"myapp","platform":"web","note":"setup test"}' ADDRESS/report
```

Expected: `{"ok":true,"id":"20261223-000000-test"}`, and a new issue in `myapp-bug-reports`. Close that issue afterwards.

| Reply | Meaning |
|---|---|
| `relay not configured` | `GITHUB_TOKEN` is missing, or you did not click Deploy after adding it |
| `unknown app` or `invalid relay repo config` | `REPOS` is missing or mistyped |
| `github token rejected` | The token is wrong, expired or cannot write: recheck B and C2 |
| `github repo not found` | A typo in `REPOS`, or the repo was not picked in B3 |
| `github unreachable` or `upstream failed` | GitHub is having trouble; try again |
| `not found` | The address needs `/report` on the end |

Then tell Claude the address. It is not a secret, and each app needs it (see [INTEGRATION.md](INTEGRATION.md)). Setting up the relay alone does not send anything: each app has to be given the address.

## Adding another app

**Claude: when an app needs upload and its name is not a key in `REPOS`, show the user steps 2 and 3 with the real names filled in. Do not wait to be asked.** Any other name is rejected with `unknown app`.

1. Claude, after the user says yes: create a private repo `<app>-bug-reports`.
2. You, on GitHub: open <https://github.com/settings/personal-access-tokens>, click `bugbutton-relay`, **Edit**, add the new repo under **Only select repositories**, **Update**. The token itself stays the same.
3. You, on Cloudflare: **Workers & Pages** > `bugbutton-relay` > **Settings** > **Variables and Secrets**. Edit `REPOS`, add `,"<app>":"OWNER/<app>-bug-reports"` before the closing `}`, then **Deploy**.
4. Claude: send one test report (step D, with the new app name) and check it arrived.

## Good to know

- Anyone who learns the address can send reports into these repos. A limit of 10 a minute per sender is counted on each Cloudflare server separately, so treat it as rough. If it is abused, delete the Worker or the token.
- The token expires in 90 days and nothing warns you beforehand: reports start saying the token has expired. Make a new one (B) and replace the value in C.
- Not yet tried for real: these screens (names taken from Cloudflare and GitHub documentation where available; **Edit code**, **Text** and **Start with Hello World!** were not found in the pages checked), and the relay against real Cloudflare and GitHub.
