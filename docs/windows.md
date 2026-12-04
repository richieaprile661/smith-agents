# Smith Agents on Windows

The Windows version uses the same artwork, themes, readings, and controller as
the Mac version. Tk supplies the floating window, and a tray icon holds the
settings. Nothing from AppKit is loaded on Windows.

## Install

To install Smith Agents, use the one-line PowerShell command in the
[README](../README.md#install). You need Python 3.10 or later from
[python.org](https://www.python.org/downloads/), installed with the Python
launcher (`py`). Python from the Microsoft Store comes without the launcher.

The installer:

- creates a private Python environment in `%LOCALAPPDATA%\Smith Agents`, or in
  the folder named by `SMITH_AGENTS_INSTALL_DIR`;
- downloads the published release and checks its checksum before installing it;
- adds **Smith Agents** to the Start menu, and points any existing desktop or
  startup shortcut of Smith Agents at the new copy;
- starts the widget.

To update, quit Smith Agents and run the same command again. Your settings and
agent logins stay as they are.

### Reopen after you quit

- Open **Start**, search for **Smith Agents**, and open it. You can pin it to
  Start or the taskbar.
- If the widget is only hidden, click **Show console** in its tray menu.
- To open it when you sign in, turn on **Start with Windows** in the tray menu.

Windows often keeps a new tray icon in the overflow area. Click the **^** arrow
beside the clock to find the Smith Agents icon, and drag it onto the taskbar to
keep it in view.

### Install from source

To run Smith Agents from a checkout:

```powershell
py -m pip install -e .
.\run.cmd
```

`run.cmd` starts the widget from the checkout with no console window, using the
`pythonw.exe` beside the Python that `py` selects.

To preview the widget without reading credentials or sessions, and without
contacting Anthropic, start it in demo mode:

```powershell
py -m smith_agents --demo
```

Demo mode uses temporary settings, sample readings, and example figures.
Changing the theme or size relaunches the demo with the same temporary settings.

## Connect Claude

Your sessions show up without any setup. For Claude's usage numbers, install
Claude Code and sign in by running `claude` in a terminal, then `/login`. The
widget uses that login:

- It reads `.credentials.json` in Claude's folder, `%USERPROFILE%\.claude` by
  default.
- The widget never refreshes or changes Claude's credentials. If your login
  expires, renew it in Claude Code, or let Claude Code renew it by itself with
  [Keep Claude sign-in fresh](#keep-claude-sign-in-fresh).
- The widget respects `CLAUDE_CONFIG_DIR` for transcripts, session files, and
  credentials.

If you use Claude mostly through the desktop app, add the `smith-usage-feed`
mod instead of, or as well as, the login. The steps are the same on both
systems: see [Connect Claude usage](../README.md#connect-claude-usage).

Codex, Hermes Agent, and DeepSeek Harness need no sign-in step here. See
[Codex](codex.md), [Hermes](hermes.md), and [DeepSeek Harness](deepseek.md).

### Keep Claude sign-in fresh

Turn on **Keep Claude sign-in fresh** in the menu if you rarely run Claude Code
in a terminal. It is off by default.

With it on, when the usage endpoint turns the login down, the widget runs
Claude Code once in the background, and Claude Code renews its own login. The
widget reads usage again as soon as that run ends.

- The run is one short message to the smallest model, with no tools, no MCP
  servers, and nothing saved. It counts against your plan like any other
  message.
- It happens at most once an hour, and only for a login the endpoint turned
  down, never because of a network fault or a rate limit.
- Variables that name an API key or another route (`ANTHROPIC_…`, `CLAUDE…`)
  are left out of the run, so it uses Claude Code's saved login and is never
  billed to a key.
- The widget still never reads, changes, or stores the login. It starts Claude
  Code and learns only whether it ended well; nothing Claude Code prints is
  kept.
- The run doesn't appear as a session in the widget.
- Claude Code is looked for on the widget's `PATH` as `claude.exe`, then in
  `%USERPROFILE%\.local\bin`. An npm `claude.cmd` shim isn't used: it needs a
  shell.

`widget.log` records each attempt as a line beginning `Claude sign-in:`. If it
says Claude Code could not renew the login, sign in again: run `claude`, then
`/login`.

## Use the widget

You can control the widget in the following ways:

- Right-click the tray icon for the full menu: **Refresh now**,
  **Open dashboard**, **Show console**, tucking, **Dock**, **Opacity**, **Size**,
  **Theme**, **Start with Windows**, **Keep Claude sign-in fresh**,
  **Connect Codex status…**, and **Quit**.
- Right-click the widget itself for a shorter menu with refresh, the dashboard,
  dock, theme, size, **Keep Claude sign-in fresh**, tucking, **Hide console**,
  and **Quit**. Theme and size are
  here too because Windows may hide the tray icon.
- Click the bar or caret to fold the widget, and click the corner stroke to tuck
  it. Click the tucked figure to restore it.
- Drag the widget to move it.
- **Start with Windows** adds a **Smith Agents** shortcut to your Startup
  folder; turning it off removes the shortcut. Before you move or remove a
  source checkout, turn it off from the same menu.

### Agent rows

Each compact panel shows the figure and provider badge, project, model, and
context. Status is below the context bar on the left; last activity is on the
right. The chevron expands or folds the reply. **Go to session** brings its window
forward. **Read more** within a long reply reveals the remaining text; the separate
**Read more** below the button reveals metadata and window controls, collapsed by
default. The details distinguish **Main agent** from **Subagent** and report the host
window as **in front**, **in background**, **hidden**, or **unknown**.
Background means another window has focus; it does not mean the agent stopped
working. Hidden means minimized or hidden by the operating system. Unknown
means the widget cannot reliably identify or inspect the window.
Subagents report their **parent window**. **Go to parent session** and
**Hide parent window** act on that window. The indicator describes the host window, not the selected chat or
terminal tab; sessions sharing one window share its window state.

### Open and hide windows

**Go to session** brings the agent's window to the front. **Hide window** under
**Read more** minimizes it; the agent keeps running, and the widget never closes
a window.

- The widget matches only windows owned by the agent's process or its parent
  processes, not any app with the same project title. When it can't tell which
  window is the agent's, it leaves every window alone and says so.
- A session in the Claude desktop app, the ChatGPT desktop app, or DeepSeek
  Harness has its app's window brought forward. A Claude or ChatGPT session is
  then opened by the app's own link; DeepSeek Harness has no link to one session.
- The widget can't select a particular terminal tab.

Windows needs no extra permission for these controls.

### End a session

**End session…** appears beside **Read more** in the open session card, without
expanding the extra details. It rechecks the selected session after confirmation and stops only
its verified `claude.exe` process, checking creation time on the same Windows
handle used to terminate it. VS Code, terminal hosts, shared wrappers, and
processes shared with other sessions or listed subagents are not terminated.
Stop shared agents individually inside Claude. Other independent sessions in
the project remain running.

## Optional: VS Code bridge

The bridge is set up from a source checkout. It gives the widget three things
for Claude Code chats in VS Code: the exact context capacity, helper activity,
and approval requests you can answer from the widget.

From the source checkout, install the widget and configure the optional bridge:

```powershell
python -m pip install -e .
python tools/configure_vscode_context.py
```

The installer backs up VS Code user settings, preserves any existing executable
wrapper, and sets `claudeCode.claudeProcessWrapper` to a generated native `.exe`.
It uses the current console Python interpreter and this checkout, so keep both
in place. To select another interpreter, pass `--executable C:/path/to/python.exe`;
`pythonw.exe` and the widget GUI shim cannot carry the protocol streams.
For a different VS Code profile or Insiders, pass `--settings` with its settings
file. Settings must be valid JSON (comments/trailing commas are not supported).
The default bridge directory is `%USERPROFILE%/.claude/widget-context`, or
`widget-context` under `CLAUDE_CONFIG_DIR` when set.

Reopen the Claude chat or reload its VS Code window when idle, then finish a
response. Already-running Claude processes cannot acquire the bridge in place.
New wrapped chats may start in Manual permission mode, as on Mac.

If VS Code reports `ModuleNotFoundError: No module named
'claude_widget.vscode_context'`, its generated launcher still uses the package
name from before Smith Agents. The compatibility module in current releases
forwards that import to the current bridge. From your updated Smith Agents
checkout, rerun these commands to install it and regenerate the launcher with
the current package path and Python interpreter:

```powershell
python -m pip install -e .
python tools/configure_vscode_context.py
```

Use the same `--settings` and `--directory` options as the original setup if you
customized them. Reconfiguration preserves the original wrapper and unrelated
settings. Reload the VS Code window when idle afterward. Regeneration is also
needed if you moved the checkout or removed the launcher's Python interpreter.

### What the bridge reads

The bridge forwards the protocol, arguments, working directory, and environment.
It saves the main session's reported context capacity and model metadata;
capacity is not guessed from a model name. Subagent capacities still require
Claude's status-line feed, as on Mac.

### Helper activity

The bridge also observes helper task events and their own tool calls, output
previews, and messages. Helpers show current work and runtime in the agent list;
expand one to see its assignment and result. Up to three recently completed
helpers stay visible per main session for two minutes. Earlier runs stay out of
the live list, and lost activity feeds are labelled unknown. Local task snapshots in
`widget-context/activity.sqlite` retain bounded previews and are removed after
seven days during capture. These totals never substitute for context capacity.

### Approve requests

Pending permission requests use a token-authenticated server bound only to
`127.0.0.1`, with a randomly assigned port. Request contents remain in memory;
only endpoint metadata is written to disk. Mac continues to use Unix sockets.
The yellow agent panel shows **Allow…** and **Deny** directly for a supported
pending request, without expanding it. **Allow…**, **Approval needed**, or the
drawer's **Review & allow…** opens a scrollable, selectable review containing
full tool input. **Allow once** sends the exact input without changing persistent
permissions. **Deny** rejects it; Enter, Escape, Cancel, and closing the review
leave it unanswered. Responses are matched to session, request, and fingerprint;
the first answer in VS Code or the widget wins. Questions remain in VS Code.

### Remove the bridge

To restore the previous wrapper while preserving other current settings:

```powershell
python tools/configure_vscode_context.py --remove
```

Reopen chats after removal. The installer refuses to overwrite a wrapper setting
changed by another tool or the user after installation.

## Local files

Settings, cached usage, the instance lock, and a size-limited diagnostic log
(`widget.log`) are stored in `%APPDATA%\claude-widget`. The folder keeps its
name from before the rename to Smith Agents, so upgrades keep your settings. It
doesn't hold a copy of your OAuth token.

The log records each start and exit, why the widget stopped when you chose
**Quit** or changed the theme or size, and when a usage reading starts failing
and when it works again.

**Start with Windows** manages the shortcut in your Startup folder. A startup
shortcut from before the rename keeps working.

For isolated development and tests, `SMITH_AGENTS_CONFIG_DIR` overrides the
widget's settings, cache, and log folder. It doesn't change where Claude's
credentials are read from.

## Verify

`python -m unittest discover -s tests -v` covers native executable
launching, stream forwarding, Unicode/quoting, capacities, relay decisions and
cancellations, installer restoration, and Windows review controls. Run
`python -m smith_agents --demo --smoke-test` for the native widget smoke test.
Mac runtime tests remain in the Windows/macOS CI matrix.

On Windows only one copy of Smith Agents runs per signed-in user, whatever
settings folder it uses, and that includes a demo. A smoke test started while
the widget is running therefore waits a few seconds and exits without testing
anything. Quit
the widget first.

The demo keeps its log in a temporary settings folder. To read the result, name
the folder yourself:

```powershell
$env:SMITH_AGENTS_CONFIG_DIR = Join-Path $env:TEMP "smith-smoke"
py -m smith_agents --demo --smoke-test
Get-Content (Join-Path $env:SMITH_AGENTS_CONFIG_DIR "widget.log")
Remove-Item Env:SMITH_AGENTS_CONFIG_DIR
```

The log must contain `smoke test passed`. If it reads
`not starting: another copy is already running`, the widget was still open.
