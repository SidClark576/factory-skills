**/factory archive [--older DAYS] [--media-older DAYS] [--dry-run].** Clean up old finished jobs. No job lock is taken, but it refuses
(exit 3, `LOCKED …`) while a session holds this checkout's lock. Always run `F archive --dry-run` first (same flags), show the user
its `total` line and the `skip` lines, and ask Yes/No; only then `F archive`. It touches only `shipped` and `cancelled` jobs whose
last `stage_log` entry is that stage; any other job (another stage, `failed`, or no finish date) is named as skipped.

- **Media strip** (`--media-older`, default 14 days since the job finished): deletes `.webm .mp4 .mov .zip .log` files anywhere
  inside `factory/jobs/<id>/`, and `.png .jpg .jpeg .webp .gif .pdf` files only under a folder whose name ends in `shots` (`shots/`,
  `review-shots/`, `screenshots/`): an image elsewhere (`ref/`, `mock/`, the job root) is an input the user or the spec gave the job.
  No backup: the user called them disposable. Every other file stays (`.md .json .txt .diff .patch .paths` and the rest), links
  are never followed or deleted, `node_modules` is not entered. A folder named `ref` (any depth) is kept whole, so
  `ref/review-shots/` stays.
- **Board split** (`--older`, default 30 days): moves the job's entry from `board.json` to `factory/board.archive.json` (same shape,
  unchanged). The job folder stays in `factory/jobs/`: lessons.md and the nightly learning files cite those paths. A shipped
  job whose next phase still waits on a merge keeps its entry.
- **Who reads the archive:** `F job-new` (an archived number is never reused), `F issues` (an archived job still holds its issue),
  the chain's backlog lines, `F backup`, `F next <id>` (answers `done`), `bench.py` and the dashboard (Done column and stats).
  Everything else reads the live board only; `F board`, `F round-new` and `F usage` answer `no job` for an archived id.
- A real run prints one summary line; a second run changes nothing. `--dry-run` changes nothing and prints, per job, the
  file count and bytes it would delete and whether the entry would move.
