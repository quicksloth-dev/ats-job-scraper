# Actor index — apify-ats-jobs

Which Actor to call for which request. All three are community Actors built by the author of this skill
(Quicksloth), paid per job saved. Read the live input schema before building an input:
`apify actors info "<ACTOR_ID>" --input --user-agent apify-awesome-skills/apify-ats-jobs 2>/dev/null`.

| Source | User intent | Actor ID | Tier | Notes |
|--------|-------------|----------|------|-------|
| Greenhouse, Lever, Ashby | Open jobs of named companies whose job pages are on `greenhouse.io`, `lever.co` or `ashbyhq.com` | `quicksloth/ats-jobs-scraper` | community | Pay per job. Input `companies` (required, up to 1,000): board URLs, `greenhouse:<board>`, `lever:<board>`, `lever-eu:<board>`, `ashby:<board>`, a careers-page URL or a plain name. Caps: `maxJobs`, `maxJobsPerCompany`. |
| Workday | Open jobs on `<company>.wd<N>.myworkdayjobs.com/<site>` or `wd<N>.myworkdaysite.com/recruiting/<company>/<site>` career sites | `quicksloth/workday-jobs-scraper` | community | Under maintenance since mid-November 2026: do not start (see the Workday note in SKILL.md). Pay per job. Input `companies` (required, up to 1,000): career-site URLs only, no names. `searchText` uses Workday's own search; `postedWithinDays` 1–30. Caps: `maxJobs`, `maxJobsPerCompany`. No salary fields. |
| Remote OK (remote only) | Latest remote jobs by tag, not tied to a company list | `quicksloth/remoteok-jobs-scraper` | community | Pay per job. Input `tags` (optional, up to 50; empty = all tags), `titleKeywords` recommended. Cap: `maxResults` (not `maxJobs`). |

## Input fields shared by the two ATS Actors

| Field | Type | Meaning |
|-------|------|---------|
| `titleKeywords` | array of strings | Keep a job if its title contains any of them (case-insensitive, part of a word is enough). |
| `locationKeywords` | array of strings | Keep a job if one of its locations contains any of them. On Workday this needs the posting details, so on a big site add `postedWithinDays` or `titleKeywords` first. |
| `remoteOnly` | boolean | Keep only jobs whose work type is remote; hybrid jobs are dropped even if a location says "Remote". |
| `includeDescription` | boolean | Add `descriptionText` (plain text, contact details removed). |
| `onlyNewJobs` | boolean | Return only jobs that are new or changed since the previous run with the same filters, or the same `stateKey`. |
| `stateKey` | string | Name of the only-new history (letters, digits, `-`, `_`, up to 60). One per scheduled task. |
| `maxJobsPerCompany` | integer | At most this many jobs per company or site: newest first, or in search order on Workday when `searchText` is set. Empty or 0 = no limit. |
| `maxJobs` | integer | Stop after this many jobs in total. Empty or 0 = no limit. |

## Routing rules

1. Open one job of the company: the domain of the job page decides the Actor. A careers page on the company's own
   domain often embeds Greenhouse, Lever or Ashby; the ATS Actor accepts that page and looks for the board on it.
2. Companies on several ATS (for example a Greenhouse board and a Workday site after an acquisition): call both Actors
   and concatenate the rows. The fields are the same, `id` is unique per row and `ats` says where each row came from.
3. Greenhouse boards on the EU domain (`job-boards.eu.greenhouse.io`) are not supported: the company is reported as
   failed and the run continues.
4. SmartRecruiters, Workable, iCIMS, Taleo and job aggregators are not covered: search the Store
   (`apify actors search "<ats> jobs" --json --limit 10 --user-agent apify-awesome-skills/apify-ats-jobs 2>/dev/null`).

Store pages: <https://apify.com/quicksloth/ats-jobs-scraper>, <https://apify.com/quicksloth/workday-jobs-scraper>,
<https://apify.com/quicksloth/remoteok-jobs-scraper>.
