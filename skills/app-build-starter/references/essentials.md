# ARCHITECTURE-ESSENTIALS.md template

Short: at most 200 lines, because every agent reads it whole before its
first edit. Only decisions where a wrong choice compiles, type-checks and
passes review, then breaks in production. A rule only one area needs goes in
that area's doc, with one pointer line here. Each entry comes from the PRD, the code or
the owner's answers. A section with no real entry is left out, and the
sections left out share one line under the intro:
`Sections <n, n> left out: no such trap known yet; add the section when one is found.`

```markdown
# ARCHITECTURE-ESSENTIALS.md — {{PROJECT_NAME}}

Read first, every session. Every rule here is one where breaking it compiles
and passes review, then fails in production or corrupts data.

{{Full path: ARCHITECTURE.md for structure and versions, the PRD
({{path or link}}) for intent, docs/moscow.md for scope, AGENTS.md for rules.
Slim: docs/PRD.md for intent and docs/moscow.md for scope, AGENTS.md for
rules.}}

---

## 1. Wrong choice compiles

{{Traps that follow from this stack's choices: e.g. a public vs protected
procedure, a privileged data client used where a user-scoped one belongs, an
auth check only one layer makes.}}

## 2. Edit two places or it half-works

{{A change that must land in two files to take effect.}}

## 3. Single-writer paths

{{Data the PRD says must only be written one way.}}

## 4. Boundaries that look like one thing and are another

{{Two concepts easy to conflate that enforce different things.}}

## 5. Before you finish

{{The checks for this project's tooling: test command, migration step,
generated types, anything a build will not catch.}}
```
