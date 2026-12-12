# Deck

## The calendar

Deck keeps the events of the calendars in the book (the SQLite file) of each tab's tier, and the doors `/deck/calendar` (for
a tab) and `/deck/operator/calendar` (for the screen) answer from there. Google's calendars are read, never written: an event
made in Deck stays in Deck.

### Setting it

Name the key file of the calendars of each book in `config.json`, a row the same as the `default` of [`calendar`](calendar.md)
(Google's OAuth form, scope `calendar.readonly`):

```json
"deck_calendars": {
  "personal": { "credentials_file": "~/secrets/google/own-calendar.json" },
  "company": { "credentials_file": "~/secrets/google/work-calendar.json" }
}
```

A book with no row is skipped: nothing is asked of Google for it, and the log says how many books are skipped
(`deck calendar: books without a key file=N`) whenever that count changes. A row that cannot be used is left out. The
setting is read at each look, and the key files at each read.

### When the calendars are read

| When | How often |
|---|---|
| a weekday, 7:00 to 23:00 | every half hour |
| a weekday, 5:00 to 7:00 | once |
| a weekend | every three hours |
| the screen is opened | again, when the book's last try is ten minutes old or more |

The times are the machine's. The timer runs in the backend's own loop; it looks every minute and reads the
books whose read is due.

### What a read does

The first read of a calendar takes the events from 30 days before today to 180 days after it, repeating events as single
instances. Google answers with a sync token, and each later read sends that token and gets only what changed since, deleted
events included. Google refuses a token it no longer knows (HTTP 410); the calendar is then read in full again and the
events kept before are replaced. A calendar is read in full again once its last full read is 30 days old, so that the range
ahead does not run out. Google does not take `timeMin`, `timeMax` or `orderBy` beside a sync token, so only the full read
has a window.

What is asked for each event is its id, status, last update, title, start, end and the id of its series; no description,
place or guest reaches this machine. Nothing an event or a calendar says is written to a log: a read leaves one line with
counts (`deck calendar: calendars=2 unread=0 full=0 changes=3 ms=210`), and a failure leaves its kind
(`deck calendar: unreachable reason=api_http_500`).

A calendar that cannot be read keeps the events it had and is counted in `unread_calendars`; the others are read. The read as
a whole fails when the key cannot be used, when the list of calendars cannot be read, or when not one calendar can. A
calendar the key's owner has left is let go with its events.

### Events only Deck has

An event no calendar holds (a standing meeting) is added with `calendar_service.add_deck_entry`: a title, a start and an end
(times with an offset, or dates for whole days, where the end is the day after the last one). It is marked as Deck's own, a
read never overwrites or deletes it, and it is never written to a calendar outside. The calendar `deck` holds them.

### The doors

`GET /deck/calendar?tab=<tab id>&from=<ISO>&to=<ISO>` and `GET /deck/operator/calendar?session=<tab id>&from=<ISO>&to=<ISO>`
answer the same as [`/calendar/events`](calendar.md#the-endpoint), from the book the tab uses:

| Status and code | |
|---|---|
| 400 `calendar_bad_range` | a time without an offset, or a range that is empty or longer than 62 days |
| 404 `calendar_not_configured` | the book has no key file and no event of its own |
| 502 `calendar_unreachable` | the book was never read well and the read on opening failed |

When the read on opening fails and the book was read well before, the events kept are shown.

### The tables

The second step of the tables makes `calendar_entries` (an event: its id, the calendar's id, title, start, end, whole days or
not, the id of its series, Google's time of its last update, and whether only Deck has it), `calendar_syncs` (the token, the
color, the times of the last read and of the last full read, and the kind of the last failure of each calendar) and
`calendar_book_sync` (the time of the book's last try and of its last good read).
