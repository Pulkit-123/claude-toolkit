# Help improve these tools

This is open source. If you fix something, build on something or find a tool getting in your way, please send it back so everyone benefits. **Nothing is collected automatically:** only what you approve is ever sent.

## Ways to help

| You have | Send it as |
|---|---|
| A bug fix | A pull request to `main` |
| Your own change or new feature | A branch (on your fork) with a pull request, even if unfinished |
| A whole new tool | A pull request that adds its folder (see below) |
| Feedback: what you had to correct, what you asked for, what was missing | An issue using the **Feedback from use** form |

No GitHub account? Send the text to whoever shared this with you.

## Sending a change
1. Fork the repo (`gh repo fork Pulkit-123/claude-toolkit --clone`).
2. Make a branch named after the tool and the change, such as `doccraft/windows-fonts`. Never work on `main`.
3. Keep one fix per pull request. Say which operating system you tested on, and what you did not test.
4. Leave `zips/` out; the maintainer rebuilds them.

By sending a pull request you agree that your change is shared under this repository's [MIT licence](LICENSE). Only send work that is yours to share.

## Add a new tool
Built something that helps you with Claude or Claude Code? Please add it: a skill, plugin, script or small app, big or small. It does not need to be polished, or to work on every system. Just say what you tested.

1. Put it in `plugins/<name>/` (installed with `/plugin`) or `standalone/<name>/` (plain files).
2. Give it a `README.md`: what it does, which systems it was tested on, what it needs (including how to get any key), how to set it up and how to check it works. Copy the shape of an existing one.
3. For a plugin, add `.claude-plugin/plugin.json`, add it to `.claude-plugin/marketplace.json`, and run `claude plugin validate .`.
4. Add a row to the table in the front-page `README.md`. Put your name or GitHub handle in your tool's README if you want the credit.
5. Open a pull request.

You keep the copyright in your work, and it is shared under the repository's [MIT licence](LICENSE). Include only what you are allowed to share; if part of it has other terms, keep its notice and list it in [NOTICE.md](NOTICE.md). Not sure it fits? Open an issue and ask.

## What happens to a pull request
Automatic checks run on every one: leaked keys, emails or home paths, valid plugins, tests, and a list of changed files that
run code or instruct Claude. A pull request must not change `zips/`. The maintainer reads it before merging; **nothing is merged
automatically**. First-time contributors may wait for the maintainer to start the checks.

## Using a change before it is merged
Open [pull requests](https://github.com/Pulkit-123/claude-toolkit/pulls) are visible to everyone. They are unreviewed, so use
one at your own risk. Ask your Claude to review it first; [CLAUDE.md](CLAUDE.md) tells it how.

## Before anything is sent
Issues and pull requests here are **public**, show your GitHub username, and may be copied even if later deleted. Remove your own content, file paths, names, company or course details, and any key or password.
