# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Scope

`stations` is a stdlib-only Python 3.11 client for reaching individual **branches**
(addressable endpoints) inside the station environment. There is no packaging
(`pyproject.toml`/`setup.py`), no dependency file, no test suite, and no linter
config — commands below are run from the repo root against the source tree directly.

The sibling repo `payload_automation` (same session, same feature branch) is
currently empty.

## Commands

```bash
python3 -m stations list                                  # all configured branches
python3 -m stations list --environment production --station Midland
python3 -m stations connect midland_chambers_shy4         # open, report, close
python3 -m stations connect midland_chambers_shy4 --command '*IDN?' --command 'MEAS?'
python3 -m stations --config /path/to/other.json connect <branch>
python3 -m stations -v connect <branch> --retries 0       # -v surfaces retry/backoff logs
```

Config resolution order: `--config` → `$STATIONS_CONFIG` → bundled `config/stations.json`.

There is no test runner. To exercise a change end to end, point a temp config at a
loopback socket rather than at real hardware — the checked-in host
(`midland-chambers-shy4.station.local`) is a placeholder that does not resolve, so
a bare `connect` always fails DNS:

```python
srv = socket.socket(); srv.bind(("127.0.0.1", 0)); srv.listen(1)
# serve one newline-terminated reply, write {"branches":[{...,"host":"127.0.0.1","port":port}]}
# to a temp file, then run: python3 -m stations --config <tmp> connect <branch> --command '*IDN?'
```

## Architecture

Four layers, each depending only on the one above it:

- **`branch.py`** — `normalize_name()` plus the frozen `Branch` dataclass.
  `Branch.from_dict` is the only validation gate: it raises on a missing
  `name`/`station`/`host` and normalizes the name and every alias on the way in.
- **`registry.py`** — builds a flat `key -> Branch` index where each branch is
  registered under its canonical name *and* every alias. Two branches claiming the
  same key raise at `Registry` construction, not at lookup, so a bad config fails
  the moment it loads rather than on the one call that hits the collision.
- **`connection.py`** — `BranchConnection` owns one socket: `open()` with linear
  backoff (`backoff * (attempt + 1)`), newline-framed `send`/`receive`/`query`, and
  a context manager. `connect()` is the one-line convenience path
  (resolve + open) that callers should normally use.
- **`cli.py` / `__main__.py`** — argparse front end. `main()` funnels
  `BranchNotFoundError`, `ConnectionError_`, `FileNotFoundError`, and `ValueError`
  into `error: ...` on stderr + exit 1; anything else is an intentional traceback.

### Name normalization is lossy in one direction

`normalize_name()` lowercases and folds whitespace, `-`, and `.` into single
underscores. It does **not** join a separator to a following digit — `"Midland
Chambers SHY-4"` becomes `midland_chambers_shy_4`, which is *not* the canonical
`midland_chambers_shy4`. Spoken and hyphenated forms therefore only resolve when
listed explicitly in that branch's `aliases`. When adding a branch, add the
hyphenated and spelled-out variants as aliases or CLI lookups will miss.

### Connection invariants

- `open()` on an already-open connection is a no-op, so it is safe to call twice;
  `close()` is likewise idempotent and always clears the socket, even if `close()`
  itself raises.
- `receive()` blocks until it sees `\n`; a peer that closes mid-response raises
  `ConnectionError_` rather than returning a truncated string. Any command sent
  through `send()` gets the terminator appended if it lacks one.
- Pass `retries=` to `open()` explicitly when the caller controls retry policy —
  using `BranchConnection` as a context manager silently applies the default of 2.

## Config

`config/stations.json` holds a single `branches` array. Per-branch keys:
`name`, `station`, `host` (required); `environment` (default `production`), `port`
(5025), `timeout` (10.0), `description`, `aliases`. Hosts in the checked-in file are
placeholders — real endpoints belong in a deployment-specific config referenced via
`$STATIONS_CONFIG`.
