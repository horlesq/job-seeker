<p align="center"><img src="packaging/brand/icon-256.png" width="96" alt=""></p>

<h1 align="center">Job Seeker</h1>


A private daily job search that runs on your own computer, for any kind of job: bartender, nurse, accountant, electrician or developer. Every day it collects new jobs from public job search engines, job boards and company careers pages, drops the ones that clearly don't fit, scores the rest from 0 to 10 against **your** resume with the AI you choose, and writes a tailored email and cover letter for the best matches. You read them, edit them, and send them yourself.

- **Private:** your resumes, keys and job history stay on your computer. Only the AI provider you pick sees the text it scores.
- **Any field, any language:** the scoring checks each job's must-haves for your field (licences, shifts, languages, years), and drafts are written in the posting's language when you speak it.
- **Any AI:** Claude, OpenAI, Groq (free tier), or a local model through Ollama with no account at all.
- **Shows its reasoning:** every score lists the job's must-haves checked against your resume (met / partial / missing).
- **Tailored resumes:** one click rewrites your resume for a job: a new profile, the most relevant experience first, the posting's words where your resume backs them up. It lists what it changed and what the job asks for that your resume doesn't show (those are never added), and warns about any number that isn't in your original.
- **PDF and Word downloads** of the tailored resume and the cover letter.
- **Never sends anything for you.** Drafts only.

## Install

### Desktop app (Windows, macOS, Linux)

Download the latest version from **[job-seeker.horly.dev](https://job-seeker.horly.dev)** or the [Releases](../../releases/latest) page. Full documentation: [job-seeker.horly.dev/docs](https://job-seeker.horly.dev/docs/).

| System | Download | Install |
|---|---|---|
| Windows 10/11 | `Job-Seeker-Setup-<version>.exe` | Run it and follow the wizard. No admin rights needed; it installs for you only and adds a Start menu entry. |
| macOS (Apple silicon) | `Job-Seeker-<version>-macOS.dmg` | Open it and drag Job Seeker to Applications. The first time, macOS blocks it: open System Settings → Privacy & Security and choose *Open Anyway*. |
| macOS (Intel) | `Job-Seeker-<version>-macOS-Intel.dmg` | The same. |
| Linux | `Job-Seeker-<version>-linux-x64.tar.gz` | Unpack it and run `./install.sh` (adds it to your applications menu). |

Job Seeker opens in its own window and puts an icon in the system tray. It can start when you log in (the Windows installer asks; change it later in Settings → Schedule), searches once a day at the time you choose, and catches up after the computer was off or asleep.

**Updates:** the app checks GitHub for new releases a few times a day (you can turn this off in Settings → Schedule). On Windows, "Update now" downloads the new setup, checks it against the release's checksums, installs it and reopens the app. On macOS and Linux the banner links to the new download.

**Windows SmartScreen:** the app is not code-signed yet, so the first time Windows may say it "protected your PC". Click *More info* → *Run anyway*. The builds are made by GitHub Actions from this repository's source; you can check each download against `SHA256SUMS.txt` in the release.

Your data stays in:

| System | Folder |
|---|---|
| Windows | `%APPDATA%\job-seeker` |
| macOS | `~/Library/Application Support/job-seeker` |
| Linux | `~/.local/share/job-seeker` |

Uninstalling (Windows: Settings → Apps) asks whether to delete it too.

Run from source instead: `pip install -r requirements-desktop.txt` then `python desktop.py`.

### Docker (servers, home labs)

```bash
git clone https://github.com/horlesq/job-seeker && cd job-seeker
cp .env.example .env        # optional: time zone, keys, a password
docker compose up -d
```

Open <http://localhost:8484>. The port is bound to this computer only. To reach it from other devices, put it behind your reverse proxy or VPN and set `APP_PASSWORD`. Without a password the app only answers on `localhost` / `127.0.0.1` and on the addresses in `ALLOWED_HOSTS` (comma separated) or the app address in Settings → Alerts, so other websites can't reach it through your browser.

## Setup

A five-step wizard walks you through it, and everything stays editable in Settings:

1. **You:** upload one or more resumes (PDF, Word, text) and say what you want and don't want.
2. **Search:** keywords (job titles or skills), titles to skip, the places you would work on-site, minimum salary, maximum job age. These rules run before any AI call.
3. **AI:** choose a provider, paste a key, and press "Save and test".
4. **Sources:** pick the boards and add the companies you want to follow.
5. **Alerts (optional):** a daily digest by email (your SMTP) or Telegram (your bot).

## Where the jobs come from

Only public APIs and feeds that allow this kind of use:

| Source | Covers | Needs |
|---|---|---|
| Jooble | every field, ~70 countries (including Romania and most of Europe) | free key |
| Careerjet | every field, 90+ countries and languages | free key (publisher account) |
| Adzuna | every field, 19 countries (UK, US, CA, AU, DE, FR, NL, PL, IT, ES...) | free key |
| Reed | every field, UK | free key |
| USAJOBS | US federal jobs | free key |
| Jobicy, Remotive, Himalayas, We Work Remotely | remote jobs in many fields | nothing |
| Remote OK | remote jobs, mostly tech | nothing |
| Arbeitnow | Europe, mostly Germany | nothing |
| Hacker News "Who is hiring?" | tech, this month's thread | nothing |
| Greenhouse, Lever, Ashby, Workable | careers pages of the employers you list | the company's board name |

The free boards are mostly remote jobs. For on-site work near you (a bar in Bucharest, a hospital in Leeds), turn on at least one job search engine: they search every field by your keywords around the first place you list. Keywords can be in any language the jobs are written in, and accents don't matter.

LinkedIn and Indeed are not included: their terms forbid automated collection. Each job links back to its source; Remote OK asks to be credited, and the app does. Boards are called at most a few times a day, within their limits.

## What it costs

The boards are free. AI costs depend on your provider and how many jobs you score (Settings → Schedule caps the jobs scored and drafts written per run). Jobs are scored in batches with short descriptions to keep calls small. With Ollama everything is free, but small local models score less reliably and may fail to write full drafts; use a larger model if you can.

## Development

```bash
pip install -r requirements.txt pytest
DATA_DIR=./data uvicorn app.main:app --reload      # http://127.0.0.1:8000
python -m pytest -q tests
python packaging/build.py                          # desktop build for this OS (needs requirements-desktop.txt + pyinstaller)
python packaging/make_icons.py                     # re-render the icons from app/static/brand/*.svg (needs playwright + pillow)
```

Pushing a `v*` tag builds the desktop app for all three systems on GitHub Actions (Windows setup made with Inno Setup from `packaging/windows/installer.iss`) and publishes a release with the downloads and `SHA256SUMS.txt`.

- `app/sources/`: one class per job source. To add one, subclass `Source`, return `Job` objects from `fetch()`, and register it in `app/sources/__init__.py`.
- `app/pipeline.py`: the daily run (fetch → rule filter → AI score → drafts → alerts).
- `app/scoring.py`: the prompts and JSON schemas.
- `app/ai.py`: providers (the official `anthropic` SDK for Claude; an OpenAI-compatible client for the others).

## Credits

Icons from [Lucide](https://lucide.dev) (ISC). Type: Geist and Geist Mono (SIL Open Font License, `app/static/fonts/OFL.txt`).

## Licence

MIT, see [LICENSE](LICENSE).
