# The calendar beside the ticket list

The ticket list (🎫) shows your Google calendars next to it. On a wide screen (1100 px or more) the calendar is a panel
to the right of the list; on a narrow one 📅 in the list's head puts it in the list's place.

- Three days by the hour from today (8:00 to 20:00), or the week as a list (weeks start on Monday; an event outside
  those hours shows in the list only)
- Two weeks from today are read: when the ticket list opens, when you switch to another tab and when you press ⟳
- Which calendar shows depends on the tier of the tab you have open: your own calendar for your own tabs, another for the
  tabs of a work project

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

## What the panel says

| It shows | Why |
|---|---|
| the events | the tab's tier, or `default`, names a key that works |
| "N calendar(s) could not be read", over the events | some calendars of the key could not be read; their events are missing, so a busy time may look free |
| "No calendar is connected to this tier yet" | no row covers the tab's tier and there is no `default`; nothing was asked of Google |
| "Cannot read the calendar" | the key cannot be used, the list of calendars cannot be read, or not one calendar can |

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
