"""Keeping a quiet tab's prompt cache warm: the client types one short message before the cache runs out, a few times
at most, so that the next answer reads the conversation from the cache instead of writing it again. The design is in
`docs/reference/cache-warm.md`."""
