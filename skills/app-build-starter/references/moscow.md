# docs/moscow.md template

One line per item, in the owner's words, short enough to be a `/factory`
request. Each Should and Could line also goes into `factory/backlog.md`
(SKILL.md step 4). Won'ts stay here only.

```markdown
# MoSCoW — {{PROJECT_NAME}}

Source: {{PRD path or link}}. Agreed with the owner on {{date}}.

- **Must**: the release fails without it. Must is the smallest release that still works.
- **Should**: important, but not launch-blocking.
- **Could**: nice if scope allows.
- **Won't**: explicitly out of scope for now; written down so nobody re-proposes it.

## Must

- {{item}}

## Should

- {{item}}

## Could

- {{item}}

## Won't

- {{item}}
```

An empty tier keeps its heading with `- None.` under it.
