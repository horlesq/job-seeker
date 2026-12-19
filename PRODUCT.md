# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack
Python (FastAPI + Jinja templates + SQLite + APScheduler), one CSS file and a little vanilla JS, no build step. Runs as one Docker container started with `docker compose up`; the UI is served on localhost. (Chosen by the maintainer: "standalone app + web UI", self-hosted.)

## Users
Job seekers comfortable running Docker on their own machine (developers and other technical people), searching in English-language markets. They open the app once a day or when an alert arrives, skim the day's matches, read why a job fits or doesn't, and turn the best ones into applications they send themselves.

## Product Purpose
job-seeker searches public job boards and company careers pages every day, drops what clearly doesn't fit with cheap rules, scores the rest 0-10 against the user's own resume with an AI model the user chooses, and writes a tailored email and cover letter for the best matches. Success: the user spends minutes, not hours, finding the few jobs worth applying to, and sends better applications.

## Positioning
Private and self-hosted: resumes, keys and job history stay on the user's machine (only the chosen AI provider sees the text it scores). Bring any AI: Claude, OpenAI, Groq's free tier, or a local Ollama model with no key at all. Honest scoring: each score shows the job's must-haves checked against the resume (met / partial / missing), not a black-box number. It drafts but never sends; the user stays in control of every application.

## Operating Context
- Daily scheduled run, plus "Run now". A run: fetch sources → keep new jobs → rule filter (keywords, exclusions, locations, remote, salary, age) → AI score in batches → drafts for matches at or above the threshold → optional email/Telegram digest.
- Sources: only public APIs and feeds (Remotive, Remote OK, We Work Remotely, Himalayas, Arbeitnow, HN "Who is hiring", Greenhouse/Lever/Ashby/Workable company boards, Adzuna/USAJOBS/Jooble with free keys). No LinkedIn or Indeed scraping. Remote OK asks to be credited as the source; the app links back to each source.
- Setup is a five-step wizard (You, Search, AI, Sources, Alerts); everything is editable later in Settings.

## Capabilities and Constraints
- Score scale 0-10; default draft/alert threshold 7. Scoring rubric with caps (language, location, years, things the user doesn't want).
- Multiple resumes; the AI picks the best one per job.
- Job states: pipeline (new, filtered, scored) and user (saved, applied, dismissed).
- Cost control: jobs scored per run and drafts per run are capped.
- Local only by default (bound to 127.0.0.1); optional APP_PASSWORD for exposure beyond localhost.
- Licence: MIT.

## Brand Commitments
Name: job-seeker (lowercase, hyphenated). Plain, direct English. No hype, no "AI-powered" fluff, no fake numbers.

## Evidence on Hand
No users, testimonials or benchmarks yet. Do not invent any.

## Product Principles
1. The user decides; the app never sends an application.
2. Show the reasoning behind every score.
3. Private by default; nothing leaves the machine except calls to the chosen AI.
4. Cheap rules before paid AI calls; caps on everything that costs money.
5. Works with zero paid accounts (free boards + local model).

## Accessibility & Inclusion
WCAG 2.2 AA as the baseline: full keyboard use, visible focus, sufficient contrast, labels on every field, works at 200% zoom and on a phone-width window.
