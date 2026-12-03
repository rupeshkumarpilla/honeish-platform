# Visual QA report — SnapCard redesign (2026-12-03)

Method: Playwright screenshots at **1440×900, 1280×800, 768×1024, 390×844, 360×780** of `/en` (top and 6 scroll stops),
`/en/collection`, `/en/collection/ginger-honey-snapcard`, `/en/b2b`; horizontal-overflow and console/network-error checks
at every width (all 0); header geometry measured at 360/390/768; independent **Visual Reviewer** agent pass.

## Iterations (implement → shoot → critique → fix)
| Round | Found | Fixed |
|---|---|---|
| 1 | Hero render: AgX washed out the brand colours; fan weak; empty box window; stray honey drop | Standard view transform; fanned hand; window removed; honey moved to the broken card |
| 2 | Hinged cap folded towards camera | Cap folds backwards |
| 3 (new artwork) | Gold read lemon; 15 cards merged into a block; honey read as a pin | Render-only warmer gold; per-card height/tilt; flatter bead + thinner drip |
| 4 | Hard-edged shadow slab; product cut at the fold; head row unbalanced | Feathered edges; viewport-sized stage; wider side column, shorter lead |
| 5 | Product only ~56–66 % of the wrap | Wider composition (box left, fan right, 42 mm) |
| 6 | Phones: product tiny; **header Menu button off-screen at 360/390** (navigation unreachable) | Mobile hero render (`<picture>`); small-phone header (Enquire moves to the menu, class-based wordmark) |
| 7 — Visual Reviewer ("fix first") | Raw `:handshake:` in B2B h1; jar in flavours chapter; phone text panel covering the card; generic floating hexagons; weak close; cut fan on mobile; head misaligned | All fixed: B2B title through `Txt`/`plain`; SnapCard flavour turntables; phone framing; hexagons removed; close section with heading; fan excluded from mobile render; head aligned to top |
| 8 | CSS clean-up broke a shared rule (header regressed) | Repaired; brace-balance check added to the workflow |

## Final state
Hero shows the box of 15, a broken card with honey and the five flavours fanned (mobile: box + broken card). Film: break
sequence → SnapCard turning → five SnapCard flavours → formats (card → jar → sticks → box) → batch → trade. Statement and
counter band render at all widths; header fits at 360 px with ≥ 44 px targets; focus rings visible.

## Open
Batch badge stays hidden under reduced motion (decorative, duplicated by the chapter text). No pixel-diff baselines yet.
Firefox/WebKit not run (browser download needs approval).
