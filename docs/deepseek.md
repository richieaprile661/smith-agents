# DeepSeek Harness

Smith Agents can display the sessions of the DeepSeek Harness desktop app
alongside Claude, Codex, and Hermes, with its saved token totals and your
DeepSeek account balance. No plugin or hook installation is needed.

## Set up

1. Install DeepSeek Harness, sign in, and start a session.
2. Start Smith Agents on the same computer. A row appears for each session the
   app has open.
3. For token totals and session details, run Smith Agents on **Python 3.14 or
   later**. See [Python 3.14](#python-314).

If you sign in to DeepSeek Harness while the widget is already running, quit
Smith Agents and open it again. The balance is looked for once, when the widget
starts.

### Python 3.14

DeepSeek Harness saves its session logs compressed with Zstandard, which Python
can read on its own from version 3.14. On an older Python:

- Sessions still appear, marked **Activity unknown**, with no model, context,
  request, or reply.
- The **Usage** tab reads **DeepSeek usage needs Python 3.14**.
- The account balance still works. It doesn't come from the logs.

The installer builds Smith Agents on the Python it finds first: `py -3` on
Windows, `python3` on macOS. To move to 3.14, install it from
[python.org](https://www.python.org/downloads/), make sure that command now
starts 3.14, quit Smith Agents, and run the
[install command](../README.md#install) again. Your settings stay as they are.

## Sessions

The widget reads the app's folder in your home directory, `.dsh`. Each session
has its own folder under `.dsh/sessions`, holding a lock file and a log.

A session counts as open only while a running DeepSeek Harness process holds
that session's lock. A saved log alone never makes a row, so finished sessions
from earlier days stay out of the list. A session that ends keeps its row,
marked closed, for two minutes.

Each row shows the DeepSeek logo, the project folder (or the session title when
there is no folder), the model, the latest request and reply, and recent tool
names. Rows are labelled **Desktop**.

| The row says | What it means |
| --- | --- |
| **Working** | A turn is open and the log changed in the last 90 seconds. |
| **Quiet · check DeepSeek** | A turn is open but nothing was saved for 90 seconds. A long tool run looks the same; this is a prompt to look, not proof of a pending approval. |
| An approval, naming the tool | The app asked for approval and hasn't recorded an answer. Answer it in DeepSeek Harness; the widget can't. |
| **Turn failed · check DeepSeek** | The last turn ended with an error. |
| **Ready** | The last turn ended normally. |
| **Activity unknown** | The lock is held, but the log can't be read yet (see [Python 3.14](#python-314)). |

**Context** is the latest reply's input tokens plus its cache-read and
cache-write tokens, against the context window the app itself reported. The
capacity is never guessed from the model's name. After the app compacts a
session, the reading waits for the next reply.

**Go to session** brings the DeepSeek Harness window forward. The app has no
link to one particular session, so the widget can't select a session inside
that window. **Manage in DeepSeek** takes the place of **End session…**: the
widget never stops a DeepSeek Harness session.

## Usage

Select the DeepSeek logo to see its readings. DeepSeek Harness has no plan
limit, so there is no percentage:

- **Tokens** is the selected session's total: input plus output, with cache
  reads and cache writes counted as tokens of their own, as the app records
  them. **Today** is what all sessions together saved since midnight; the
  **Usage** tab also gives the selected session's own share of today.
- The arrows browse saved sessions and each session's models. **Stats** shows
  the selected session's API calls, tool calls, and messages.
- There is no cost estimate. The logs carry no prices.

Totals refresh every 30 seconds from the logs on this computer. The latest 100
sessions and up to 100 models per session are available. Nothing is requested
from DeepSeek to count them. When a read fails, the last totals stay, with a
notice.

## Account balance

Where DeepSeek Harness is signed in with an API key, the header, the **Usage**
tab, the tucked drawer, and the tray tooltip show your account balance in its
own currency, such as **Balance $18.40**.

- The balance is read every two minutes from DeepSeek's balance endpoint,
  `https://api.deepseek.com/user/balance`.
- **Spent while open** is measured by the widget from how far the balance
  drops while it runs, so it starts at zero each time the widget starts. A rise
  in the balance is treated as a top-up and isn't counted as negative spend.
- When part of the balance is a grant, the line adds the granted amount. An
  empty account reads **top up to continue**.
- When the newest read fails, the last figure stays, labelled **Last balance**.
- An account with several wallets shows the first one that has money in it.

| The widget says | What to do |
| --- | --- |
| **Not signed in to DeepSeek** | The app holds no API key the widget can use. Sign in to DeepSeek Harness, then quit and reopen Smith Agents. |
| **DeepSeek key was refused · sign in again** | DeepSeek rejected the key. Sign in again in DeepSeek Harness. |
| **DeepSeek balance unavailable · retrying** | The request failed or the reply couldn't be read. The widget tries again in two minutes. |

### What happens to the key

The app keeps its API key in `.dsh/.credentials.yaml`. The widget reads only
the entry named `DEEPSEEK_API_KEY` under `refs` in that file, and only to ask
the balance endpoint above:

- The key is sent to that one address and nowhere else. Redirects are refused,
  because a redirect would carry the key to another address.
- The key is never stored, logged, or cached by the widget. Only the currency
  and the balance figures are kept.
- The app's sign-in grant, in the same file, isn't read.
- Reading sessions and token totals uses no credentials at all.

## Compatibility and limits

- Only the DeepSeek Harness desktop app on the same computer is read, from the
  `.dsh` folder in your home directory. Another location, WSL, SSH, containers,
  and remote machines aren't detected.
- If two running processes hold the same session's lock, the widget can't tell
  whose it is and shows no row for it.
- Helper sessions that a session delegates to don't get rows of their own.
- Approvals can't be answered from the widget, and sessions can't be ended from
  it.
- Reasoning text and tool arguments are never read out of the logs; only public
  reply text, tool names, and counters are.
- A log with more than 256 MB still unread is skipped.
- The session logs and the credential file are the app's own internal formats,
  not a DeepSeek API, and can change with any app update. Validation uses
  synthetic logs, lock files, and process fixtures.

## If something looks wrong

The widget's log records when a DeepSeek read starts failing and when it works
again, as lines beginning `DeepSeek usage:` or `DeepSeek balance:`. The log is
`widget.log` in the settings folder: `%APPDATA%\claude-widget` on Windows,
`~/Library/Application Support/Claude Usage Widget` on macOS. It never holds
the key.
