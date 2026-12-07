# 1 SPEC

**Warm-up first** (first spec of the job only): if project.md has `Warm-up:`, start it with `run_in_background`, output to
`factory/jobs/<id>/warmup.log` (`(<cmd>; echo "exit $?") > … 2>&1`), so installs, image pulls and local services come up while
the spec is written. Don't wait for it. **Why:** one early job lost 17 build minutes to a cold Docker pull and installs.
`F next` spawns `factory-spec-writer`. When it returns:

- `## Options` → ask the user to pick (recommendation first); append `## Chosen option` to feature.md.
- `## Phases` → append phases 2..n to backlog.md as `- [ ] <phase> (from <id>)`, keeping a phase's MoSCoW tag as
  `- [ ] (S) <phase> (from <id>)` or `- [ ] (C) <phase> (from <id>)`, Shoulds above Coulds of the same feature (another feature's lines keep their order); only phase 1 runs now.
- `## Open questions` not empty → ask the user now, append answers to feature.md; `next` then respawns with `prev:`.
