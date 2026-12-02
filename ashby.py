#!/usr/bin/env python3
"""Export the jobs of one or more Ashby job boards to a CSV file, with salary where the employer publishes it.

Guide (fields, limits, test results): https://quicksloth.dev/apify/ashby-jobs/
API: Ashby Job Postings API, https://developers.ashbyhq.com/docs/public-job-posting-api (public, no key)

Usage:
    python3 ashby.py ramp notion
    python3 ashby.py https://jobs.ashbyhq.com/ramp -o ramp.csv

Only Python's standard library is used (Python 3.8 or later). One request per board, with a one-second pause.
Use the workplaceType column, not "remote" in the location, to tell remote jobs from hybrid ones.
"""
import argparse
import csv
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.ashbyhq.com/posting-api/job-board/{board}?includeCompensation=true"
USER_AGENT = "ashby-jobs-script (+https://quicksloth.dev/apify/ashby-jobs/)"
FIELDS = ["board", "id", "title", "department", "team", "location", "workplaceType",
          "employmentType", "publishedAt", "salaryMin", "salaryMax", "currency", "interval", "jobUrl"]


def board_name(value):
    """'ramp', 'ashby:ramp' or a job board URL -> 'ramp'."""
    value = value.strip()
    if value.lower().startswith("ashby:"):
        value = value.split(":", 1)[1]
    if "://" in value or "ashbyhq.com" in value:
        url = urllib.parse.urlparse(value if "://" in value else "https://" + value)
        if not (url.hostname or "").lower().endswith("ashbyhq.com"):
            raise ValueError(f"{value}: not an Ashby job board address (expected jobs.ashbyhq.com/<board>)")
        parts = [p for p in url.path.split("/") if p]
        if parts[:2] == ["posting-api", "job-board"]:  # an API address
            parts = parts[2:]
        value = urllib.parse.unquote(parts[0]) if parts else ""
    if not re.fullmatch(r"[A-Za-z0-9_. -]+", value):
        raise ValueError(f"{value!r}: not a valid Ashby board name")
    return value


def get_board(board):
    url = API.format(board=urllib.parse.quote(board))
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)["jobs"]


def salary(job):  # Ashby's summary range for the salary component, not each pay zone
    for part in (job.get("compensation") or {}).get("summaryComponents") or []:
        if part.get("compensationType") == "Salary":
            return part.get("minValue"), part.get("maxValue"), part.get("currencyCode"), part.get("interval")
    return None, None, None, None


def explain(error):
    if isinstance(error, urllib.error.HTTPError) and error.code == 404:
        return "board not found (HTTP 404): copy the name from the job board address, jobs.ashbyhq.com/<board>"
    if isinstance(error, urllib.error.HTTPError):
        return f"HTTP {error.code} {error.reason}"
    return str(getattr(error, "reason", error))


def main():
    parser = argparse.ArgumentParser(description="Export Ashby job boards to CSV (public Job Postings API, no key).")
    parser.add_argument("boards", nargs="+", metavar="BOARD",
                        help="board name (ramp), ashby:ramp or a board URL (https://jobs.ashbyhq.com/ramp)")
    parser.add_argument("-o", "--output", default="ashby_jobs.csv", help="CSV file to write (default: %(default)s)")
    args = parser.parse_args()

    try:
        boards = [board_name(b) for b in args.boards]
    except ValueError as error:
        parser.error(str(error))

    failed = []
    with open(args.output, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(FIELDS)
        for n, board in enumerate(boards):
            if n:
                time.sleep(1)  # one request per board, with a pause
            try:
                jobs = [j for j in get_board(board) if j.get("isListed", True)]  # skip direct-link-only jobs
            except (urllib.error.URLError, OSError, ValueError) as error:
                print(f"ERROR  {board}: {explain(error)}", file=sys.stderr)
                failed.append(board)
                continue
            for j in jobs:
                writer.writerow([board, j.get("id"), (j.get("title") or "").strip(), j.get("department"), j.get("team"),
                                 j.get("location"), j.get("workplaceType"), j.get("employmentType"),
                                 j.get("publishedAt"), *salary(j), j.get("jobUrl")])
            print(f"{board}: {len(jobs)} jobs")
    print(f"Saved {args.output}")
    if failed:
        print(f"{len(failed)} of {len(boards)} boards failed: {', '.join(failed)}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
