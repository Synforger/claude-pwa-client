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
