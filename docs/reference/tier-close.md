# Closing a tier

A tier that is done (a finished project, say) can be closed from the client. Closing it makes the tier disappear from the
operator's list and from Deck's screens, and moves its folder into the parent tier's `_archive/`, in one operation and
in a fixed order. A closed tier can be reopened.

What a close does, in this order:

1. **Look first.** Deck's door and the guard's script are both asked what they would do (`dry_run`). The guard's look counts the
   claudes running under the folder (`stops_first`) and does not refuse for them: the close stops them at step 3, and the real run
   of the script refuses while one runs. If either refuses,
   nothing is changed and its reason is returned as it is. A door the machine does not have (`tier_close_unavailable`,
   `missing` names it) refuses before anything is called.
2. **Deck's rows.** The rows of the tier's books, and of the books of the tiers below it, are hidden (standing rows too).
   Rows outside the tier that the tier is only assigned stay shown, and are named in the answer (`assigned_elsewhere`).
3. **The tabs.** Every tab of the tier and of the tiers below it (child tabs and forks included) has its Claude stopped
   and leaves the list. Their records are written down first (`closed_tiers.json` beside the tab records), so the tier
   can be reopened. A tab's conversation record and its memo stay.
4. **The folder.** The guard's script (`tier-archive.sh`) moves the folder. The script decides whether it may move: work not
   committed or pushed, a destination that exists, a folder that is no tier, a Claude still running under it. When it
   refuses or fails, the rows come back and the tabs are listed again with no Claude.
   A folder that has nothing to move skips this step (see "Where the folder is").
5. **The notice.** When lines elsewhere name the old path of the folder (`lines_naming_old_path`), the tab of the
   company's summary tier is told once, by the client's own notice. The notice carries how many lines, never a path. When no
   tab can receive it, the answer says `no_receiver` and the close stands.

## Where the folder is

Before the look, the close sees where the tier's folder is (`folder_state` in the answer):

| `folder_state` | Meaning | The folder step |
|---|---|---|
| `present` | the folder is in its place (a link counts too) | the guard's script moves it, as above |
| `archived` | there is no folder, but the same tier is in the parent's `_archive/` already | skipped |
| `missing` | the folder is nowhere | skipped |

For the last two the guard is not asked at all (it would refuse a folder it cannot find, or one whose destination is taken, and the
tab and rows of the tier could never be closed). The tab's Claude is stopped and the tab leaves the list, and Deck's rows are
hidden, as for any close, and the closed tier is kept so that it can be reopened. A machine without the guard's script can close
such a tier; Deck's door is still needed. A folder that is in its place and also in the `_archive/` is `present`, and the guard
refuses it as before.

The look (`dry_run`) and the result carry two fields for it:

| Field | Value |
|---|---|
| `folder_state` | `present`, `archived` or `missing` |
| `move_skipped` | `true` for `archived` and `missing`; `destination` is then `null` and `stops_first` and `lines_naming_old_path` are 0 |

The card shows one line instead of the folder's destination: "folder は片付け済みなので移しません" (`archived`) or "folder が無いので移しません" (`missing`).
`tabs tier-close` prints `the folder is not moved: …` with the reason.

A tier below that was closed earlier is not reopened with its parent: its folder goes along into the parent's `_archive/` and
comes back with it, its rows stay hidden, and it is reopened by its own mark. The card and `tabs tier-reopen` say how
many (`closed_below`, `still_closed_below`).

Only one closing or reopening runs at a time (`tier_close_busy`).

## Ways in

| From | How |
|---|---|
| The list | The ⋯ menu of a tab placed for a tier has "Close this tier". It opens a card with the number of tabs it stops, of rows it hides, of standing rows among them, of rows it keeps, of claudes running now, and where the folder goes; only its "Close" closes. |
| A command | `tabs tier-close <tab id or name> --operator-said [--dry-run]`, `tabs tier-reopen <mark> --operator-said`, `tabs tier-closed` |
| HTTP | `POST /tiers/close`, `POST /tiers/reopen`, `GET /tiers/closed` (`contracts/schema/http-endpoints.yaml`) |

`tier-close` takes the tab placed for the tier (`tier_tab`); a child tab, or a tab that only works in the tier, does not name
it. The two commands that change something run only with `--operator-said` and never from a child tab: a child asks its
parent, which asks the operator. The request says where the order came from (`evidence`: `operator-door` from the list,
`operator-said` from a command), and the guard's script checks it.

`tabs tier-closed` lists the closed tiers with the mark each is reopened by.

## Reopening

`tabs tier-reopen <mark> --operator-said` reverses the steps: the guard's script moves the folder back, Deck shows the rows,
and the tabs are listed again with no Claude (a tab starts when the next message reaches it). Each step done is kept, so a
reopening that stopped goes on from there when run again; a refusal of the guard changes nothing.

A tier that was closed with its move skipped has no folder to put back: the guard is not asked, and only the rows and the tabs come
back. The answer says `folder_put_back: false` and `tabs tier-reopen` prints that no folder was put back.

## Codes

| Code | Status | Meaning |
|---|---|---|
| `tier_close_child_refused` | 403 | the request came from a child tab |
| `tier_close_bad_evidence` | 400 | `evidence` is neither `operator-door` nor `operator-said` |
| `tier_close_not_tier_tab` | 409 | the tab is not placed for a tier |
| `tier_close_not_a_tier` | 409 | the agent's own folder is no tier to close |
| `tier_close_caller_inside` | 409 | the tab that asks is one of the tabs the close would stop |
| `tier_close_unavailable` | 409 | Deck's door or the guard's script is not on this machine (`missing`) |
| `tier_close_refused` | 409 | Deck or the guard refused (`source`, `reason`); nothing was changed beyond what the failed step undid |
| `tier_close_busy` | 409 | another closing or reopening is under way |
| `tier_close_unknown_mark` | 404 | no closed tier has that mark |

No answer except `destination` (what the card shows the operator) and no log line carries a folder path.
