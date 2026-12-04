# Smith usage feed

A mod for the Claude desktop app that gives the [Smith Agents](https://github.com/richieaprile661/smith-agents)
widget your plan usage, so the widget can show it without Claude Code being signed in.

## What it does

Every reply a Claude session receives carries your plan's usage windows: the
five hour window and the week, each with the percentage used and the time it
resets. After each turn this mod writes those figures to one file in its own
data folder. The widget reads that file.

It reads no conversation text, no files of yours, and no sign-in. It makes no
network request. The file holds only the windows' names, percentages, and reset
times.

## What it does not give

A model's own weekly limit (for example the Fable limit) and extra-usage
credits are not reported to sessions. The widget shows those only while Claude
Code is signed in on the same computer. The widget's **Keep Claude sign-in
fresh** switch keeps that sign-in from lapsing.

## Install

In a terminal, with the path of this folder in place of `<this folder>`:

```
claude plugin marketplace add "<this folder>"
claude plugin install smith-usage-feed@smith-agents
```

Sessions started after that write the file. The widget needs no setting
changed: it looks for the file by itself.

## Remove

```
claude plugin uninstall smith-usage-feed@smith-agents
claude plugin marketplace remove smith-agents
```

The widget goes back to reading usage through Claude Code's sign-in alone.
