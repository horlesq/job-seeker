# Design

World: **the library card catalogue.** Every job is an index card filed in a drawer; the lists are tab dividers; the fit score is stamped in the card's corner like a call number. Chosen by the maintainer on 2026-12-19 ("Catalogue cards") over a classifieds broadsheet and a neutral Swiss grid. Mode: Operate. The tool should disappear into the task; the world lives in precise details, not decoration.

## Materials and colour (tokens in `app/static/app.css`)
- Desk (page ground) warm `--desk`; card stock `--card` with a hairline edge and a soft, offset shadow (cards rest on the desk).
- Catalogue rules: one red rule under a card's heading (`--rule-red`), faint blue ruling only on the detail card and the draft paper (`--rule-blue`).
- Ink `--ink` for text, `--ink-2` for secondary. One action colour, ink blue `--act`, for primary buttons, links and current selection only.
- Score stamp colours: 8-10 `--s-hi` (green ink), 7 `--s-ok` (blue ink), 4-6 `--s-mid` (brown ink), 0-3 `--s-lo` (grey). Must-have checks: met / partial / missing use the same green / brown / red inks, always with an icon and a word, never colour alone.
- Dark variant ("night drawer") follows the system preference.

## Type
- IBM Plex Sans (400/500/600, self-hosted) for all UI and prose.
- IBM Plex Mono (400/500) only for catalogue data: scores, dates, sources, counts, the run log.
- Fixed rem scale, ratio ~1.2. Prose (job descriptions) capped at 70ch.

## Signatures
1. The stamped score: a bordered numeral in ink colour, rotated -2°, in the top-right corner of every job card.
2. Tab dividers: list tabs and setup steps are manila divider tabs that rise above the drawer; the active one is card-coloured and joins the card below.
3. The rod hole: a small punched hole at the bottom centre of list cards (a pseudo-element), the only ornament.

## Rules
- Icons: inline SVG (Lucide-style 24px grid, 1.75 stroke), never emoji or glyphs.
- Motion: 150-200 ms state changes only (hover lift of a card by 1px, tab change). No entrance animation.
- No modals; everything inline. Every control has hover, focus-visible, active, disabled.
