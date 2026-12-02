# Job board scripts: Greenhouse, Lever, Ashby, Workday and Remote OK to CSV

Free Python scripts that export the open jobs of a company, with the salary where the employer publishes it, from
the public job boards behind most careers pages: **Greenhouse**, **Lever**, **Ashby** and **Workday** (Workday is
limited since 20 November 2026, see below), plus remote jobs from **Remote OK**. One file per source, no API key, only Python's standard library (Python 3.8 or later). Each script
writes a CSV you can open in a spreadsheet.

Each script comes from a guide on [quicksloth.dev](https://quicksloth.dev/apify/) that explains the endpoint, its
fields, its limits and what we got when we tried it on real job boards.

| Source | Script | Public endpoint | Salary | Guide |
|---|---|---|---|---|
| Greenhouse | [`greenhouse.py`](greenhouse.py) | `GET boards-api.greenhouse.io/v1/boards/<board>/jobs?content=true&pay_transparency=true` | where published | [Greenhouse Job Board API](https://quicksloth.dev/apify/greenhouse-jobs/) |
| Lever | [`lever.py`](lever.py) | `GET api.lever.co/v0/postings/<site>?mode=json&skip=<n>&limit=25` | where published | [Lever Postings API](https://quicksloth.dev/apify/lever-jobs/) |
| Ashby | [`ashby.py`](ashby.py) | `GET api.ashbyhq.com/posting-api/job-board/<board>?includeCompensation=true` | where published | [Ashby job board API](https://quicksloth.dev/apify/ashby-jobs/) |
| Workday | [`workday.py`](workday.py), often stopped by Workday since 20 November 2026 ([why](#workday-workdaypy)) | `POST <company>.wdN.myworkdayjobs.com/wday/cxs/<company>/<site>/jobs` | no | [Workday career sites](https://quicksloth.dev/apify/workday-jobs/) |
| Remote OK | [`remoteok.py`](remoteok.py) | `GET remoteok.com/api?tag=<tag>` | where published (USD) | [Remote OK API](https://quicksloth.dev/apify/remoteok-jobs/) |
| Greenhouse + Lever + Ashby, new jobs only | [`new_jobs.py`](new_jobs.py) | the three above | no | [Monitor new jobs at a list of companies](https://quicksloth.dev/apify/new-jobs/) |

**Need it without code, or only new postings? The same data as a pay-per-event Actor:**
[ATS Jobs Scraper](https://apify.com/quicksloth/ats-jobs-scraper) (Greenhouse, Lever, Ashby),
[Workday Jobs Scraper](https://apify.com/quicksloth/workday-jobs-scraper) (marked "Under maintenance" on Apify: since
mid-November 2026 Workday career sites answer its runs with HTTP 429) and
[Remote OK Jobs Scraper](https://apify.com/quicksloth/remoteok-jobs-scraper) on the Apify Store, by the same author:
one schema for the four ATS, filters, scheduled runs and an "only new or changed jobs" mode. Prices are on each
Actor's page.

## Quick start

```bash
git clone https://github.com/quicksloth-dev/ats-job-scraper.git
cd ats-job-scraper
python3 greenhouse.py figma airbnb
```

There is nothing to install. Every script takes the boards (or tags) as arguments and `-o FILE` for the output file,
and `--help` lists the options. A board that fails is reported and the others continue; the script then exits with
code 1, so a scheduler or a shell script can tell.

### How to find the board name

Open the company's careers page and click any job. The address of the job page tells you the system and the name:

| Job page address looks like | Script | What to pass |
|---|---|---|
| `job-boards.greenhouse.io/figma/jobs/…` or `boards.greenhouse.io/figma` | `greenhouse.py` | `figma` or the board URL |
| `jobs.lever.co/spotify/…` | `lever.py` | `spotify` or the job site URL |
| `jobs.ashbyhq.com/ramp/…` | `ashby.py` | `ramp` or the board URL |
| `salesforce.wd12.myworkdayjobs.com/External_Career_Site/job/…` | `workday.py` | the part before `/job/` |

If the careers page sits on the company's own domain, look for `greenhouse`, `lever` or `ashbyhq` in the address of
the **Apply** button or in the page source (for Greenhouse also `gh_jid` in a job address). There is no directory of
companies: you start from your own list.

## The scripts

### Greenhouse: `greenhouse.py`

```bash
python3 greenhouse.py figma airbnb
python3 greenhouse.py https://job-boards.greenhouse.io/figma -o figma.csv
```

Columns: `board, id, company, title, department, location, firstPublished, updatedAt, salaryMin, salaryMax, currency,
salaryTitle, url`. One request per board, with a one-second pause. Amounts come in cents from the API and are written
in units. Keeps the first pay range of a job (a job can have several); the period ("per year") is only in
`salaryTitle`, when the employer writes it. Boards on `job-boards.eu.greenhouse.io` are not covered.

### Lever: `lever.py`

```bash
python3 lever.py spotify outreach
python3 lever.py https://jobs.lever.co/spotify -o spotify.csv
```

Columns: `site, id, title, department, team, location, workplaceType, commitment, createdAt, salaryMin, salaryMax,
currency, interval, hostedUrl`. Lever can answer slowly (on one day in October 2026 a page of 100 jobs did not arrive
in 30 seconds), so the script reads pages of 25 with a 90-second timeout and waits one second after each request, as
Lever's `robots.txt` asks. Only the global instance (`jobs.lever.co`), not `jobs.eu.lever.co`. Lever has no company
name field. Some unknown site names answer with an empty list instead of an error: the script warns when a site
returns 0 jobs.

### Ashby: `ashby.py`

```bash
python3 ashby.py ramp notion
python3 ashby.py https://jobs.ashbyhq.com/ramp -o ramp.csv
```

Columns: `board, id, title, department, team, location, workplaceType, employmentType, publishedAt, salaryMin,
salaryMax, currency, interval, jobUrl`. Jobs meant to be reached only by direct link (`isListed: false`) are left out.
To tell remote jobs from hybrid ones, use `workplaceType`: the API's `isRemote` is also true for hybrid jobs. The
salary is Ashby's summary range, not each pay zone. Ashby has no company name field.

### Workday: `workday.py`

```bash
python3 workday.py https://salesforce.wd12.myworkdayjobs.com/External_Career_Site
python3 workday.py https://nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite --search "data engineer" -o nvidia.csv
```

**Since 20 November 2026 Workday often stops this script before the end of a site.** On the sites we tried
(Salesforce, NVIDIA), from our home connection and with a pause between requests, Workday answers `429 Too Many
Requests` at times, sometimes already on `robots.txt` and sometimes after some pages of the job list: on 20 November we
got 80 Salesforce jobs before the error; on 30 November, in three runs, Salesforce gave 0, 1,563 (the whole site) and
1,563 jobs, NVIDIA between 0 and 1,420 and never the whole site; on 2 December both sites answered 429 already on
`robots.txt`. The script then reports the site as not exported and
exits with code 1; the rows read before the error stay in the CSV. We keep it here for anyone who wants to try it, but
you cannot count on a whole career site, and we do not work around the limit (no proxies, no browser imitation). We
will update this section if the limit goes away.

Columns: `site, title, location, posted, url`. The script reads the JSON list each Workday career page loads, 20
jobs per request with a one-second pause, and first checks the site's `robots.txt` (a site that does not allow it is
skipped). Conditions to know:

- **At most 2,000 jobs per search.** When a site has more open jobs, Workday's list stops at 2,000. The script says
  so; use `--search` with a job title or a skill to get the rest. Workday's search also looks at the job text, so
  broad words match almost everything (on NVIDIA on 4 November 2026, "data engineer" matched 1,643 jobs, 4 of them
  with those words in the title).
- **Only what the list shows:** title, the first location or a count such as "3 Locations", and a relative date such
  as "Posted Today" or "Posted 30+ Days Ago". Every other field (all locations, remote or hybrid, the posting date as a
  date, the description) needs one more request per job. Workday does not publish salary, department or team as
  fields.
- **Not a documented API.** Workday does not document this address for outside use, so it can change without notice.
  An HTTP 404 or 422 usually means the company or site name in the address is wrong, or the career site moved.

### Remote OK: `remoteok.py`

```bash
python3 remoteok.py python devops
python3 remoteok.py python -o python_jobs.csv
```

Columns: `tag, id, posted, company, title, location, salaryMin, salaryMax, tags, source, url`. The script skips the
API's first item (a legal notice, not a job), keeps only jobs that really carry the tag (`?tag=ux` also returns
"linux" jobs), writes a job listed under two of your tags once, and waits between requests as long as Remote OK's
`robots.txt` asks (`Crawl-delay: 1` on 2 December 2026). At the end it prints the API terms as the API sends them.
Conditions to know: one request returns only the latest jobs of a tag, with no paging (100 for python on 4 November
2026, 29 on 2 December), so a busy tag needs regular runs; a tag with no jobs gives a warning, not an error; salaries are in US dollars, usually per
year, and 0 in the API becomes an empty cell.

### New jobs only: `new_jobs.py`

```bash
python3 new_jobs.py greenhouse:gitlab lever:spotify ashby:ramp
```

Prints the jobs that are new since the last run and keeps the IDs already seen in `seen_jobs.json` (change it with
`--seen-file`). The first run prints every job, because every job is new the first time. It does not notice when a
job changes (a new title or salary), and the three systems return different fields, so you get title, location and
link only. To run it every day, use cron on Linux or macOS, for example
`0 8 * * 1-5 cd /path/to/folder && python3 new_jobs.py greenhouse:gitlab >> new_jobs.log`, or Task Scheduler on
Windows.

## Tested on 2 December 2026

| Command | Rows | Columns | With a salary | Time |
|---|---|---|---|---|
| `greenhouse.py figma airbnb` | 324 (136 + 188) | 13 | 244 | 2.4 s |
| `lever.py spotify outreach` | 115 (103 + 12) | 14 | 9 | 33.4 s |
| `ashby.py ramp notion` | 359 (181 + 178) | 14 | 174 | 2.5 s |
| `workday.py` Salesforce and NVIDIA | 0: `HTTP 429` already on `robots.txt` for both sites, exit code 1 (on 30 November, in three runs: Salesforce 0, 1,563 and 1,563; NVIDIA 0 to 1,420) | 5 | not published | 2.1 s |
| `remoteok.py python devops ux` | 60 (python 29; devops 33, of which 2 already written as python; ux 0) | 11 | 8 | 5.3 s |
| `new_jobs.py greenhouse:gitlab lever:spotify ashby:ramp` | 524 new, then 0 on the second run | | | 5.1 s |

On 4 November 2026, before the Workday limit, `workday.py` exported 3,547 jobs from Salesforce and NVIDIA (1,547 +
2,000: NVIDIA hit the 2,000 cap) in 5 min 39 s.

Job counts change every day. A wrong board name gives a clear message and exit code 1, for example
`ERROR  zzzz-not-a-board-qs: board not found (HTTP 404): copy the token from the job board address, job-boards.greenhouse.io/<token>`.

## Is it allowed?

Greenhouse, Lever and Ashby document these APIs for companies that build their own careers pages, and reading the
published jobs needs no login or key. Greenhouse says that "Job Board data is publicly available"; Lever notes that
published postings "may be scraped by third parties"; these are statements about access, not permissions for every
use. Workday career pages are public pages, but Workday does not offer the JSON address as a public API and
`robots.txt` differs from company to company (the script checks it). Keep a gentle pace, as the scripts do, and check
that your use of the job texts is allowed where you are. The scripts return job data only: no recruiter or contact
fields, and no descriptions.

## Attribution: Remote OK

Jobs exported by `remoteok.py` come from [Remote OK](https://remoteok.com), through its public API. Its terms, in the
`legal` item of every API answer (read on 30 November 2026), ask anyone who reuses the jobs to:

- **link back to each job's URL on Remote OK with a followed link** (no `rel="nofollow"`): the `url` column;
- **mention Remote OK as the source**: the `source` column;
- **not use the Remote OK logo** without written permission (the script does not export it), and use the name Remote OK.

The terms say Remote OK may suspend API access if you do not. Remote OK's `robots.txt` also carries the content signal
`ai-train=no`: Remote OK does not allow its content to be collected for training AI models.

## AI agents: the `apify-ats-jobs` skill

The [`skills/apify-ats-jobs`](skills/apify-ats-jobs/) folder is an agent skill (`SKILL.md`) that teaches an AI agent
(for example Claude Code, or any agent that reads `SKILL.md` skills) to pull jobs from Greenhouse, Lever, Ashby, Workday (its Actor
is under maintenance, see above) and Remote OK through the three Apify Actors above, with the cost caps and traps written down. It uses the Actors, so
it needs an Apify account and token. Install it with:

```bash
npx skills add quicksloth-dev/ats-job-scraper
```

## License and credits

[MIT](LICENSE). By [Quicksloth](https://quicksloth.dev), an independent developer. Written with AI tools and checked by
Quicksloth; every script was run on the job boards named above on the date shown. Quicksloth is not affiliated with
Greenhouse, Lever, Ashby, Workday, Remote OK, Apify or the companies named. Greenhouse, Lever, Ashby, Workday,
Remote OK and Apify are trademarks of their respective owners. Questions or a board that stopped working: open an
issue.
