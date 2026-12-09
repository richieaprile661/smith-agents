# Changelog

The one-line installer installs the latest GitHub release, pinned by version
and checksum. Changes on `master` reach it only when a new version is released.

## 1.1.16 — 9 December 2026

### Fixed
- A session you only open in the Claude desktop app no longer appears as a
  session at work. The app starts a Claude Code process for a session as soon
  as you open it, and keeps it; the widget listed each one as a finished
  session, though no turn had run in it, and as a closed one when the app ended
  the process. A desktop session is now listed from its first prompt in that
  process.
  - A session you only opened is still counted under **Open sessions**.
  - A terminal session resumed and left at its prompt is listed as before.

## 1.1.15 — 4 December 2026

### Added
- **Keep Claude sign-in fresh**, a switch in the menu, off by default. Claude
  Code's sign-in lapses some hours after Claude Code last ran, so on a computer
  where Claude is used only through the desktop app the limits only the sign-in
  reports (a model's own weekly limit, extra-usage credits) went stale. With
  the switch on, when the usage endpoint turns the sign-in down the widget runs
  Claude Code once in the background, Claude Code renews its own sign-in, and
  usage is read again at once.
  - The run is one short message to the smallest model, with no tools, no MCP
    servers, and nothing saved, at most once an hour. It counts against the
    plan like any other message.
  - The widget still never reads, changes, or stores the sign-in. It starts
    Claude Code and learns only whether it ended well; nothing Claude Code
    prints is kept. `widget.log` records each attempt (`Claude sign-in: …`).
  - Variables that name an API key or another route (`ANTHROPIC_…`, `CLAUDE…`)
    are left out of the run, so it is never billed to a key.
  - The run doesn't appear as a session in the widget.
  - On Windows Claude Code must be installed as `claude.exe`; an npm
    `claude.cmd` shim isn't used.

## 1.1.14 — 30 November 2026

### Fixed
- A usage or balance read that fails now leaves a line in `widget.log`. Each
  source (Claude, Codex, Hermes, DeepSeek, and both account balances) writes
  one line when its reads start failing, one when the reason changes, and one
  when they work again (`Claude usage: working again`), never one per round.
  An unexpected error is recorded by its type only, never its text.
- On macOS the log no longer fills with `Codex session scan: SystemError`. The
  newest psutil release raises that error when a process exits while its
  arguments are being read; the widget now treats it as a process it can't
  read, as it does any other.
- The tucked drawer says when a kept Claude reading was taken (`Cached 20:06`,
  or the day and time for an older one), where it used to show the figure with
  no sign of its age.
- The dashboard's **Plan usage** page shows the same Claude readings as the
  widget: the sign-in's and the Claude app's together, without readings whose
  window has already reset. It used to show the sign-in's alone.

### Added
- `widget.log` says why the widget stopped: Quit chosen in the menu, a restart
  for a theme change, or a restart for a size change. A copy that doesn't start
  because another is already running says so too.
- `--demo` shows a session's step list, its turn clock, and the Open sessions
  panel. The sample open sessions have no link into the real Claude app.
- A [DeepSeek Harness setup page](docs/deepseek.md).

### Changed
- [docs/windows.md](docs/windows.md) is now a full guide to the widget on
  Windows (install, menus, connecting Claude, local files, verifying), with the
  VS Code bridge as one section of it.

## 1.1.13 — 29 November 2026

### Fixed
- Every provider logo stays inside the tucked strip. With DeepSeek Harness as
  the fourth provider, the first and last logo ran off the top strip, and the
  first off the side strip, at 125% or 145% display scale and at some widget
  sizes: the room for the logos was worked out from a rounded pixel size.

### Changed
- The Claude usage mod can be added to Claude by the repository's name
  (`claude plugin marketplace add richieaprile661/smith-agents`), with no path
  into the installed widget.

## 1.1.12 — 29 November 2026

### Added
- Claude usage without Claude Code's sign-in. Claude Code's sign-in lapses
  after some hours unless Claude Code is used in a terminal, so on a computer
  where Claude is used only through the desktop app the widget's reading went
  out of date. A small mod for the Claude app, `smith-usage-feed`, now ships
  with the widget (`smith_agents/mods/smith-usage-feed`). Once it is added to
  the app, each session writes the plan's usage windows after every turn (the
  window's name, the percentage used, and when it resets) to one file, and the
  widget reads that file. The mod reads no conversation text and no sign-in,
  and makes no network request.
- The two sources are shown together. While the sign-in works, its reading
  stands. When it fails, the app's reading takes its place and is shown as a
  current one; a limit the app does not report, such as a model's own weekly
  limit, keeps its last reading, drawn dim, and the notice names it
  (`Fable cached 19 Oct 23:12`).

### Changed
- On a plan with no five hour limit, the header's two fields show the week and
  the model's own weekly limit, instead of leaving the five hour field empty.
- The menu bar's `!` is not shown for a failed refresh while the Claude app
  still supplies a current reading.

## 1.1.11 — 27 November 2026

### Fixed
- A usage reading is no longer shown after the limit it measured has reset.
  When a refresh fails, for example because Claude Code is signed out, the
  widget keeps its last reading; it went on drawing that number for as long as
  the refresh kept failing, so a reading from weeks ago looked like the number
  now. A reading is dropped once its window has reset since it was taken, and
  its place shows `—`. This applies to Claude and Codex readings. A reading
  less than two refresh intervals old is always shown.
- With no reading to show, the Usage tab says why (`Sign in to Claude`)
  instead of only "No usage reading available".
- The notice over a kept reading gives the day it was taken as well as the
  time (`Cached 19 Oct 23:12`), so an old reading no longer reads as today's.

## 1.1.10 — 26 November 2026

### Added
- A Claude session's row shows its step list: cells for the steps done, in
  hand, and waiting, with the count and the step in hand (`3/5 · Fix tax
  rounding`), and the whole list when the row is open. It is read from the
  session's own transcript, from the Claude desktop app's task list or Claude
  Code's `TodoWrite`.
- A working Claude session shows how long its turn has run (`Turn 02:14`),
  and a finished one how long its last turn took.
- An "Open sessions" panel under the rows lists the sessions left open in the
  Claude desktop app: how many are working, used today, and unused for one to
  three days, and each one unused for three days or more with a link that
  opens it. It reads only each session's title, folder, last use, and archived
  flag from the records the app keeps on this computer, and changes nothing;
  closing a session stays in the app.

### Changed
- Sessions of the same project sit together in the list, in the place of the
  project's oldest session, instead of being spread through it by start time.
  A session in a worktree counts as its project.

### Fixed
- A Claude helper that has finished no longer stays in the list as "Activity
  unknown" until its session closes. Helpers now end by handing their result
  back, not with the reply the widget waited for. A session with such a
  helper can be ended again.

## 1.1.9 — 26 November 2026

### Fixed
- Windows: "Open session" on a Claude desktop, ChatGPT desktop, or DeepSeek
  Harness row no longer answers "Could not identify this session's window".
  The app's window is brought forward, and a Claude or ChatGPT session is
  then opened by the app's own link, as on macOS. In 1.1.8 these rows could
  not be opened on Windows at all, whatever its notes said.

## 1.1.8 — 26 November 2026

### Added
- DeepSeek Harness, as a fourth provider. Its open sessions appear as rows
  with their state, model, and context use; a session counts as open only
  while the running app holds its lock. The Usage tab shows token totals from
  the logs the app saved on this computer, with today's share, and DeepSeek
  has its own lamp in the tucked bar. Reading the logs needs Python 3.14.
- The DeepSeek account balance, in the header, the Usage tab, the tucked
  drawer, and the tray. The API key the app keeps is read only to ask
  DeepSeek's balance endpoint; it is never stored, logged, or sent anywhere
  else, and redirects are refused.
- Sessions in the Claude desktop app's Code tab and in the ChatGPT desktop
  app are marked "Desktop", and Claude's are named by their session title.
  On macOS, "Open session" opens that session in its app. On Windows it
  brings the app's window forward.

### Fixed
- Claude sessions in a folder whose path has an underscore, a dot, or a space
  no longer stay on "working" after they finish: their transcript was looked
  for under the wrong name.
- A Claude session's state follows what Claude itself reports (idle, busy,
  waiting) where it reports it, instead of being worked out from the
  transcript.
- A session in a Claude worktree is named after its project, not the
  worktree's folder.

## 1.1.7 — 13 October 2026

### Fixed
- Windows: the widget no longer freezes (a black box around the side strip,
  nothing updating) or crashes after running for a while with Codex open.
  It found Codex's sessions through psutil's `open_files()`, which on
  Windows kills the threads it gives up waiting for; Codex's idle pipe to
  VS Code made it do so on nearly every scan. Codex's open files are now
  read without starting or killing any thread.
- Windows: the app icon in the Start menu and on login and desktop shortcuts
  is Smith's face on a dark tile, as on macOS, instead of the old white
  figure. The installer refreshes Windows' icon cache so it shows at once.

## 1.1.6 — 28 September 2026

### Fixed
- The dashboard closes the Hermes and Codex history databases after reading
  them, instead of holding them open until Python cleans up.
- Windows: a workspace keeps one dashboard id whether its path was recorded
  with forward or back slashes.
- The footer's "Open dashboard" and settings targets no longer share a pixel
  at the edge where they meet, so a click there opens only one of them.

## 1.1.5 — 23 September 2026

### Fixed
- Windows: the dashboard opens in its own window (WebView2), as on macOS,
  instead of an Edge app window that could keep reopening. Opening it again
  brings the same window forward. Without WebView2 it falls back to Edge.
- Windows: the dashboard's git history reads and the Hermes balance check no
  longer flash console windows.
- Windows: Hermes is found in `%LOCALAPPDATA%\hermes`, where Hermes keeps it
  there, so its balance and sessions appear.

## 1.1.4 — 23 September 2026

### Added
- Weekly allowance per day and per session in the dashboard, from the day the
  widget starts saving account readings. Each calendar day shows how much of
  the Claude and Codex weekly limits its sessions used, and the day panel
  shows the account's start and end reading. A rise while one session ran is
  exact; overlapping sessions split it by token weight, marked "~". Use from
  claude.ai or another computer stays outside local sessions. Readings are
  kept in `allowance-history.jsonl` in the widget's settings folder for 90
  days: percentages and reset times only.

## 1.1.3 — 23 September 2026

### Added
- A usage dashboard, opened from the widget in its own window: a month
  calendar of active sessions with each day's sources, a day breakdown beside
  it, and a projects panel, across Claude Code, Codex, and Hermes history.
- Codex credit balance in the header, the tucked drawer, the Usage tab, and
  the tray, marked "on credits" once the weekly limit is spent.
- A free Codex rate-limit reset, shown when one is available.
- The real Nous balance and spend behind Hermes, which now fills the Hermes
  usage tab.

### Changed
- The one-line installers install the published release wheel and verify its
  SHA256, instead of installing `master`.

### Fixed
- A new main session takes the least-used Smith expression among open
  sessions instead of a hash of its id, so faces stop repeating side by side.
- Tilt, Shout, and Chin Up keep their chins inside the portrait crop.

## 1.1.2 — 16 to 21 September 2026

### Added
- The Matrix theme, now the default, with animated code portraits: Smith with
  nine expressions for main sessions, and his colleagues Brown, Jones,
  Johnson, Jackson, and Thompson for helpers.
- Hermes Agent sessions and usage.
- Signal Field usage: 5-hour and weekly readings side by side in the header,
  one lit cell per percent.
- Tucking to all four screen edges, with compact usage drawers attached to
  the strip.
- On the tucked strip, a bar marks the session whose window is in front, and
  clicking a portrait brings that window forward.
- Live helper activity, with helpers shown compact under their parent.
- README images rendered from the widget itself, in light and dark.

### Fixed
- Clean shutdown on SIGTERM, so the single-instance lock is released.
- Stale launchers and duplicate widget relaunches.
- Session rows keep the slot they were created in.
- Every face is drawn at one size on one eye line; the over-glasses expression
  no longer loses its chin.
- The bottom hairline of a tucked cell no longer covers its edge bars at 1×.
- Window scans run off the UI thread.

## 1.1.1 — 16 September 2026

### Fixed
- Helper tracking.
- Windows placement stays on the monitor that holds the widget.

## 1.1.0 — 10 September 2026

First public release: Claude Code and Codex sessions, usage, and the tucked
strip on Windows and macOS.
