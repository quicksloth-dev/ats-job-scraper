# Gotchas — apify-ats-jobs

Cost guardrails, real limits and error recovery for `quicksloth/ats-jobs-scraper`,
`quicksloth/workday-jobs-scraper` and `quicksloth/remoteok-jobs-scraper`. Read this before a large or scheduled run.

## Cost guardrails

All three Actors are `PAY_PER_EVENT`: one `job` event per job saved to the dataset, plus the Actor's
`apify-actor-start` event (one per GB of run memory, minimum one; the defaults are 512 MB, 256 MB for Remote OK). Read
the live prices with `apify actors info "<ACTOR_ID>" --json --user-agent apify-awesome-skills/apify-ats-jobs 2>/dev/null`
(last entry of `pricingInfos`). The ATS Actor has a price per discount tier: the user's Apify plan decides which one
applies.

- **No cap unless you set one.** The Console form is prefilled with `maxJobs: 500` (`maxResults: 100` for Remote OK),
  but CLI, API and MCP runs start without that prefill: without `maxJobs`, a run on 200 companies saves every matching
  job, up to 100 on the free plan and up to the run's maximum cost. Always pass `maxJobs` (or `maxResults`); through
  MCP, use `call-actor` with `maxTotalChargeUsd` in `callOptions` when you need a hard cost cap.
- **Free plan: 100 jobs per run.** Users on the free Apify plan get at most 100 jobs per run, also with a higher
  `maxJobs`; the `OUTPUT` record says `stoppedBecause: "freePlanLimit"`. Paid plans have no such limit.
- **Check both `stoppedBecause` and each company's `error`.** On Workday a run cut by `maxJobs` can end with
  `stoppedBecause: null` (seen with `maxJobs` 48: 48 jobs saved, `null`); the company's `error` still says
  "Stopped: reached the "maxJobs" limit".
- **Estimate:** jobs expected × price per job, then the thresholds in SKILL.md (Cost).

## "Only new jobs" (scheduled runs)

- **The first run returns the matching jobs within the caps:** `maxJobs`, `maxJobsPerCompany`, 100 per run on the free
  plan, the run's maximum cost and, on Workday, 2,000 postings per search. Jobs cut by a limit stay unseen and come back
  in a later run if they are still listed then: Remote OK shows only about the latest 100 jobs per tag, so a job cut
  there can leave the list before the next run.
- **Jobs are marked as seen when they are saved to the dataset, before the next step of a pipeline runs.** If the step
  after the Actor fails (a Google Sheets or Slack node, an agent that crashes), or someone tests the Actor step on its
  own in n8n, Make or Zapier, those jobs will not be returned again. Recovery: read them from the dataset of that run
  (`apify datasets get-items <DATASET_ID> --format json --user-agent apify-awesome-skills/apify-ats-jobs 2>/dev/null`;
  unnamed datasets are kept for the account's data-retention period), or set a new `stateKey` to start a fresh history
  (the next run returns, and charges, every matching job again).
- **One history per filter set.** Without `stateKey`, changing a filter starts a new history and returns everything
  again. With `stateKey`, the name alone picks the history (still one record per board or career site): when a task's
  filters change, change its `stateKey` too. Two scheduled tasks with the same filters need two `stateKey` values.
- **What counts as changed.** ATS Actor: title, locations, department, team, remote or workplace type, employment type,
  URL, salary fields, or the update date where the ATS has one. Workday: only the title or the listed location.
  Remote OK: title, company, location, tags, salary or URL. Changes inside the description are never noticed.
- **The history forgets.** Workday keeps up to 10,000 postings per career site and Remote OK the 5,000 newest jobs; a
  forgotten posting that comes back is returned, and charged, again as new. A job taken off a Greenhouse, Lever or
  Ashby board and posted again later is returned as new; on Workday only when the previous run read the whole list;
  on Remote OK it stays seen while it is among the 5,000 newest.

## Source limits

| Source | Limit | What to do |
|--------|-------|------------|
| Workday | Since mid-November 2026 Workday career sites answer `429 Too Many Requests` to requests from Apify's servers, also on `robots.txt`, so runs fail; the Actor is marked "Under maintenance". | Do not start or schedule it while its Store page says so, and do not route around the limit with proxies. Tell the user. |
| Workday | At most 2,000 postings per search on one career site. The `OUTPUT` record notes it when the cap cut the list. | Narrower `searchText` (a job title), or `postedWithinDays` with `onlyNewJobs` on a schedule. |
| Workday | Workday's search also looks at the job text, so a broad `searchText` matches almost the whole site, and with `searchText` the list is in relevance order, so `postedWithinDays` no longer stops the reading early. | For alerts, use `titleKeywords` with `postedWithinDays` and no `searchText`. |
| Workday | The list labels postings older than 30 days only as "30+ days ago", so `postedWithinDays` goes from 1 to 30. No salary, department or team. | Do not promise salary data. |
| Workday | Needs the career-site URL, not a company name. A site whose robots.txt does not allow reading is `skipped`. | Open a job on the careers page and take the address up to the site name. |
| Remote OK | About the latest 100 jobs per tag (and about 100 for all tags). | Schedule with `onlyNewJobs` for a complete stream of a busy tag. |
| Remote OK | Tags are broad: jobs carry long tag lists. | Add `titleKeywords`. |
| Remote OK | Its API terms ask everyone who reuses the data to mention Remote OK as the source and link back to each job with a followed link, or API access may be suspended. | Keep `url` and `source` next to every job you show or publish. |
| Lever | One-second crawl delay; the Actor reads Lever boards in pages of 25 because Lever answers slowly. | Expect Lever-heavy runs to be slower; nothing to change. |
| Greenhouse EU | `job-boards.eu.greenhouse.io` boards are not supported. | Reported as failed; the other companies continue. |
| Lever, Ashby | `companyName` is `null` (the public APIs do not publish it). | Group by `board`, or keep a mapping from input to company. |

## Common errors

| Error | Cause | Fix |
|-------|-------|-----|
| `status: "failed"` with "No public Greenhouse, Lever or Ashby board found for …", "No Greenhouse, Lever or Ashby board found on this page" or "No public … job board named … (HTTP 404)" | A plain name or a careers page was not matched, the board name is wrong, or the company uses another ATS. | Use the board URL from one of the company's job pages; for `myworkdayjobs.com` use the Workday Actor (under maintenance: see the first Workday row of Source limits). |
| `status: "failed"` with "No public Workday career site …" | Wrong tenant or site name in the Workday URL. | Open the career site in a browser and copy the address up to the site name. |
| Run status `FAILED` | Every company or tag failed (one failure alone never stops the run), or the input was invalid ("Invalid input: …"). | Read the run's status message and the `OUTPUT` record for each reason. |
| `stoppedBecause: "maxJobs"` (ATS) or `"maxResults"` (Workday, Remote OK) | Your `maxJobs` / `maxResults` was reached. | Raise it if the user wants more and accepts the cost. |
| `stoppedBecause: "maxTotalChargeUsd"` | The run's maximum cost was reached. | Raise the cap or narrow the filters. |
| `status: "skipped"` | The same board appeared twice, a limit was reached before that company, or (Workday) robots.txt does not allow the site. | Nothing to fix for duplicates; for limits, see above. |
| Empty output and a non-zero exit from the CLI | `2>/dev/null` hid the error, for example "You are not logged in with your Apify account". | Run the command again without `2>/dev/null`; then `apify login` or set `APIFY_TOKEN`. |
| Zero jobs, no failures | Filters removed everything, or nothing is new in only-new mode. | Relax `titleKeywords`, `postedWithinDays` or `remoteOnly`. |
