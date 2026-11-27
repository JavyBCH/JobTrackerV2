# JobTrackerV2

Drop in your CV, search job-board APIs with your own filters, keep the results in one place, and track every application from **sent** to **interview** to **offer** (or **rejected**).

- Runs on your computer. No account, no cloud, no dependencies beyond Python.
- A clean browser-based GUI: **Discover** (search), **Tracker** (drag-and-drop board), **Settings** (API keys).
- Works with any job API. Jooble, Adzuna and Remotive are built in, and you can add any other JSON API with a small config file.
- It never applies for you. You open the listing, apply on the employer's site, and mark it as sent.

## Quick start

You need [Python 3.9 or newer](https://www.python.org/downloads/). Then:

```bash
git clone https://github.com/JavyBCH/JobTrackerV2.git
cd JobTrackerV2
python -m jobtracker
```

On Windows you can also double-click `start.bat`; on macOS/Linux run `./start.sh`.

Your browser opens at <http://127.0.0.1:8765>. Nothing else is exposed to the network.

**Remotive works immediately with no key.** For more coverage, add a Jooble key (below).

## Use your CV

Add your CV in **Discover**: drag a file onto the CV box, or click it to pick one from your file explorer (PDF, DOCX, TXT or MD). You can also just copy the file into the **`cv/`** folder. The app then:

1. reads it **on your computer** (PDF needs `python -m pip install pypdf`; the other formats need nothing);
2. lists the job roles and skills it recognises, and lets you pick which roles to search;
3. runs one search per chosen role across your sources when you press **Search from my CV**;
4. ranks the results by how many of your CV skills each listing mentions (the green `✓` tags).

The CV never leaves your machine and the `cv/` folder is git-ignored. Only the role names you pick are sent to the job APIs, the same as typing them yourself. The recognition uses built-in lists of common roles and skills (mostly tech, security and business roles), so for anything it misses just type your own keywords. Without a CV everything still works.

## Example: set up Jooble

1. Request a free API key at <https://jooble.org/api/about>.
2. In the app open **Settings**, paste it into `JOOBLE_API_KEY` and press **Save**. (Or copy `.env.example` to `.env` and fill it in by hand.)
3. Go to **Discover**, tick **Jooble**, enter keywords such as `security analyst` and a location such as `Madrid`, then press **Search**.

The same flow works for Adzuna (`ADZUNA_APP_ID`, `ADZUNA_APP_KEY`, and `ADZUNA_COUNTRY` such as `us`, `gb`, `es`).

## Light and dark mode

Use the button at the bottom of the sidebar. The app follows your system setting until you choose one, and then remembers your choice.

## Filters

Every search can combine these, and they are applied to results from **all** sources the same way:

| Filter | What it does |
| --- | --- |
| Keywords | Sent to the API as the search text. Listings that do not contain every keyword word are dropped, because some APIs return loosely related jobs |
| Location | Sent to the API (Remotive: matched against the allowed regions) |
| Remote only | Keeps listings that mention remote work |
| Must mention | Keep a listing only if it contains at least one of these words |
| Exclude | Drop any listing containing one of these words (`senior, intern`) |
| Posted within | Drop listings older than N days |
| Pages per source | How many result pages to fetch per API |

Listings you have already seen are never added twice, even when two APIs return the same job.

## The tracker

Listings from a search land in **Discover** as *New*. From there:

- **Save** keeps it for later, **Mark sent** records that you applied, **✕** hides it.
- The **Tracker** tab shows a board with the columns *Saved, Sent, In interview, Offer, Rejected, Withdrawn*. Drag a card to change its status, or click it to add notes and see a dated history of every status change.
- **Log an application** adds a job you found somewhere else.

Everything is stored in a local SQLite file, `data/jobs.db`. Back it up or delete it as you like.

## Add any other job API

Copy `custom_providers.example.json` to `data/custom_providers.json`, edit it, and restart the app. The new source then appears in Discover and Settings. Each entry describes one API:

```json
[
  {
    "name": "myboard",
    "label": "My Job Board",
    "env_keys": ["MYBOARD_API_KEY"],
    "method": "GET",
    "url": "https://api.example.com/jobs?q={keywords}&where={location}&page={page}",
    "headers": { "Authorization": "Bearer {MYBOARD_API_KEY}" },
    "results_path": "data.jobs",
    "fields": { "title": "title", "company": "company.name", "location": "location",
                "url": "apply_url", "snippet": "description", "published": "posted_at" }
  }
]
```

- `{keywords}`, `{location}` and `{page}` are filled from your search; `{SOME_ENV_NAME}` is filled from your environment or `.env`, so secrets stay out of the file.
- For a POST API add `"method": "POST"` and a `"body": { ... }` using the same placeholders.
- `results_path` is the dotted path to the list of jobs in the response (`data.jobs`); leave it empty if the response is the list itself.
- `fields` maps our names to dotted paths inside each job. Only `title` and `url` are required.

Prefer code? Add a file in `jobtracker/providers/` with a `Provider` subclass (see `jooble.py`, about 40 lines) and list it in `providers/__init__.py`.

## Command line

```bash
python -m jobtracker                       # open the GUI
python -m jobtracker gui --port 9000       # choose a port
python -m jobtracker scrape --cv           # search the roles found in your cv/ folder
python -m jobtracker scrape                # repeat your last GUI search, store new jobs
python -m jobtracker scrape -k "data engineer" -l Berlin --exclude senior --days 7 --provider jooble
```

`scrape` is handy for a daily scheduled task (Windows Task Scheduler or cron); new jobs will be waiting in Discover.

## Privacy and fair use

- Your API keys live in `.env`, your tracker in `data/` and your CV in `cv/`; all are git-ignored.
- The server only listens on `127.0.0.1` and rejects requests from other sites.
- Use the APIs within their terms and rate limits. The app makes one request per page per source when you press Search.

## Project layout

```
jobtracker/
  providers/   one file per job API (+ custom.py for config-defined APIs)
  cv.py        reads your CV from cv/ and scores listings
  scraper.py   runs a search across providers and stores new jobs
  query.py     filters shared by every provider
  db.py        SQLite storage and application history
  server.py    local web server and JSON API
  static/      the GUI (a single HTML file)
```

## License

MIT
