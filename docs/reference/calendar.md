# The calendar in Deck's week

The week of the Deck screen (🗂️, then 週 / Week) shows your Google calendars as a grid by the hour, with the tasks that have a
due day or a deadline beside the events, and the tasks to do today next to the grid.

- On a screen wide enough for seven days (a grid of 640 px or more) the grid shows the week, Monday first. On a narrower
  one (an iPhone) it shows three days from today, or the week as a list, which a button switches (an event outside 7:00 to 22:00
  shows in the list only)
- From 960 px the tasks to do today stand to the right of the grid; below that they go under it
- A task stands in the all-day row of its due day (red when the day is past, the accent color when it is being done), and
  its deadline has a mark `⚑` when that is another day
- Five weeks are read, from the Monday of the week before this one: when the week opens, when you switch to another tab and
  when you press ⟳
- Which calendar shows depends on the tier of the tab you have open: your own calendar for your own tabs, another for the
  tabs of a work project. With no tab open the tasks still show, and a line says that the calendar needs an open tab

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

Every calendar in the list of the key's Google login is shown, each in its color there.

## What the week says

| It shows | Why |
|---|---|
| the events in the grid | the tab's tier, or `default`, names a key that works |
| "N calendar(s) could not be read", over the grid | some calendars of the key could not be read; their events are missing, so a busy time may look free |
| "No calendar is connected to this tier yet", over the grid | no row covers the tab's tier and there is no `default`; nothing was asked of Google |
| "Cannot read the calendar", over the grid |  the key cannot be used, the list of calendars cannot be read, or not one calendar can |

When nothing can be read, the backend log has one line, `calendar: unreachable reason=<kind>`:

| kind | |
|---|---|
| `credentials_unreadable` / `credentials_invalid` | the key file cannot be opened / does not hold the three values |
| `token_http_400` and other `token_…` | Google refused the key, or the token's address did not answer |
| `api_http_…`, `api_network`, `api_timeout`, `api_bad_answer` | reading a list of calendars or events failed |

When only some calendars cannot be read (a subscription that is gone, a share that was taken back), the others show, and
the line of that read counts them by kind: `calendar: calendars=5 events=12 unread=1 ms=840 unread_reasons=api_http_403:1`.

## What is kept

Nothing of an event or a calendar is written to a file or a log, on the backend or in the browser. The backend asks
Google for an event's id, title, start and end only (no description, place or guest), hands them to the screen and keeps
nothing but the access token, in memory.

## The endpoint

The screen reads `GET /deck/operator/calendar?session=<tab id>&from=<ISO>&to=<ISO>`, which answers exactly what
`GET /calendar/events` with the same query does (the first is Deck's own door, which the guard closes to the tabs). Both
answer this machine and the devices of your tailnet.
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
| 404 `session_not_found` | `session` is no tab of this backend (Deck's own door answers 400 `deck_unknown_tab`, and the week says it does not know the tab) |
| 404 `calendar_not_configured` | the tab's tier has no calendar |
| 502 `calendar_unreachable` | the calendar cannot be read |
