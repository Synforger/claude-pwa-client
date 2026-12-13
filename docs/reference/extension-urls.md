# An extension with its own address, by tier

An extension's frame normally shows the extension's own page: `/ext/<id>/` on its `https_port`
([setup](../setup/extensions.md)). With `urls`, it shows another
address instead, such as a web app this machine serves on another port, and the address can differ with the tier the
active tab works in: one task board for your own tabs, another for the tabs of a work project.

## Setting it

In the entry of the extension in `config.json`:

```json
"extensions": [
  {
    "id": "board",
    "urls": { "default": "https://<host>:3456/", "tiers": { "<mark>": "https://<host>:3457/" } },
    "title": "Tasks",
    "view": "page"
  }
]
```

Restart the backend. **To get the extension's own page back, delete the `urls` line** and restart.

| Key | What it does |
|---|---|
| `urls.default` (optional) | The address for every tab no row covers. Without it, those tabs see the extension's own page |
| `urls.tiers` (optional) | Addresses by tier, keyed by the tier's mark |
| `urls.local` (optional) | Where an extension with `https_port` is when the screen is opened on `127.0.0.1` or `localhost`, which the port does not serve. `default` and `tiers` still win |

The mark is the one the [table of accounts by tier](account-fallback.md) uses: the first 12 hex digits of the sha256 of
the tier's path, so no path is written in the settings. `GET /settings` gives it for a tab, under
`tier_accounts.tab_marks`:

```bash
curl -s http://127.0.0.1:<backend port>/settings \
  | python3 -c 'import json, sys; print(json.load(sys.stdin)["tier_accounts"]["tab_marks"]["<tab id>"])'
```

A row covers its tier and the tiers in its folder, and the nearest row wins.

Only `http` and `https` addresses are taken. A value that cannot be used is left out, the rest of the extension stays,
and the startup log says which value it was.

## What the screen does

- Switching tabs switches the frame to the address of that tab's tier. The frame you leave is kept, so coming back does
  not load it again.
- A tab whose Claude has never started has no tier yet and sees the default.
- With `https_port`, an address that has the client's own origin is never framed.
- An extension with `urls` or `https_port` is always listed: the client cannot read an answer from another origin, so it does not check
  that the address is up.

## What the other app has to allow

- **Being framed**: it must send no `X-Frame-Options`, and no `frame-ancestors` that leaves out the client's origin.
- **Signing in**: use the same host name as the client, on another port. A browser treats a different host name as a
  third party and may give the frame a sign-in of its own, or none.
- `http://127.0.0.1:<port>/` reaches the app only on the screen of the machine that runs it; on a phone, `127.0.0.1` is
  the phone.
