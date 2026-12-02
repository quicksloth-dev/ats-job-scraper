#!/usr/bin/env python3
"""Export the jobs of one or more Lever job sites to a CSV file, with salary where the employer publishes it.

Guide (fields, limits, test results): https://quicksloth.dev/apify/lever-jobs/
API: Lever Postings API, https://github.com/lever/postings-api (public, no key)

Usage:
    python3 lever.py spotify outreach
    python3 lever.py https://jobs.lever.co/spotify -o spotify.csv

Only Python's standard library is used (Python 3.8 or later). Reads pages of 25 with a 90-second timeout and waits
one second after each request (Lever's robots.txt asks for a Crawl-delay of 1). Global instance only
(jobs.lever.co), not jobs.eu.lever.co.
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

API = "https://api.lever.co/v0/postings/{site}?mode=json&skip={skip}&limit={limit}"
USER_AGENT = "lever-jobs-script (+https://quicksloth.dev/apify/lever-jobs/)"
PAGE = 25  # small pages: Lever can be slow, and a big page may time out
FIELDS = ["site", "id", "title", "department", "team", "location", "workplaceType", "commitment",
          "createdAt", "salaryMin", "salaryMax", "currency", "interval", "hostedUrl"]


def site_name(value):
    """'spotify', 'lever:spotify' or a job site URL -> 'spotify'."""
    value = value.strip()
    if value.lower().startswith("lever:"):
        value = value.split(":", 1)[1]
    if "://" in value or "lever.co" in value:
        url = urllib.parse.urlparse(value if "://" in value else "https://" + value)
        host = (url.hostname or "").lower()
        if host.endswith("eu.lever.co"):
            raise ValueError(f"{value}: EU job sites (jobs.eu.lever.co) are not covered by this script")
        if not host.endswith("lever.co"):
            raise ValueError(f"{value}: not a Lever job site address (expected jobs.lever.co/<site>)")
        parts = [p for p in url.path.split("/") if p]
        if parts[:2] == ["v0", "postings"]:  # an API address
            parts = parts[2:]
        value = parts[0] if parts else ""
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", value):
        raise ValueError(f"{value!r}: not a valid Lever site name")
    return value


def get_page(site, skip):
    url = API.format(site=urllib.parse.quote(site), skip=skip, limit=PAGE)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=90) as response:
        return json.load(response)


def get_site(site):
    jobs, skip = [], 0
    while True:
        page = get_page(site, skip)
        jobs += page
        time.sleep(1)  # Lever's robots.txt asks for one second between requests
        if len(page) < PAGE:
            return jobs
        skip += PAGE


def explain(error):
    if isinstance(error, urllib.error.HTTPError) and error.code == 404:
        return "site not found (HTTP 404): copy the name from a job page address, jobs.lever.co/<site>/..."
    if isinstance(error, urllib.error.HTTPError):
        return f"HTTP {error.code} {error.reason}"
    return f"{getattr(error, 'reason', error)} (Lever can be slow: try again later)"


def main():
    parser = argparse.ArgumentParser(description="Export Lever job sites to CSV (public Postings API, no key).")
    parser.add_argument("sites", nargs="+", metavar="SITE",
                        help="site name (spotify), lever:spotify or a job site URL (https://jobs.lever.co/spotify)")
    parser.add_argument("-o", "--output", default="lever_jobs.csv", help="CSV file to write (default: %(default)s)")
    args = parser.parse_args()

    try:
        sites = [site_name(s) for s in args.sites]
    except ValueError as error:
        parser.error(str(error))

    failed = []
    with open(args.output, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(FIELDS)
        for site in sites:
            try:
                jobs = get_site(site)
            except (urllib.error.URLError, OSError, ValueError) as error:
                print(f"ERROR  {site}: {explain(error)}", file=sys.stderr)
                failed.append(site)
                continue
            for j in jobs:
                c, s = j.get("categories") or {}, j.get("salaryRange") or {}
                created = time.strftime("%Y-%m-%d", time.gmtime(j["createdAt"] / 1000)) if j.get("createdAt") else None
                writer.writerow([site, j["id"], (j.get("text") or "").strip(), c.get("department"), c.get("team"),
                                 c.get("location"), j.get("workplaceType"), c.get("commitment"), created,
                                 s.get("min"), s.get("max"), s.get("currency"), s.get("interval"), j.get("hostedUrl")])
            print(f"{site}: {len(jobs)} jobs")
            if not jobs:  # some unknown names answer HTTP 200 with an empty list instead of 404
                print(f"WARNING  {site}: 0 jobs. Check the site name in a job page address.", file=sys.stderr)
    print(f"Saved {args.output}")
    if failed:
        print(f"{len(failed)} of {len(sites)} sites failed: {', '.join(failed)}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
