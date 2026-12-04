---
name: honeish-content-voice
description: HONEISH website voice for Gen Z and millennials — rules, length budgets, banned filler, before/after examples and the audit workflow. Use whenever writing, reviewing, shortening or rewriting any HONEISH website text (headlines, intros, buttons, product copy, FAQs, emails, meta descriptions), or when the owner says copy feels long, stiff, corporate or "AI-written".
---

# HONEISH content voice (Gen Z + millennials)

Audience: 18–40, phone-first, skims before it reads, allergic to ads that sound like ads. Write like a friend who
knows honey well — warm, direct, a little playful, never salesy.

## Non-negotiables (from CLAUDE.md — these win over style)
- **Never invent facts:** no new claims about origin, purity, raw/organic, health, awards, lab results, prices,
  sizes, flavours, dates or people. Shorter is fine; *new* facts are not. If a sentence needs a fact we don't have,
  keep the existing placeholder wording or mark `[OWNER TO CONFIRM]` in the report — never in live copy.
- Keep every honesty note: "proposed", "concept", "being finalised", "not yet available", "not final packaging".
  You may shorten them, never drop them.
- Brand is always **HONEISH** (caps). SnapCard is one word, capital S and C.
- Preserve tokens exactly: icon codes like `:honey:` `:handshake:` and placeholders like `{year}` `{name}` `{n}`.
- British/Indian English spelling (flavour, colour, finalised). Currency ₹, sizes `250 g`, `8 g` (space before unit).

## Voice
| Do | Don't |
|---|---|
| Short sentences. One idea each. | Stack clauses with "—", ";" and "as well as". |
| Everyday words: *pick, open, pour, taste, share* | *curated, elevate, artisanal, journey, indulge, unleash, bespoke, premium experience, crafted with love, nestled, delve, embark, seamless, world-class, game-changer* |
| Talk to "you", about "we" | "Customers may…", "HONEISH aims to…" |
| Concrete: *a box of 15, 12 g each* | Vague: *a range of convenient formats* |
| Confident and honest: *Still testing recipes.* | Hedging piles: *It may potentially be possible…* |
| A light, human wink when it fits | Slang that dates fast, forced memes, emoji in body copy |

## Length budgets
| Element | Budget |
|---|---|
| Headline / h1 | ≤ 6 words (hard max 8) |
| Section heading h2/h3 | ≤ 6 words, a noun or a promise |
| Intro / lede | ≤ 25 words, 1–2 sentences |
| Body paragraph | ≤ 45 words; sentences ≤ 18 words |
| Button / link | verb + object, ≤ 3 words (*Shop the jars*, *Track my order*) |
| Product card blurb | ≤ 15 words |
| FAQ answer | ≤ 40 words, answer first |
| SEO title / meta description | ≤ 60 / ≤ 155 characters |
Cut until it hurts, then stop: never cut a fact or an honesty note.

## Before → after
- *HONEISH begins with a simple conviction: honey deserves the same attention as any fine ingredient — in how it is
  chosen, how it is packed and how it is described.* → **Honey deserves better. We take it seriously: how it's
  chosen, packed and talked about.**
- *We will not describe origins, processes or qualities we cannot evidence.* → **If we can't prove it, we won't say it.**
- *Ginger is a proposed flavour direction presented in the glass jar format. Formulation, ingredients and
  specifications are awaiting confirmation.* → **Ginger honey in a glass jar. Still a proposal — recipe and details
  coming soon.**
- Button *Request a quotation* → **Get a quote**

## Workflow
1. **Audit:** `node scripts/content-audit.mjs` (all UI strings in `apps/web/messages/en.json`; `--json` for data,
   `--only story` to filter by key prefix). It flags long text, filler words and missing tokens.
2. **Prioritise:** headlines, ledes and buttons on Home, Collection, product page, Our Story, B2B first.
3. **Rewrite** in `apps/web/messages/en.json` only (keep keys and JSON structure). Content stored in the database
   (journal articles, product descriptions, legal pages) is edited by staff in Admin → Content: report suggestions
   for those, don't write to the database.
4. **Report** a table: key · before · after · words before→after · why. Flag anything needing owner facts.
5. **Verify:** JSON parses; the audit shows no new flags; `grep` the e2e tests (`apps/web/e2e`) for any changed
   sentence they assert; run `npx playwright test` in `apps/web` and look at the changed pages at 1440 and 390 px.
6. Never commit or publish; the owner approves.
