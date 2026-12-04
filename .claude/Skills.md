# HONEISH project agents and skills

| Name | Type | Use for |
|---|---|---|
| `content-editor` | agent | Audit and rewrite website text for Gen Z / millennials; short, human, no invented facts |
| `honeish-content-voice` | skill | Voice rules, length budgets, filler list, before/after examples, audit workflow |
| `honeish-brand-context` | skill | Product facts (SnapCard dimensions, box of 15) |
| `project-architect`, `backend-engineer`, `react-developer`, `qa-security-reviewer`, `seo-geo-researcher`, `visual-reviewer`, `3d-technical-artist` | agents | See `.claude/agents/` |

Content audit: `node scripts/content-audit.mjs [--only <key prefix>] [--all] [--json]`.
