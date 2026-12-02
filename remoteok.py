#!/usr/bin/env python3
"""Export the latest Remote OK jobs for one or more tags to a CSV file, with the link back Remote OK asks for.

Guide (fields, limits, test results): https://quicksloth.dev/apify/remoteok-jobs/
Source: the public Remote OK API, https://remoteok.com/api (no key). Jobs come from Remote OK (https://remoteok.com).

Remote OK's API terms (the "legal" item of every answer) ask you to link back to each job's URL on Remote OK with a
followed link (no rel="nofollow"), to mention Remote OK as the source, and not to use the Remote OK logo without
written permission. Each CSV row therefore keeps "Remote OK" in the source column and the job's url; the script
prints the current terms from the API at the end of each run. Remote OK's robots.txt also says ai-train=no.

Usage:
    python3 remoteok.py python devops
    python3 remoteok.py python -o python_jobs.csv

Only Python's standard library is used (Python 3.8 or later). It follows the Crawl-delay of Remote OK's robots.txt
(1 second on 4 November 2026) between requests.
"""
import argparse
import csv
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser

API = "https://remoteok.com/api?tag={tag}"
ROBOTS = "https://remoteok.com/robots.txt"
USER_AGENT = "remoteok-jobs-script (+https://quicksloth.dev/apify/remoteok-jobs/)"
FIELDS = ["tag", "id", "posted", "company", "title", "location", "salaryMin", "salaryMax", "tags", "source", "url"]


def politeness():
    """Read robots.txt: is /api allowed for us, and how many seconds between requests (at least 1)."""
    robots = urllib.robotparser.RobotFileParser(ROBOTS)
    # Read robots.txt with our own User-Agent: the default one of urllib may be refused.
    request = urllib.request.Request(ROBOTS, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=30) as answer:
        robots.parse(answer.read().decode("utf-8", errors="replace").splitlines())
    delay = robots.crawl_delay(USER_AGENT) or 1
    return robots.can_fetch(USER_AGENT, API.format(tag="python")), max(float(delay), 1.0)


def get_answer(tag):
    url = API.format(tag=urllib.parse.quote(tag))
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        data = json.load(response)
    legal = next((item["legal"] for item in data if isinstance(item, dict) and "legal" in item), None)
    jobs = [item for item in data if isinstance(item, dict) and "legal" not in item and item.get("id")]
    return jobs, legal  # the first item is Remote OK's legal notice, not a job


def has_tag(job, tag):  # ?tag= also matches tags that only contain the word ("ux" finds "linux")
    wanted = tag.lower().replace(" ", "-")
    return any(t.lower().replace(" ", "-") == wanted for t in job.get("tags") or [])


def salary(value):  # Remote OK sends 0 when there is no salary
    return value or None


def main():
    parser = argparse.ArgumentParser(description="Export the latest Remote OK jobs of some tags to CSV (public API).")
    parser.add_argument("tags", nargs="+", metavar="TAG",
                        help="Remote OK tag, for example python, devops, customer-support")
    parser.add_argument("-o", "--output", default="remoteok_jobs.csv", help="CSV file to write (default: %(default)s)")
    args = parser.parse_args()

    try:
        ok, delay = politeness()
    except (urllib.error.URLError, OSError) as error:
        print(f"ERROR  could not read {ROBOTS}: {getattr(error, 'reason', error)}", file=sys.stderr)
        sys.exit(1)
    if not ok:
        print(f"ERROR  {ROBOTS} does not allow /api for this script any more: stopping.", file=sys.stderr)
        sys.exit(1)

    seen, failed, legal = set(), [], None
    with open(args.output, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(FIELDS)
        for n, tag in enumerate(args.tags):
            if n:
                time.sleep(delay)  # Remote OK's robots.txt asks for one second between requests
            try:
                answer, legal = get_answer(tag)
            except (urllib.error.URLError, OSError, ValueError) as error:
                reason = f"HTTP {error.code} {error.reason}" if isinstance(error, urllib.error.HTTPError) else \
                    getattr(error, "reason", error)
                print(f"ERROR  {tag}: {reason}", file=sys.stderr)
                failed.append(tag)
                continue
            jobs = [j for j in answer if has_tag(j, tag)]
            new = [j for j in jobs if j["id"] not in seen]  # a job can carry several of your tags
            for j in new:
                seen.add(j["id"])
                writer.writerow([tag, j["id"], j.get("date"), j.get("company"), j.get("position"),
                                 j.get("location") or None, salary(j.get("salary_min")), salary(j.get("salary_max")),
                                 "|".join(j.get("tags") or []), "Remote OK", j.get("url")])
            print(f"{tag}: {len(jobs)} jobs, {len(new)} new in this file")
            if not jobs:
                print(f"WARNING  {tag}: no job carries this tag right now. Check the tag on remoteok.com.",
                      file=sys.stderr)
    print(f"Saved {args.output}. Source: Remote OK, https://remoteok.com")
    if legal:
        print("Remote OK API terms, as the API sent them today:\n" + legal.strip())
    if failed:
        print(f"{len(failed)} of {len(args.tags)} tags failed: {', '.join(failed)}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
