#!/usr/bin/env python3
"""Export the jobs of one or more Greenhouse job boards to a CSV file, with salary where the employer publishes it.

Guide (fields, limits, test results): https://quicksloth.dev/apify/greenhouse-jobs/
API: Greenhouse Job Board API, https://docs.greenhouse.io/job-board.html (public, no key)

Usage:
    python3 greenhouse.py figma airbnb
    python3 greenhouse.py https://job-boards.greenhouse.io/figma -o figma.csv

Only Python's standard library is used (Python 3.8 or later). One request per board, with a one-second pause.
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

API = "https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true&pay_transparency=true"
USER_AGENT = "greenhouse-jobs-script (+https://quicksloth.dev/apify/greenhouse-jobs/)"
FIELDS = ["board", "id", "company", "title", "department", "location", "firstPublished", "updatedAt",
          "salaryMin", "salaryMax", "currency", "salaryTitle", "url"]


def board_token(value):
    """'figma', 'greenhouse:figma' or a job board URL -> 'figma'."""
    value = value.strip()
    if value.lower().startswith("greenhouse:"):
        value = value.split(":", 1)[1]
    if "://" in value or "greenhouse.io" in value:
        url = urllib.parse.urlparse(value if "://" in value else "https://" + value)
        host = (url.hostname or "").lower()
        if ".eu.greenhouse.io" in host:
            raise ValueError(f"{value}: boards on job-boards.eu.greenhouse.io are not covered by this script")
        if not host.endswith("greenhouse.io"):
            raise ValueError(f"{value}: not a Greenhouse job board address (expected job-boards.greenhouse.io/<board>)")
        embed = urllib.parse.parse_qs(url.query).get("for")  # boards.greenhouse.io/embed/job_board?for=<board>
        parts = [p for p in url.path.split("/") if p]
        value = embed[0] if embed else (parts[0] if parts else "")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", value):
        raise ValueError(f"{value!r}: not a valid board token")
    return value


def get_board(board):
    url = API.format(board=urllib.parse.quote(board))
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)["jobs"]


def amount(cents):  # Greenhouse sends amounts in cents
    if cents is None:
        return None
    value = cents / 100
    return int(value) if value.is_integer() else value  # 165000 rather than 165000.0 in the CSV


def salary(job):  # the first pay range only (a job can have several)
    for pay in job.get("pay_input_ranges") or []:
        return amount(pay.get("min_cents")), amount(pay.get("max_cents")), pay.get("currency_type"), pay.get("title")
    return None, None, None, None


def explain(error):
    if isinstance(error, urllib.error.HTTPError) and error.code == 404:
        return "board not found (HTTP 404): copy the token from the job board address, job-boards.greenhouse.io/<token>"
    if isinstance(error, urllib.error.HTTPError):
        return f"HTTP {error.code} {error.reason}"
    return str(getattr(error, "reason", error))


def main():
    parser = argparse.ArgumentParser(description="Export Greenhouse job boards to CSV (public Job Board API, no key).")
    parser.add_argument("boards", nargs="+", metavar="BOARD",
                        help="board token (figma), greenhouse:figma or a board URL "
                             "(https://job-boards.greenhouse.io/figma)")
    parser.add_argument("-o", "--output", default="greenhouse_jobs.csv",
                        help="CSV file to write (default: %(default)s)")
    args = parser.parse_args()

    try:
        boards = [board_token(b) for b in args.boards]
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
                jobs = get_board(board)
            except (urllib.error.URLError, OSError, ValueError) as error:
                print(f"ERROR  {board}: {explain(error)}", file=sys.stderr)
                failed.append(board)
                continue
            for j in jobs:
                department = (j.get("departments") or [{}])[0].get("name")
                writer.writerow([board, j["id"], j.get("company_name"), (j.get("title") or "").strip(), department,
                                 ((j.get("location") or {}).get("name") or "").strip(), j.get("first_published"),
                                 j.get("updated_at"), *salary(j), j.get("absolute_url")])
            print(f"{board}: {len(jobs)} jobs")
    print(f"Saved {args.output}")
    if failed:
        print(f"{len(failed)} of {len(boards)} boards failed: {', '.join(failed)}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
