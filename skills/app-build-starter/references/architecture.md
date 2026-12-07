# ARCHITECTURE.md template

Full path only. Fill from the target's real stack and the PRD. A section that
does not apply becomes `<Section>: left out, <reason>.` (for example, no database,
no auth yet, a single process with no diagram worth drawing).

```markdown
# ARCHITECTURE.md — {{PROJECT_NAME}}

How the system fits together and why. Rules live in [AGENTS.md](AGENTS.md);
the read-first subset is [ARCHITECTURE-ESSENTIALS.md](ARCHITECTURE-ESSENTIALS.md).

Sources of truth, in order: {{e.g. the migrations folder for schema, the
manifest for versions, the routing or entry file for behaviour}}.

---

## 1. System overview

{{One paragraph: what kind of system this is and who talks to whom.}}

{{A mermaid flowchart of the request or data path when there is more than one
moving part.}}

## 2. Tech stack

| Layer | Technology | Version | Why |
|---|---|---|---|
{{One row per layer. Versions from the target's own manifest; "not pinned
yet" on a greenfield repo, never a version from memory or another project.}}

## 3. Application architecture

{{The real directory layout and module boundaries. The API subsection follows
the API style from the interview and names only the pattern this project
uses:}}

- {{Typed RPC: router and procedure layout, the context object and what it
  carries, where input schemas live, query vs mutation.}}
- {{REST: route file layout, the order every write follows (auth, validation,
  write), which data client is used where.}}
- {{GraphQL: schema location, resolver layout, how auth reaches resolvers,
  codegen.}}
- {{Server actions: where they live, how callers revalidate.}}
- {{No API (a client-only app): how the app reaches its data.}}

## 4. Data model

{{Table catalog grouped the way the product groups them, plus a mermaid ERD.}}

## 5. Auth and authorization

{{How an account comes to exist, session rules, and, when there is more than
one enforcement layer, the line each one draws.}}

## 6. Cross-cutting concerns

{{What every request or write does: validation, rate limits, error handling,
scheduled jobs, logging.}}

## 7. Testing

{{Where tests live and the command that runs them. One line per test kind the
project actually has.}}

## 8. Where to look

| Question | File |
|---|---|
{{The fastest-lookup cheat sheet.}}
```
