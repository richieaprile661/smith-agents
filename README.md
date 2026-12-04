<p align="center">
  <picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/github-matrix-hero-dark.png">
  <img src="docs/images/github-matrix-hero.png" alt="Smith Agents: Your agents. In view. The Matrix widget shows a Claude desktop session with its step list and turn clock, a Codex session, the Open sessions count, and separate 5-hour and weekly usage fields." width="880">
</picture>
</p>

<p align="center">
  <em>“We're not here because we're free. We're here because we're not free.”</em><br>
  — Agent Smith
</p>

<p align="center">
  <a href="https://github.com/richieaprile661/smith-agents/actions/workflows/test.yml"><img src="https://img.shields.io/github/actions/workflow/status/richieaprile661/smith-agents/test.yml?branch=master&label=tests" alt="Tests on Windows and macOS"></a>
  <a href="https://github.com/richieaprile661/smith-agents/releases"><img src="https://img.shields.io/github/v/release/richieaprile661/smith-agents?label=release" alt="Latest release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-2e7d32" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-3776ab" alt="Python 3.10 or later">
  <img src="https://img.shields.io/badge/platform-Windows%20%7C%20macOS-555" alt="Windows and macOS">
</p>

**Smith Agents** keeps your **Claude**, **Codex**, **Hermes Agent**, and **DeepSeek Harness**
sessions in view on **Windows and macOS**: in a terminal, in VS Code, and in the
Claude and ChatGPT desktop apps. See what your agents are doing, check account
usage, and jump back to a session from a small floating widget or a strip at the
edge of your screen.

[Install](#install) · [Sessions](#a-clear-view-of-every-session) · [Usage](#usage-in-a-field-of-signals) · [Screen edges](#small-at-every-edge) · [Dashboard](#see-where-your-usage-went) · [Codex setup](docs/codex.md) · [Hermes setup](docs/hermes.md) · [DeepSeek setup](docs/deepseek.md)

- **See the work.** Figures, context, and current activity for each session,
  with a Claude session's step list and how long its turn has run.
- **Watch your usage.** Separate **5h** and **week** fields, in your provider's color.
- **Keep your screen.** Tuck to any screen edge. One click on a portrait brings
  that session's window to the front.
- **See where it went.** A dashboard with usage per day and per session, each
  session's share of your weekly limit, and what is left of every plan limit.
- **Close what you forgot.** A count of the sessions left open in the Claude
  desktop app, and the ones unused for days.

<p align="center">
  <img src="docs/images/github-matrix-demo.webp" alt="The Smith Agents widget in motion: code-drawn portraits for design-system working through its steps, api-service waiting for approval, research-notes ready, and storefront running tests, each animating at the pace of its state." width="360">
</p>

**Install in one line.** Windows (PowerShell):

```powershell
irm https://raw.githubusercontent.com/richieaprile661/smith-agents/master/install.ps1 | iex
```

macOS (Terminal):

```sh
curl -fsSL https://raw.githubusercontent.com/richieaprile661/smith-agents/master/install.sh | sh
```

You need Python 3.10 or later. See [Install](#install) for details and updates.

## A clear view of every session

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/github-matrix-work-dark.png">
  <img src="docs/images/github-matrix-work.png" alt="The Matrix session panel: an expanded design-system card from the Claude desktop app with its context, a turn clock reading 02:14, a four-step list with one step done and one in hand, current activity, Go to session, and folded Read more controls; below it a Codex session and the Open sessions row reading 9 open, 3 to close." width="880">
</picture>

Click a session to open its current activity or latest reply. **Go to session**
brings you back to its app. Extra controls and metadata stay folded under
**Read more**.

Sessions marked as needing attention sort to the top. Yellow can mean a pending
request, a quiet session, or unavailable activity information; check the status
text for the reason. It doesn't always mean there's a question to answer.

A Claude session's row shows its **step list**: cells for the steps done, in
hand, and waiting, with the count and the step in hand (`3/5 · Fix tax
rounding`). A working session shows how long its turn has run (`Turn 02:14`).
Sessions of the same project sit together in the list. Sessions in the Claude
desktop app's Code tab and in the ChatGPT desktop app are marked **Desktop**;
Claude's are named by their session title.

Under the rows, an **Open sessions** panel counts the sessions left open in the
Claude desktop app, and lists each one unused for three days or more with a
link that opens it. Closing a session stays in the app.

For supported Claude Code requests in VS Code, the optional approval bridge lets
you review and allow or deny them from the widget
([Windows setup](docs/windows.md), [Mac setup](docs/macos.md)). Other requests point
you to the app where you can answer.

## Usage, in a field of signals

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/github-matrix-usage-dark.png">
  <img src="docs/images/github-matrix-usage.png" alt="Codex in blue with 71% used over 5 hours and 31% used over a week; Claude in orange with 42% and 18%. Both headers show two square Signal Fields beside the glowing provider logos." width="880">
</picture>

The header shows **5-hour and weekly usage together**. Each lit cell represents
**1% used**: blue for Codex, orange for Claude. Click a glowing provider logo to
switch providers. A missing reading shows **—**, not zero.

The **Usage** tab keeps the detailed limits and reset times. Readings refresh
about every five minutes, or through **Refresh now** in the tray menu.

On a Claude plan with no 5-hour limit, the two fields show the week and the
model's own weekly limit instead.

Claude usage comes from Claude Code's login, from the Claude desktop app, or
both; see [Connect Claude usage](#connect-claude-usage). A reading is shown
only while it is current: once its limit window has reset, its place shows
**—**. When a refresh fails, a reading that is still valid stays, marked as
the last reading, and the notice says when it was taken (`Cached 19 Oct 23:12`).

DeepSeek Harness has no plan limit: the header shows your account balance, and
its **Usage** tab shows token totals from the logs the app saved on this
computer. See [DeepSeek Harness setup](docs/deepseek.md).

A Codex account with purchased credits shows the balance too: in the header
where a plan has no 5-hour window, under the reading in the tucked drawer, on
the **Usage** tab, and in the tray tooltip. When the weekly limit is spent and
Codex keeps working on credits, the balance lights up and the limit row says
**on credits**.

## Small at every edge

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/github-matrix-tuck-dark.png">
  <img src="docs/images/github-matrix-tuck.png" alt="The Matrix tucked layouts, horizontal and vertical: icon-only Smith branding, glowing provider logos, portrait cells with a bar marking the session whose window is in front, and attached Claude and Codex usage drawers reading 5h used." width="880">
</picture>

Tuck to the **top, bottom, left, or right edge of your screen**, independent of
editor and terminal windows.

- **Click a portrait** to bring that session's window to the front. A bar on
  the outer edge marks the one already in front.
- **Click the name** under it to open its session panel inward from the edge.
- **Click a provider logo** to unfold the attached usage drawer.
- **Click the drawer reading** to cycle through available limits, including 5h and week.
- **Click the Smith icon** to return to the full widget.

## See where your usage went

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/github-matrix-dashboard-dark.png">
  <img src="docs/images/github-matrix-dashboard.png" alt="The Smith Agents dashboard for a sample storefront project: a September calendar where each day shows its new tokens and its share of the weekly limit, such as wk +3%, beside a day panel listing the week's start and end reading and each session's share." width="880">
</picture>

Choose **Open dashboard** from the widget, the tray, or the menu bar. It opens in
its own window and reads your local Claude Code, Codex, and Hermes history.

- **Every day and session.** New tokens per day, per project, and per source,
  with the sessions behind each day.
- **Your weekly limit, split.** Each day and session shows its share of the
  Claude and Codex weekly limits. When one session ran alone, the share is exact.
  When sessions overlapped, the rise is split by their tokens and marked `~`.
- **Recorded from now on.** The providers only report the current percentage, so
  shares start on the day your widget begins saving readings. Earlier days stay
  unrecorded.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/github-matrix-plan-dark.png">
  <img src="docs/images/github-matrix-plan.png" alt="The dashboard's Plan usage page with sample readings: Claude with 58% of the 5-hour session, 82% of the week, and 91% of the Fable week remaining; Codex with 29% of 5 hours and 69% of the week remaining; each limit with its reset time." width="880">
</picture>

The **Plan usage** tab shows what remains of every limit on your connected
accounts, when each one resets, and how it moves while the page is open. The
figures are the widget's own readings; the page asks the providers nothing more.

## Choose your atmosphere

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/github-matrix-themes-dark.png">
  <img src="docs/images/github-matrix-themes.png" alt="The Smith Agents layout in The Matrix, Claude, and E-ink themes." width="880">
</picture>

Choose **Claude**, **The Matrix**, or **E-ink** from the tray or menu-bar menu.

*All images use sample sessions and usage readings rendered by the actual widget.
No real account or conversation data is shown.*

## Install

You need the following:

- Python 3.10 or later from [python.org](https://www.python.org/downloads/). On
  Windows, include the Python launcher (`py`).
- Claude Code or the Claude desktop app, Codex, Hermes Agent, or DeepSeek
  Harness, installed and configured. Reading DeepSeek Harness's saved usage
  needs Python 3.14.

To install Smith Agents, run the command for your system.

**Windows (PowerShell)**

```powershell
irm https://raw.githubusercontent.com/richieaprile661/smith-agents/master/install.ps1 | iex
```

**macOS (Terminal)**

```sh
curl -fsSL https://raw.githubusercontent.com/richieaprile661/smith-agents/master/install.sh | sh
```

The command installs Smith Agents into its own Python environment and starts it.
On Windows, it adds a Start menu shortcut. On macOS, it adds the app to
`~/Applications`. You don't need Git.

### Update

1. Quit Smith Agents from its tray or menu-bar menu.
2. Run the same install command again.

The installer replaces the code with the latest published release, checks its
checksum, and starts the widget. Your settings and agent logins stay as they are, and your Claude and Codex
sessions can keep running. Smith Agents doesn't check for updates on its own. If
you installed to a custom folder with `SMITH_AGENTS_INSTALL_DIR`, set it to the
same folder when you update.

### Connect Claude usage

Your sessions show up without any setup. Claude's usage numbers need one of
these, once per computer:

- **Claude Code's login.** In a terminal, run `claude`, then `/login`. The
  widget reads that login and shows every limit, including a model's own weekly
  limit and extra-usage credits. The login lapses after some hours unless you
  keep using Claude Code in a terminal. The widget never renews it itself, but
  it can have Claude Code do so: see **Keep Claude sign-in fresh** below.
- **The Claude desktop app.** Add the `smith-usage-feed` mod to Claude:

  ```sh
  claude plugin marketplace add richieaprile661/smith-agents
  claude plugin install smith-usage-feed@smith-agents
  ```

  Each session started after that writes your plan's 5-hour and weekly figures
  to a file after every turn, and the widget reads it with no login. The app
  doesn't report a model's own weekly limit or credits.

With both, the login's reading is shown while it works. When it lapses, the
app's reading takes its place, and the limits only the login reports keep their
last reading, drawn dim. The desktop app's own sign-in can't be used by the
widget. Codex and Hermes need no step here.

**Keep Claude sign-in fresh**, in the menu, is for a computer where Claude Code
is rarely run in a terminal. With it on, when the usage endpoint turns the
login down, the widget runs Claude Code once in the background and Claude Code
renews its own login. The run is one short message to the smallest model, with
no tools and nothing saved, at most once an hour. It counts against your plan
like any other message, so the switch is off until you turn it on. An API key
in the environment is left out of the run, so it is never billed. The widget
itself still never reads, changes, or stores the login. A login that can no
longer be renewed needs `claude` and `/login` again.

<details>
<summary>Install from source</summary>

You need Python 3.10 or later and Git. The Python package is `smith_agents`.

```sh
git clone https://github.com/richieaprile661/smith-agents.git
cd smith-agents
```

**Windows (PowerShell)**

```powershell
py -m pip install -e .
.\run.cmd
```

**macOS (Terminal)**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python -m smith_agents
```

To try it with sample data and without signing in, add `--demo`:
`py -m smith_agents --demo` on Windows, or `.venv/bin/python -m smith_agents --demo`
on macOS.

On macOS, to make the app icon launch this editable checkout too, run:

```sh
.venv/bin/python -m smith_agents.macos_launcher "$HOME/Library/Application Support/Smith Agents"
```

Keep the checkout and its `.venv` in place while using that icon. Otherwise the
icon continues to launch the separate copy created by the installer.

</details>

## How it works

1. **Start an agent.** Open Claude Code, a Claude desktop session, Codex, a
   local Hermes chat, or DeepSeek Harness.
   Smith Agents finds it within a few seconds.
2. **Check in.** The **Agents** tab lists your sessions. **Usage** and **Stats**
   show readings for the selected provider. Click a session to see its details.
3. **Tuck it away.** Click the tuck control, then drag the strip along any
   of the four screen edges. Click a portrait there to switch to that window.
4. **Go to an agent.** Click **Go to session**. Open **Read more** for extra
   window controls and session metadata.

The tray or menu-bar menu has settings for refresh, theme, size, visibility, and
starting at sign-in. The widget remembers your provider and tuck position.

### Reopen after you quit

- **Windows:** Open **Start**, search for **Smith Agents**, and open it. You can
  pin it to Start or the taskbar.
- **macOS:** Press **Command+Space**, search for **Smith Agents**, and press
  **Return**. You can drag the app from `~/Applications` to the Dock.
- **Hidden but still running:** In the tray or menu-bar menu, click
  **Show console**.

To start Smith Agents when you sign in, turn on **Start with Windows** or
**Start at login** in the same menu.

### Readings and controls

| Reading or control | What it means |
| --- | --- |
| Usage percentage | The percentage **used** of a provider limit. Each lit Signal Field cell is 1%. Open **Usage** for all limits and reset times; a missing reading shows **—**. |
| Context | How much of the session's context window the latest request used, not a total for the whole conversation. `—` means the token reading is missing; `?` means the capacity is unknown. |
| Quiet · check chat | A Claude session hasn't written activity for 90 seconds during an unfinished turn. It might be waiting for you, or running a long command. |
| Approval needed | A supported Claude Code request in VS Code is waiting. Click **Review request** to review it, or **Deny**. Requires the optional bridge. |
| Stats | Each provider's activity data. Claude and Codex count tokens differently, so they're shown separately. |
| Hide | Minimizes the agent's window. The agent keeps running. |
| End session | Asks before it stops a verified, standalone Claude session. Codex and Hermes sessions are ended in their own apps. |

Hermes cards show locally saved requests, replies, and tool names with its
portrait logo. Activity is best effort and may lag while Hermes streams a reply.
Hermes Usage shows saved session tokens, estimated cost, and model breakdowns;
Stats shows saved API calls, tool calls, and messages. Hermes context readings,
account quotas, approvals, and delegated helpers are not yet connected.
See [Hermes compatibility and setup](docs/hermes.md).

Smith Agents supports sessions on the same Windows or macOS computer. It doesn't
connect to agents in WSL, over SSH, in containers, or in remote VS Code sessions.
For the Codex setups that have been tested, see
[Codex compatibility](docs/codex.md#compatibility-and-validation).

## Privacy

- **No telemetry or analytics.** Session details are read on your computer and
  aren't uploaded anywhere.
- **No copies of your credentials.** Claude's existing login is sent only to
  Anthropic's usage endpoint. Codex handles its own sign-in through its local App
  Server. Where DeepSeek Harness is signed in, the API key it keeps is sent only to
  DeepSeek's balance endpoint, and only the balance figures are kept. Smith Agents
  doesn't save credentials in its settings, logs, or caches.
- **No model calls to read usage.** Checking your limits doesn't start a
  conversation or run an agent task.
- **Open sessions, by name only.** To list the sessions left open in the Claude
  desktop app, Smith Agents reads the records the app keeps on this computer:
  each session's title, folder, last use, and whether it is archived. It reads
  nothing of the conversation and changes nothing; closing a session stays in
  the app.
- **Usage from the Claude app, figures only.** The optional `smith-usage-feed`
  mod ([source](smith_agents/mods/smith-usage-feed)), once you add it to the
  Claude desktop app, writes your plan's usage windows to one file on this computer:
  each window's name, the percentage used, and its reset time. The widget reads
  that file, so it can show Claude usage where Claude Code isn't signed in. The
  mod reads no conversation text and no sign-in, and sends nothing anywhere.
- **A local dashboard.** The dashboard is served only to this computer, on a
  loopback address with a new key each time it starts. It reads your local
  session history and doesn't upload it.
- **Only percentages are saved.** For the dashboard's weekly shares, the widget
  keeps each usage reading in `allowance-history.jsonl` in its settings folder:
  the percentage, its limit window, and the reset time. No tokens, prompts, or
  credentials. Readings older than 90 days are removed.
- **A separate demo.** `--demo` uses temporary settings and sample data. It
  doesn't read credentials or sessions, or request usage.

Settings and cached readings stay in your local application data folder. For the
optional context and approval bridges, see the [Windows setup](docs/windows.md)
and [Mac setup](docs/macos.md).

## Feedback and development

If something isn't working, [open an issue](https://github.com/richieaprile661/smith-agents/issues/new/choose).
The bug form asks for your OS, the agent and app you use, the theme, and the
steps to reproduce it. Remove private project names, conversations, and
credentials from any screenshots or logs. For a security problem, see
[SECURITY.md](SECURITY.md). To contribute a change, see
[CONTRIBUTING.md](CONTRIBUTING.md); what changed in each version is in
[CHANGELOG.md](CHANGELOG.md).

CI runs the tests and a sample-data launch on Windows and macOS. To run the checks,
preview the figures, or regenerate these images, see
[Development and artwork](docs/development.md).

## Credits and license

Inspired by [codenotch](https://github.com/vinzdg/codenotch), with its own
widget, artwork, and themes.

The code is released under the [MIT License](LICENSE). The bundled Fira Code and
Space Grotesk fonts are under the SIL Open Font License; see [LICENSE-FONTS](LICENSE-FONTS).

This project isn't affiliated with Anthropic, OpenAI, Nous Research, or DeepSeek.
