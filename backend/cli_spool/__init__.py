"""What `tabs report` and `tabs send` kept while the backend did not answer, and the patrol that delivers it once the
backend is back (see `docs/reference/agent-messages.md`).

This file imports nothing on purpose: `spool_store.py`, `spool_keep.py` and `spool_judgement.py` are also read by the
`tabs` command, which runs without the backend's dependencies. The patrol is `spool_patrol.py`.
"""
