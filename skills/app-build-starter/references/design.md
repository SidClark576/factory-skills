# DESIGN.md template

UI projects only, full path only. Take direction from the
`design-taste-frontend` skill only when there is no design system yet; an
existing one wins. Never copy another project's look or invent one: a section the PRD,
code or owner does not answer is left out with its reason. Short.

```markdown
# DESIGN.md — {{PROJECT_NAME}}

Tokens live in {{tokens file}}. If this file and the tokens file disagree,
the tokens file wins.

## Look

{{Two or three sentences: tone, density, colour use.}}

## Tokens

{{Colour, type scale, spacing, radius: names only; values stay in the tokens
file.}}

## Components

{{The house components to reuse before writing a new one. None yet: `Components: left out, none exist yet.`}}

## Screen shape

{{The standard layout of a screen, top to bottom.}}

## Devices

{{The widths every screen must work at, from the interview.}}
```

If the repo uses `/factory`, its bootstrap reads the widths from these docs
into `factory/project.md` `Device widths:`.
