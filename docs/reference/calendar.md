# Google calendars by tier (`/calendar/events`)

`GET /calendar/events` reads the Google calendars of the key that a tab's tier names (`calendar.tiers`, else `calendar.default`) and
answers their events. The week of the Deck screen shows the events that Deck keeps in its
own books, which are read with the keys of `deck_calendars` (one for each book), so `calendar.tiers` does not decide what the week
shows: see [the calendar of Deck](deck.md#予定).

## Setting it

1. Make a key file for each Google login whose calendars you want to see. It is Google's OAuth form, with a refresh token
   of the scope `https://www.googleapis.com/auth/calendar.readonly`:

   ```json
   { "client_id": "…", "client_secret": "…", "refresh_token": "…" }
   ```

   Keep it where only you can read it (`chmod 600`).

2. Name the key files in `config.json` ([`calendar`](config.md#calendar-optional)):

   ```json
   "calendar": {
     "default": { "credentials_file": "~/secrets/google/own-calendar.json" },
     "tiers": { "3f2a9c01d4e7": { "credentials_file": "~/secrets/google/work-calendar.json" } }
   }
   ```

3. Restart the backend. **To take the calendar out again, delete the `calendar` setting** and restart.

Every calendar in the list of the key's Google login is read, each with the color it has there.

## What is in the log

When nothing can be read, the backend log has one line, `calendar: unreachable reason=<kind>`:

| kind | |
|---|---|
| `credentials_unreadable` / `credentials_invalid` | the key file cannot be opened / does not hold the three values |
| `token_http_400` and other `token_…` | Google refused the key, or the token's address did not answer |
| `api_http_…`, `api_network`, `api_timeout`, `api_bad_answer` | reading a list of calendars or events failed |

When only some calendars cannot be read (a subscription that is gone, a share that was taken back), the others are read, and
the line of that read counts them by kind: `calendar: calendars=5 events=12 unread=1 ms=840 unread_reasons=api_http_403:1`.

## What is kept

This door keeps nothing of an event or a calendar in a file or a log, on the backend or in the browser. The backend asks
Google for an event's id, title, start and end only (no description, place or guest), hands them to the caller and keeps
nothing but the access token, in memory.

Deck's books are the exception, and only theirs: the events they keep also hold the place, the description (as plain text), the
guests (name, address and answer), the organizer, the address that joins the video meeting, the attachments (title and address), the name
of the calendar and the address of the event's page, for the sheet of an event. They stay in the book's own file, inside the folder of its
boundary, and are never logged: see [the calendar of Deck](deck.md#予定). Three more things a calendar holds of an event are not asked
for, each for a reason: the rule of a repeating event (a repeating event is read as single events, each with its own time and the id of its
series, so no rule is needed to draw or read one), the reminders (they belong to the calendar's own notifications, which this machine does
not send) and the colour id of an event (the sheet shows the colour of the calendar, which the book already keeps).

## Deck's own events in a CalDAV calendar

The direction depends on the calendar. Google's calendars are only read into Deck and are never written. Apple's calendars (iCloud's
CalDAV) and other CalDAV calendars are written: **Deck is the truth**, and the events that only Deck has (the ones added with
`tabs deck calendar add`) are written into one calendar of the account named `Deck`, which is made when it is not there. The
account's other calendars and events are neither read nor changed: every request after the calendar is found is for that calendar or an
event in it.

A key file for each book, `deck-caldav-<book>.json` in the client's folder of keys (the `secrets` folder of the client under the platform root), kept
with only you able to read it (`chmod 600`):

```json
{ "url": "https://caldav.icloud.com/", "username": "you@example.com", "password": "abcd-efgh-ijkl-mnop" }
```

A book with no such file does nothing, and the log says so once (`deck caldav: books without a key file=N`). For iCloud, `username` is the
Apple Account and `password` an app-specific password (made at account.apple.com, Sign-In and Security, App-Specific Passwords); the account's
own password does not work. The door must be HTTPS (a server on this machine is the one exception). The backend finds the principal and the
calendar home from the door, and follows what the server answers only to the same host or a host under its parent domain
(`caldav.icloud.com` leads to `p12-caldav.icloud.com`, never to a stranger): the password is sent nowhere else, and a redirect is not followed.

One event is the file `<id of the event in Deck>.ics`, with its title, start, end and whether it is of whole days; nothing else of the event
is written. Deck changes the calendar in two ways: at once when an event is added, and by a look every ten minutes (in the backend's own loop, no
other resident) that reads the calendar `Deck`, **deletes the events Deck does not have** (an event added to that calendar by hand is gone
at the next look) and puts again those that are missing or differ.

When the server cannot be written to, the events stay in Deck, and the book's line for the calendar `deck` keeps the kind of the failure, which the
next good look clears: `caldav_refused` (the server said no: a wrong or withdrawn password, a refused request, a key file that cannot be used) or
`caldav_unreachable` (the network, a timeout, a server fault, an answer that cannot be read). The calendar counts as one of `unread_calendars` while
it is failing. The log has one line for each look, `deck caldav: put=1 deleted=0 kept=3 ms=420` or `deck caldav: failed reason=caldav_unreachable
detail=put_timeout`, and never the password, the address, the user name or the words of an event.

## The endpoint

`GET /calendar/events?session=<tab id>&from=<ISO>&to=<ISO>` answers this machine and the devices of your tailnet.
`from` and `to` are ISO 8601 times with their offset, 62 days apart at most.

```json
{ "events": [ { "id": "…", "color": "#9fe1e7", "title": "…", "start": "2026-03-02T10:00:00+09:00",
                "end": "2026-03-02T11:00:00+09:00", "all_day": false } ],
  "unread_calendars": 0 }
```

`unread_calendars` counts the calendars that could not be read; their events are not in the list. For an event of whole
days `start` and `end` are dates, and `end` is the day after the last one. `color` is null for a calendar that has none,
and `title` is empty for an event that has none.

| Status and code | |
|---|---|
| 400 `calendar_bad_range` | a time without an offset, or a range that is empty or too long |
| 403 `calendar_local_only` | the request came from neither this machine nor a tailnet device |
| 404 `session_not_found` | `session` is no tab of this backend |
| 404 `calendar_not_configured` | the tab's tier has no calendar |
| 502 `calendar_unreachable` | the calendar cannot be read |

## Trying the writing scope

Before Deck writes to a Google calendar, two things are measured with `scripts/calendar_write_check.py` (the standard library and
this repository only; nothing is added to the backend). It is run by hand, from the repository's root, with `uv run python`.

1. Whether the administrator of a Google Workspace stops the consent for the scope `https://www.googleapis.com/auth/calendar.events`.
2. How long a meeting room takes to answer an invitation to an event of one's own, and with what.

| Verb | What it does |
|---|---|
| `check --key <key file>` | Asks Google's consent page once, with no login, and prints `consent_page: opens` or `consent_page: refused <word Google named>`. Reads `client_id` of the key file only. |
| `url --key <key file>` | Prints the consent address (both scopes `calendar.readonly` and `calendar.events`, `access_type=offline`, `prompt=consent`, PKCE S256) and keeps the verifier, the loopback address and the state in the file `pending.json` of the folder `calendar-write-check` in the client's folder of state (`chmod 600`). |
| `exchange --key <key file> --out <new key file> <address>` | Takes the address the browser stopped at after the consent (a loopback address that does not open), checks its state, swaps its code for a refresh token and writes the new key file of three fields (`chmod 600`; refused when it is there). Prints the scope Google granted. An address with `error=` prints that word (`consent: refused access_denied`) instead. The pending is removed either way. |
| `probe --key <new key file> --room <address> --start <ISO 8601 with offset> [--minutes 30] [--wait 120]` | Inserts an event titled `calendar write check` into the primary calendar with the room as its only guest (`sendUpdates=none`), prints each change of the room's `responseStatus` with the seconds since the insert (read every five seconds, until it is no longer `needsAction` or `--wait` is over), then deletes the event, also when it fails on the way, and prints `deleted: yes` or `deleted: no`. |

A token, a code and a secret are never printed; a failure is `failed: <short word>` on stderr with exit code 1. When the administrator
blocks the consent on Google's own page (`admin_policy_enforced`), the browser is not led back, so there is no address to give to
`exchange`: the word on that page is the answer to the first question.
