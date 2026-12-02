# Free alternative — the vendors' own job-board APIs

When the user needs **one board, read once**, the ATS vendor's own public job-board API may be enough and costs
nothing: no Apify account and no token. Tell the user so when it covers the request. The Actors earn their price when
the user has many companies, mixes ATS, wants one schema, or wants only the new postings on a schedule.

This skill does not call these APIs itself. If the user wants to use them, point them to the vendor documentation:

| ATS | Vendor documentation |
|-----|----------------------|
| Greenhouse | Job Board API: <https://docs.greenhouse.io/job-board.html> ("Job Board data is publicly available, so authentication is not required for any GET endpoints") |
| Lever | Postings API: <https://github.com/lever/postings-api> |
| Ashby | Public job posting API: <https://developers.ashbyhq.com/docs/public-job-posting-api> |
| Remote OK | Public API with terms in its first element (attribution and a followed link back to each job): <https://remoteok.com/legal> |
| Workday | No public API is documented; career sites are read through the Workday Actor. Today neither the Actor nor a free route can be counted on for a whole site: the Actor is under maintenance (Workday career sites answer `429 Too Many Requests` to Apify's servers since mid-November 2026), and since 20 November 2026 Workday also answers 429 at times from a home connection, on `robots.txt` or after some pages of the job list. |

What the user gives up with the free route: each ATS has its own fields (no common schema, no normalized remote,
workplace or salary fields), there is no only-new history and no per-company summary, and every new ATS means new code.
