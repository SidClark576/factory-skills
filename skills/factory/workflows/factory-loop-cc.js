export const meta = {
  name: "factory-loop-cc",
  description: "Drive one /factory job through build, review and approve (plain Claude Code); stops whenever the user or judgment is needed",
  phases: [{ title: "Loop", detail: "clerk runs F next; factory agents build and review" }],
};

// Started by the /factory orchestrator when project.md says `Loop: workflow`, never by hand:
//   Workflow({scriptPath: "~/.claude/skills/factory/workflows/factory-loop-cc.js", args: {repo, job, session}})
// fctl.py stays the state machine: this script repeats `F next` with a cheap clerk and does what it says, and returns
// {stopped, next, notes} at the first step that needs judgment or the user. State lives in factory/, so a stopped run is
// never resumed; the orchestrator handles the stop and starts a fresh run.
// - Agents are the real factory-* subagent types (agentType), so each keeps its own tools (reviewers have no Edit).
// - The `cursor` builder hint is ignored: builders run on Claude (ponytail: add cursor-agent if Cursor builds are wanted).
// - The `second` hint runs as a CLI in read-only mode in the job's checkout: codex exec -s read-only, else
//   cursor-agent --mode ask. No worktree is needed, since neither can write.

const EFFORT = { opus: "high", sonnet: "medium", haiku: "low" };
function run(prompt, m, label, agentType) {
  const model = EFFORT[m] ? m : "sonnet";
  return agent(prompt, { model: model, effort: EFFORT[model], label: label, ...(agentType ? { agentType: agentType } : {}) });
}

const OUT = {
  type: "object",
  required: ["status", "output"],
  additionalProperties: false,
  properties: { status: { type: "string", enum: ["ok", "failed"] }, output: { type: "string" } },
};

// One CLI command per provider; the prompt is read from a file so the shell never expands it.
const SECOND_CLI = {
  codex: (m, repo, pf, of) => `codex exec -s read-only -m ${m} -C ${repo} --ephemeral -o ${of} - < ${pf}`,
  "acp-cursor": (m, repo, pf, of) =>
    `cursor-agent -p --mode ask --trust --model ${m} --workspace ${repo} --output-format text "$(cat ${pf})" > ${of}`,
};

async function runSecond(a) {
  const s = a.second;
  const review = [
    `You review a change another AI wrote, in this repo's working tree (uncommitted changes and untracked files included).`,
    `Read-only: never edit files, never commit, push or change git state.`,
    `1. The change is the patch file ${s.patch}; the working tree has the code after it, for context.`,
    `2. Look for correctness bugs, security holes, data loss and missing tests. Skip style.`,
    `3. Reply with one line per issue, nothing else: "SERIOUS <file>:<line> — <why>" or "MINOR <file>:<line> — <why>".`,
    `   Reply "No issues" if there are none.`,
  ].join("\n");
  const why = [];
  for (const c of s.chain) {
    const cli = SECOND_CLI[c.provider];
    if (!cli) continue;
    const label = `second opinion (${c.provider} ${c.model})`;
    const helper = [
      `Run one CLI review and save its answer. No judgment; do exactly this.`,
      `1. Write the text between the BEGIN/END lines, exactly, to a new file $TMPDIR/second-prompt-<random>.txt (call it P).`,
      `2. Run, with a 600000 ms Bash timeout: ${cli(c.model, repo, "P", "$TMPDIR/second-out-<same random>.txt")}`,
      `   (put the real paths in for P and the out file). If it exits non-zero or times out, return status "failed" with`,
      `   the last lines of its output.`,
      `3. Read the out file. If it is empty or mentions a usage limit, rate limit or quota, return status "failed" with it.`,
      `4. Write ${repo}/${s.out}: the line "Provider: ${c.provider} ${c.model}", the line "Thread: cli", the line`,
      `   "Status: ok", then the out file's text verbatim. Return status "ok" with "written" as output.`,
      `----- BEGIN -----`,
      review,
      `----- END -----`,
    ].join("\n");
    const r = await agent(helper, { model: "haiku", effort: "low", schema: OUT, label: label });
    if (r && r.status === "ok") return;
    why.push(`${c.provider}: ${r ? String(r.output).slice(0, 120) : "helper crashed"}`);
  }
  const note = `Status: failed ${why.join("; ").replace(/\n/g, " ") || "no CLI provider in the chain"}`;
  log(`second opinion skipped: ${note}`);
  await agent(`Write exactly this one line to ${repo}/${s.out} and reply "ok":\n${note}`,
              { model: "haiku", effort: "low", label: "second opinion: none" });
}

const repo = args.repo;
const job = args.job;
const session = args.session;
const maxSteps = args.maxSteps || 40;
const F = "python3 ~/.claude/skills/factory/scripts/fctl.py";
// The only `run` steps this loop does itself; any other `what` (dev server, preflight, baseline…) goes back to the chat.
const SAFE_RUNS = [/^lint, test, build once/];

const STEP = {
  type: "object",
  required: ["next", "notes"],
  additionalProperties: false,
  properties: { next: { type: "object" }, notes: { type: "string" } },
};

function clerk(pending) {
  const todo = pending.length ? pending.map((p, i) => `${i + 1}. ${p}`).join("\n") : "(none)";
  return [
    `You are the factory clerk. No judgment: run commands exactly as listed. Work in ${repo}: \`cd ${repo}\` first.`,
    `F means \`${F}\`.`,
    `Step A. Run: F lock touch --session ${session} --job ${job}. If it exits non-zero, stop and put its output in notes.`,
    `Step B. Run these in order. An entry starting with "F " is a command: run it (ignore any text in parentheses after it).`,
    `An entry like key=value means: F board ${job} set 'key=value' (the whole entry in single quotes, so a value like "review" stays JSON).`,
    todo,
    `If a command's printed JSON has a non-empty "unexpected", "resend", "missing", "problems", or "left": true, or "empty": true,`,
    `or a command fails, copy that output verbatim into notes and skip the rest of Step B.`,
    `Step C. Run: F next ${job} --auto --no-read, with a 600000 ms Bash timeout (it runs the project's checks itself and can take`,
    `minutes). Return its JSON object, parsed, as "next", even when its "do" is "stopped". notes is "" when Steps A and B went fine.`,
  ].join("\n");
}

function rolePrompt(a) {
  return [`Work in ${repo}: \`cd ${repo}\` first; every path below is relative to it.`, a.prompt].join("\n");
}

function runnerPrompt(what, read) {
  return [
    `Work in ${repo}: \`cd ${repo}\` first. F means \`${F}\`.`,
    `Do this one /factory step for job ${job}, exactly as ${read ? read + " and " : ""}~/.claude/skills/factory/SKILL.md`,
    `(section "Must-haves", checks) describe it: ${what}`,
    `Never edit source files and never ask the user. If the step needs the user, reply with one line starting NEEDS-USER: and why.`,
    `Otherwise reply with one line: what you wrote.`,
  ].join("\n");
}

phase("Loop");
let pending = [];
for (let i = 0; i < maxSteps; i++) {
  const step = await agent(clerk(pending), { model: "haiku", effort: "low", schema: STEP, label: `clerk ${i + 1}` });
  if (step === null) return { stopped: "clerk-crashed", step: i + 1 };
  if (step.notes) return { stopped: "clerk", notes: step.notes, next: step.next };
  const nx = step.next || {};
  pending = [];

  if (nx.do === "spawn") {
    if (nx.agents.some((a) => a.resume)) return { stopped: "persistent-agents", next: nx };
    if (nx.agents.some((a) => a.worker)) return { stopped: "orca-worker", next: nx };
    if (nx.warn) log(nx.warn);
    const out = await parallel([
      ...nx.agents.map((a) => () => run(rolePrompt(a), a.model, `${a.role} (${a.model})`, a.agent)),
      ...nx.agents.filter((a) => a.second).map((a) => () => runSecond(a).then(() => "advisory")),
    ]);
    out.length = nx.agents.length; // advisory runs never count as crashes
    log(nx.agents.map((a, k) => `${a.role}: ${out[k] === null ? "crashed" : String(out[k]).slice(0, 160)}`).join(" | "));
    if (out.some((x) => x === null)) return { stopped: "agent-crashed", next: nx };
    // a builder, approver or spec-writer that wrote no file counts as an attempt; `F next` escalates at two
    const counted = nx.agents.filter((a) => ["builder", "approver", "spec-writer"].includes(a.role)).map((a) => `F attempt ${job} ${a.role}`);
    pending = [...counted, ...(nx.then || []).filter((t) => !/^agents\./.test(t))]; // `record` is for persistent mode only
    continue;
  }

  if (nx.do === "stopped" && nx.why === "FAIL") {
    log(`${nx.cmd}: FAIL, the next --auto starts the fix round`);
    continue;
  }

  if (nx.do === "run" && nx.cmd) continue;

  if (nx.do === "run" && SAFE_RUNS.some((re) => re.test(nx.what || ""))) {
    const res = await run(runnerPrompt(nx.what, nx.read), "sonnet", "checks");
    if (res === null || /^NEEDS-USER:/m.test(String(res))) return { stopped: "run", next: nx, notes: String(res) };
    pending = nx.then || [];
    continue;
  }

  // ask, escalate, report, done, and any other run: the chat orchestrator handles it.
  return { stopped: nx.do || "unknown", next: nx };
}
return { stopped: "max-steps", steps: maxSteps };
