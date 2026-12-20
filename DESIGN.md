# Design

World: **monochrome product.** A quiet neutral interface, near-black on near-white (and the reverse in dark mode), where colour appears only where a job fits you. Chosen by the maintainer on 2026-12-19 ("corporate premium", picked "Monochrome product" over Security print, Headhunter shortlist and the category standard); it replaced the earlier card-catalogue look. Mode: Operate. Users can be in any field, so nothing in the UI leans on tech imagery.

## Colour (tokens in `app/static/app.css`)
- Neutral scale: `--bg` page, `--surface` panels and lists, `--surface-2/3` hover and quiet fills, `--line` / `--line-2` hairlines and control borders, `--ink` / `--ink-2` / `--ink-3` text (all body and hint text ≥ 4.5:1).
- Primary actions are solid `--ink` with `--on-ink` text; secondary buttons are white with a hairline border; quiet buttons have no border.
- One accent, **match green** `--match`: fit scores at or above the user's threshold, "Draft ready", met checks, success, the matches count. Nothing else is green.
- State colours only where they carry meaning: `--partial` (amber) and `--bad` (red) for must-have checks and errors, always with an icon and a word.
- The run log is always a dark block (`--log-bg`), in both modes.
- Dark mode follows the system preference; every token is redefined under `prefers-color-scheme: dark`.

## Type
- Geist (variable, self-hosted, latin + latin-ext so Romanian and other European names render) for all UI. Weights: 400 body, 500 labels and buttons, 600 headings and titles.
- Geist Mono only for data: fit scores, counts, dates, the next-search time, numeric inputs, the run log. Tabular numerals.
- One tight scale: 12 / 13 / 14 / 15 (body) / 17 / 24-28 (page titles). Rank comes from weight before size. Headings tracked -0.01 to -0.025em.

## Signature: the fit meter
Every job shows its score as a mono numeral over ten small ticks. Ticks fill grey for mid scores, pale for low, and match green at or above the threshold, so the colour on the Jobs page is the shortlist. Large version on the job page. Macro `fit()` in `_icons.html`.

## Logo
`app/static/brand/logo.svg`: an ink squircle with a white magnifier whose lens holds the fit meter (three rising bars, the tallest in match green): searching plus fit. `logo-small.svg` is the simplified version for 32px and below (two thicker bars). `packaging/make_icons.py` renders every icon (ICO, ICNS, tray, favicon, installer bitmaps) from these two files. Display name "Job Seeker"; `job-seeker` only for repo and file names.

## Layout and components
- Top bar: logo + "Job Seeker", Jobs / Runs / Settings with an ink underline on the current page, next-search time, solid "Search now".
- Lists are one bordered surface with hairline rows (jobs, runs, sources, resumes, checks), not stacks of cards. Rows are whole-row links; row actions sit at the right and brighten on hover.
- Tabs: underline tabs with count pills; the active count pill is ink (green on Matches).
- Setup and Settings: a left rail (numbered steps with checks for done ones / section links with icons) beside one panel; the panel's footer is a tinted bar holding Back and the primary action.
- Radii 6 / 8 / 12 px. Shadows: a 1px hairline shadow on controls, a soft two-layer shadow on panels. No gradients, no glass.
- Icons: Lucide paths inline (24px grid, 1.75 stroke), never emoji.
- Motion: 160 ms state changes only; a pulse only on the live "Searching now" and running-run indicators. Reduced motion turns it all off.
- No modals; everything inline. Every control has hover, focus-visible (2px ink outline), active, disabled and busy states.

## Website (job-seeker.horly.dev)
Source in `site/` (`python site/build.py` → `site/dist`), same tokens and fonts as the app, mode Persuade for the landing page and Read for `/docs/`.
- 2026-12-20 the maintainer asked for less text and "illustrations, like modern web pages", and chose **soft 3D clay illustrations**: matte white and light grey objects with the match green as the only colour, on a flat `#eaeaee` plate (`--plate`, light in both modes). Generated with Figma's image model (file "Job Seeker website illustrations"), shipped as WebP in `site/art/` (400 and 720 px; hero 960 and 1600). New ones must use the same prompt style: clay, top-left soft light, flat #EDEDF0 background, no text. Every illustration has a dark twin (`<name>-dark-<size>.webp`) served through `<picture>` for `prefers-color-scheme: dark`, on a `#131215` plate. The twin is made FROM the light picture, never generated separately (separate generations drew different objects; the maintainer's call, 2026-12-20): `~/work/tools/art/dark_twin.py --plate "#131215" --tone graphite` cuts the object out, turns the white clay to graphite and keeps the green; the floating cards and the score mock turn dark with it.
- Landing: centred hero (version pill, two-line headline, one-line sub, download for the visitor's system) over a wide plate with the magnifier art and three floating UI cards (strong match 9/10, Draft ready, runs every morning). Then five field tiles (hospitality, healthcare, office and finance, trades, tech) each with what the scoring checks in that field, and three fact cards (any country, any language, near you or remote); a three-card "how it works" bento (funnel art, a generic score card mock, letter art); a second bento (privacy with the padlock art, AI chips, a digest notification); a static cloud of the 16 sources; four download cards (the visitor's system outlined in ink); FAQ; a dark closing panel with the five objects.
- Site logo (2026-12-20): the clay magnifier with two bars, as an object with no tile (the maintainer rejected the boxed version). Charcoal in light mode (`site/art/logo-96.webp`), white in dark mode (`logo-dark-96.webp`), shown at 28px in the header and footer; `art/favicon.svg` holds both and switches with the browser theme, `favicon-32.png` and `apple-touch-icon.png` are the charcoal one. The app itself (window, tray, installer, the notification in the alerts card) keeps the flat `app/static/brand` logo.
- Hover: only clickable things react (links, buttons, the "more" arrow). Pictures, cards and download tiles never move or scale on hover (the maintainer's call, 2026-12-20).
- Copy rule for the landing: a headline plus one line per block, generic and informative. No sample jobs, made-up employers or single-trade examples (the maintainer's call, 2026-12-20); longer explanations and examples live in the docs.
- Docs: left rail grouped Start / Using it / Reference, a 720px reading column, "On this page" on wide screens, code in the dark log style, numbered steps as circles on a hairline.
