# OpenWolf setup (only when the owner chose it)

OpenWolf (`.wolf/`) holds per-project episodic memory: cerebrum (preferences,
Do-Not-Repeat), buglog, action log. Run its CLI; never copy another project's
`.wolf/` files.

## 1. Init

```bash
which openwolf || npm install -g openwolf   # ask before a global install; declined or offline: skip OpenWolf, say so in the report
cd <target>
openwolf init
```

If the target ever had a copied `.wolf/`, delete it before init. After init,
memory.md, buglog.json and cerebrum.md are empty or template-only.

## 2. Turn off anatomy.md

Code structure is Trail's job (or plain search without Trail). anatomy.md has
three generators; turn off all three:

- `.wolf/config.json`: `openwolf.anatomy.auto_scan_on_init` to `false`, and
  add `openwolf.anatomy.enabled: false`.
- `.wolf/cron-manifest.json`: the anatomy-rescan task's `enabled` to `false`;
  remove `.wolf/anatomy.md` from every task's `context_files`.
- `.wolf/hooks/post-write.js` rebuilds it after every write whatever the
  config says. Replace the `    try {` line after `// 1. Update anatomy.md`
  with:
  ```js
      if (readJSON(path.join(wolfDir, "config.json"), {}).openwolf?.anatomy?.enabled !== false) try {
  ```
  then `node --check .wolf/hooks/post-write.js`.
- Never run `openwolf scan` or the daemon's force scan.
- Delete `.wolf/anatomy.md`, make one test edit, confirm it stays gone,
  then undo the edit.

## 3. Point its rules away from anatomy.md

- `.claude/rules/openwolf.md`: replace the "Check .wolf/anatomy.md before
  reading any project file" bullet with the navigation line below; change
  "update .wolf/anatomy.md and append to .wolf/memory.md" to "append to
  .wolf/memory.md".
- `.wolf/OPENWOLF.md`: replace the "File Navigation" section with the
  navigation line below; delete the "update `.wolf/anatomy.md`" step; change
  "Prefer anatomy.md descriptions over full file reads" to the navigation line.
- The snippet init appended to CLAUDE.md goes when SKILL.md step 7 rewrites
  CLAUDE.md.

Navigation line: with Trail, ``Use trail (`trail ask`, `trail grep`,
`trail callers`, `trail skeleton`, `trail map`) before reading or grepping raw
project files; run `trail build` after big structural changes``. Without
Trail: `Search the code (grep, the editor's symbol search) before reading
whole files`.

Check: `grep -n anatomy .claude/rules/openwolf.md .wolf/OPENWOLF.md CLAUDE.md`
prints nothing.

`openwolf update` or a reinstall overwrites the hooks, config.json,
OPENWOLF.md and the rules file: redo steps 2 and 3 after it. AGENTS.md's
"What to log" rules override both OpenWolf files either way.

## 4. Seed cerebrum preferences

Under `## User Preferences` in `.wolf/cerebrum.md`, the owner's standing
preferences, nothing else:

- Only what the owner states when asked ("Any standing preferences for agents in this repo?"); none, leave it empty.

## 5. .gitignore

```gitignore
.wolf/*
!.wolf/OPENWOLF.md
```

More `!.wolf/<file>` lines only if the owner asks.

## 6. Tell the owner

The weekly cerebrum-reflection cron calls `claude -p` headless and can hang on
ETIMEDOUT without pruning cerebrum.md; it may need pruning by hand.
