---
name: tabs
description: Find the tabs skill to read, and use the tier tabs, `tabs ask` and `tabs page-url`.
when_to_use: Before opening a tier tab again, asking a tab set up for a program, or handing the operator a page.
---

# Tabs: messages, child tabs, rollover, conversation records

Every tab of the client runs its own Claude Code conversation. The client's backend lets those conversations
reach each other, and `tabs` is the command an agent uses for it. It is installed by `task cli:install` (a link
in `~/.local/bin`) and runs only inside a tab of the client (= the tab's id is in `PWA_SID`).

`tabs` finds the agent's folder from `--agent-dir`, then `AGENT_ROOT`, then the folders under
`$AGENT_PLATFORM_ROOT/agents/` that hold the agent's launch script: the only one, or, when there are several, the one
that contains the current working folder (= a tab's Claude runs in its agent's folder or a tier below it). It reaches the backend on its port (= the
client's configuration for this machine; `PWA_PORT` when it is not the default).

## Tier tabs

An agent whose configuration has `tier_tabs: true` gets one tab per tier (`normal`, and the tier folders at any depth,
named `tiers/<A>/tiers/<B>`) placed in the list by the backend; a new tier folder gets its tab within a minute.
No Claude runs in a placed tab until a first message reaches it (the operator's, or a note sent with `tabs send`;
`tabs list` shows such a tab as `未起動`). The backend then starts Claude with an envelope the client writes, not
the operator's words: `Tab opened by the client for its tier (the operator did not type this):` followed by a
`<tab-open>` block with the `tier=` line. The message that arrived comes next, unchanged. Run the startup as for
a new session, then answer that message.

The backend does not place a tier tab again once it was closed. To bring one back:

```
tabs open <tier>
```

It refuses when that tier already has a tab, or when the agent has no folder for it. See
`docs/reference/tier-tabs.md`.

To close a tier that is done (its tabs, children and forks leave the list, Deck's rows are hidden, its folder goes into
the parent's `_archive/`) and to bring one back, only on the operator's words and never from a child:

```
tabs tier-close <tab id or name> --operator-said [--dry-run]
tabs tier-reopen <mark> --operator-said
tabs tier-closed
```

`tier-closed` lists the closed tiers with their marks. See `docs/reference/tier-close.md`.

When the tier folders of an agent are renamed, `cpc retier --agent-dir <folder> --map <file> [--dry-run] -- <command
that renames them>` moves every tier the client holds to the new names; it stops the backend meanwhile and starts it
again (`docs/reference/tier-tabs.md`).

## Asking a tab set up for a program: `tabs ask`

A program on this machine can use a Claude Code tab as its model:

```
tabs ask <tab id or name> <text file> [--fresh | --resume <conversation id> [--fork]] [--stream | --json] [--timeout <seconds>]
```

It types the text into the tab and prints the last answer of that turn on stdout. `--fresh` types `/clear` first, so
the turn sees none of the earlier asks; `--timeout` (default 180 seconds) stops a turn that has not ended. It needs no
`PWA_SID`, so a program outside every tab runs it as a subprocess. Only tabs whose agent has `"ask": true` take it:
the text arrives as plain input, the way the operator's own words do, so the tabs agents work in refuse it
(`ask_not_allowed`). Such an agent runs without tools in an empty folder. To talk to a colleague's tab, use
`tabs send`, not this. Codes and setup: `docs/reference/ask.md`.

`--stream` prints one JSON line at a time: `partial` (the answer so far, read off the screen while the turn runs; only a
first look, not exactly the final text), then `final` (the real answer and the conversation's id) or `error`. `--json`
prints `{"answer": ..., "session": ...}`, the id of the conversation that answered. `--resume <id>` opens that earlier
conversation before asking, and `--fork` with it asks in a branch of it (the conversation it came from stays as it was);
it cannot go with `--fresh` (`ask_bad_args`), and a conversation that does not open is `ask_not_ready`.

## Handing the operator a page: `tabs page-url`

A page in the folder of the client's `page_origin` opens on the operator's devices only through the tailnet, not
through `localhost`. Never write a `localhost` or `127.0.0.1` URL for the operator; ask for the address instead:

```
tabs page-url <file>
```

It prints the URL (`https://<this machine on the tailnet>[:<port>]/<path inside the folder>`), made by the backend from
the page origin and what `tailscale serve` exposes. It stops with the reason when the file is outside the folder (or outside the `folders` it lists), when
there is no `page_origin` or its listener is closed, or when `tailscale serve` does not expose the page port (the
reason names the `tailscale serve` command that would).

## The other tab skills

- `tabs list`, `tabs send`: skill `tabs-send`. While the backend does not answer, `tabs send` to an id and a child's `tabs report` keep the message and exit 0 (it is delivered once the backend is back); `tabs send` to a name, or with `--operator-said`, fails with `agent_message_not_sent`
- A message that arrived, and tabs on other machines: skill `tabs-receive`
- `tabs ticket` (the tickets kept before Deck; read with `show` and `mine`, every word that wrote is refused): the end of skill `tabs-deck`
- `tabs deck`: skill `tabs-deck`
- `tabs remote-run <machine> --repo <name> --ref <commit> --label <label> [--cwd <folder>] -- <command...>`: run a command on the other machine at a commit that is pushed, in a folder of it if `--cwd` says, and wait (exit 75 = not started, 77 = refused, 70 = lost): `docs/reference/remote-run.md`
- `tabs peer-update <machine>`: start the platform's update on the other machine now, and nothing else (it runs one fixed `launchctl kickstart` of its update service and reads no words of ours; a run that is going is left alone); exit 0 = started, 1 = not (machine unknown, no answer, refused, no update service; one line on stderr), nothing is kept for later: `docs/reference/agent-messages.md`
- `tabs usage-cost [--peer <machine>] --account <account> --since <epoch seconds> [--until <epoch seconds>]`: what the
  account's conversations cost in USD on this machine, or on `<machine>`, as one line of JSON; exit 3 when that machine
  does not answer, 1 for any other failure (`docs/reference/agent-messages.md`)
- `tabs status`: one line, counted when asked: `children:` its child tabs (the longest time one has been still, `all-tokens` of their conversations); `UNKNOWN` is never zero
- `tabs capacity [--machine] [--json]`: after the client's numbers, a `load:` line (the 1, 5 and 15 minute load, the
  cores, the load line, the memory pressure and the load watch's state, `unknown` when its state file is missing or
  stale) and the heavy bundles of processes one a line (owning tab or `outside the tabs: <program>`, working folder,
  command, CPU, age, `orphaned (no parent)`), or `heavy bundles 0`. A bundle of a tab `tabs list` hides from this tab
  shows the list's `別の境界` and name cell and `working folder and command hidden`; without the backend's list, every
  bundle but this tab's, its children's and its parent's is hidden that way. `--machine` prints that part only, without asking
  the backend; `--json` adds it to the backend's answer as `machine_load` (with `--machine`, what `machine_load` holds,
  not wrapped)
- Messages of the client's load watch (`docs/reference/load-watch.md`), each after the client's own opening line:
  `<heavy-bundle tab="…" state="…" notice="N">` says that a bundle of processes this tab (or, when named so, a child or
  a tab that cannot be woken) started has run long while the machine is above its load line: stop it, run it again with
  fewer processes in parallel, or answer with the reason it has to go on. `<load-line-under>` says that the machine is
  back under the line and lists the commands a hook stopped in this tab and what the tab asked to be woken for: run
  again what still has to run, one heavy run at a time
- `tabs wait-load "<what to do when the load is back>"`: to run a heavy thing once the machine is under its load line,
  run this and end the turn; the load watch wakes the tab then (it answers at once, without the backend, `docs/reference/load-watch.md`)
- `tabs new`, `children`, `close`, `rename`, `sleep`, `capacity`, `report`, and working as a child: skill `tabs-children`
- `tabs rollover`: skill `tabs-rollover`
- A tab's conversation record: skill `tabs-records`
- `tabs ide where`, `open`, `mark`, `clear`, on the VS Code window the operator talks from: skill `tabs-ide`
