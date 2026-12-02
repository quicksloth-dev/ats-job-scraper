#!/usr/bin/env python3
"""Export the open jobs of Workday career sites (myworkdayjobs.com) to a CSV file.

Guide (how to find the address, limits, test results): https://quicksloth.dev/apify/workday-jobs/
Source: the JSON address each Workday career page loads its list from, /wday/cxs/<company>/<site>/jobs. Workday does
not document it for outside use, so it can change without notice.

Usage:
    python3 workday.py https://salesforce.wd12.myworkdayjobs.com/External_Career_Site
    python3 workday.py https://nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite \
        --search "data engineer" -o nvidia.csv

Only Python's standard library is used (Python 3.8 or later). Checks each site's robots.txt first, reads 20 jobs per
request with a one-second pause, and stops at Workday's cap of 2,000 postings per search.
Since 20 November 2026 Workday answers HTTP 429 to robots.txt or to the job list after a varying number of pages, so a
run usually stops before the end of a site; the rows read before the error stay in the CSV (see the guide).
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
import urllib.robotparser

PAGE_SIZE = 20  # Workday answers HTTP 400 above 20
MAX_LISTED = 2000  # Workday stops paging at 2,000 postings per search
USER_AGENT = "workday-jobs-script (+https://quicksloth.dev/apify/workday-jobs/)"
HEADERS = {"User-Agent": USER_AGENT, "Accept": "application/json", "Content-Type": "application/json"}


def split_site(address):
    """https://<tenant>.wdN.myworkdayjobs.com/<site> -> (host, tenant, site)."""
    url = urllib.parse.urlparse(address.strip() if "://" in address else "https://" + address.strip())
    host = (url.hostname or "").lower()
    if not host.endswith(".myworkdayjobs.com"):
        raise ValueError(f"{address}: not a Workday career site address "
                         "(expected https://<company>.wdN.myworkdayjobs.com/<site>)")
    parts = [p for p in url.path.split("/") if p]
    if parts and re.fullmatch(r"[a-z]{2}(-[A-Za-z]{2,4})?", parts[0]):
        parts = parts[1:]  # drop a language part such as "en-US"
    if not parts:
        raise ValueError(f"{address}: no site name after the domain (for example /External_Career_Site)")
    return host, host.split(".")[0], parts[0]


class RobotsError(Exception):
    """The site's robots.txt could not be read: the site is not exported."""


def allowed(host, path):
    """Read robots.txt with our own User-Agent. Only a 404 means "no rules"; any other answer stops the site."""
    url = f"https://{host}/robots.txt"
    robots = urllib.robotparser.RobotFileParser(url)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=30) as answer:
            if answer.status != 200:
                raise RobotsError(f"could not read robots.txt (HTTP {answer.status}): site not exported")
            robots.parse(answer.read().decode("utf-8", errors="replace").splitlines())
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return True  # no robots.txt: no rules
        raise RobotsError(f"could not read robots.txt (HTTP {error.code}): site not exported") from error
    except urllib.error.URLError as error:
        raise RobotsError(f"could not read robots.txt ({error.reason}): site not exported") from error
    return robots.can_fetch(USER_AGENT, f"https://{host}{path}")


def list_page(host, tenant, site, offset, search):
    body = json.dumps({"appliedFacets": {}, "limit": PAGE_SIZE, "offset": offset, "searchText": search}).encode()
    url = f"https://{host}/wday/cxs/{tenant}/{site}/jobs"
    request = urllib.request.Request(url, data=body, headers=HEADERS, method="POST")
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def explain(error):
    if isinstance(error, urllib.error.HTTPError) and error.code == 429:
        return ("HTTP 429 Too Many Requests: since November 2026 Workday limits how much of its job list one "
                "connection can read; the rows read before this are in the CSV. See https://quicksloth.dev/apify/workday-jobs/")
    if isinstance(error, urllib.error.HTTPError) and error.code in (404, 422):
        return (f"HTTP {error.code}: the company or site name in the address is wrong, or the career site moved. "
                "Open a job on the careers page and copy the address again.")
    if isinstance(error, urllib.error.HTTPError):
        return f"HTTP {error.code} {error.reason}"
    return str(getattr(error, "reason", error))


def export_site(writer, address, search):
    host, tenant, site = split_site(address)
    if not allowed(host, f"/wday/cxs/{tenant}/{site}/jobs"):
        print(f"SKIPPED  {tenant}/{site}: its robots.txt does not allow it", file=sys.stderr)
        return False
    count, no_link, total, offset = 0, 0, None, 0
    while offset < MAX_LISTED:
        page = list_page(host, tenant, site, offset, search)
        if total is None:
            total = page.get("total") or 0  # only the first page has it; it stops at 2000
        rows = page.get("jobPostings") or []
        for job in rows:
            if not job.get("externalPath"):
                no_link += 1  # seen on 30 November 2026: an item of the list without a job link
                continue
            url = f"https://{host}/{site}{job['externalPath']}"
            writer.writerow([f"{tenant}/{site}", job.get("title"), job.get("locationsText"), job.get("postedOn"), url])
            count += 1
        offset += PAGE_SIZE
        if len(rows) < PAGE_SIZE or offset >= min(total, MAX_LISTED):
            break
        time.sleep(1)  # be gentle: one page per second
    note = "  (Workday's 2,000-per-search cap: use --search to get the rest)" if total >= MAX_LISTED else ""
    print(f"{tenant}/{site}: {count} jobs{note}")
    if no_link:
        print(f"WARNING  {tenant}/{site}: {no_link} list items without a job link were left out", file=sys.stderr)
    return True


def main():
    parser = argparse.ArgumentParser(description="Export Workday career sites (myworkdayjobs.com) to CSV.")
    parser.add_argument("sites", nargs="+", metavar="CAREER_SITE_URL",
                        help="career site address, e.g. https://nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite")
    parser.add_argument("-s", "--search", default="",
                        help='optional search text, for example "data engineer" (Workday also searches the job text)')
    parser.add_argument("-o", "--output", default="workday_jobs.csv", help="CSV file to write (default: %(default)s)")
    args = parser.parse_args()

    try:
        for address in args.sites:
            split_site(address)
    except ValueError as error:
        parser.error(str(error))

    failed = []
    with open(args.output, "w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out)
        writer.writerow(["site", "title", "location", "posted", "url"])
        for n, address in enumerate(args.sites):
            if n:
                time.sleep(1)
            try:
                if not export_site(writer, address, args.search):
                    failed.append(address)
            except (RobotsError, urllib.error.URLError, OSError, ValueError) as error:
                print(f"ERROR  {address}: {explain(error)}", file=sys.stderr)
                failed.append(address)
    print(f"Saved {args.output}")
    if failed:
        print(f"{len(failed)} of {len(args.sites)} sites not exported", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
