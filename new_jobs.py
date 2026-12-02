#!/usr/bin/env python3
"""Print jobs that are new since the last run, for a list of Greenhouse, Lever and Ashby boards.

Guide (how to find each board, scheduling, limits): https://quicksloth.dev/apify/new-jobs/
APIs: the public job-board APIs of Greenhouse, Lever and Ashby (no key).

Usage:
    python3 new_jobs.py greenhouse:gitlab lever:spotify ashby:ramp
    python3 new_jobs.py greenhouse:gitlab --seen-file gitlab_seen.json

The first run prints every job, because every job is new the first time. The IDs already seen are kept in
seen_jobs.json (or --seen-file). Only Python's standard library is used (Python 3.8 or later).
"""
import argparse
import json
import pathlib
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

USER_AGENT = "new-jobs-script (+https://quicksloth.dev/apify/new-jobs/)"


def get_json(url, timeout=60):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def fetch(ats, board):
    b = urllib.parse.quote(board)
    if ats == "greenhouse":
        data = get_json(f"https://boards-api.greenhouse.io/v1/boards/{b}/jobs")
        return [(f"gh:{j['id']}", j["title"], (j.get("location") or {}).get("name"), j["absolute_url"])
                for j in data["jobs"]]
    if ats == "lever":  # the whole site in one answer; Lever can be slow, hence the longer timeout
        data = get_json(f"https://api.lever.co/v0/postings/{b}?mode=json", timeout=90)
        return [(f"lv:{j['id']}", j["text"], (j.get("categories") or {}).get("location"), j["hostedUrl"]) for j in data]
    if ats == "ashby":
        data = get_json(f"https://api.ashbyhq.com/posting-api/job-board/{b}")
        return [(f"ab:{j['id']}", j["title"], j.get("location"), j["jobUrl"]) for j in data["jobs"]]
    raise ValueError(f"Unknown ATS: {ats}")


def main():
    parser = argparse.ArgumentParser(description="Print new jobs since the last run (Greenhouse, Lever, Ashby).")
    parser.add_argument("boards", nargs="+", metavar="ATS:BOARD",
                        help="greenhouse:<board>, lever:<site> or ashby:<board>, e.g. greenhouse:gitlab")
    parser.add_argument("--seen-file", default="seen_jobs.json",
                        help="JSON file with the job IDs already seen (default: %(default)s)")
    args = parser.parse_args()

    entries = []
    for entry in args.boards:
        ats, _, board = entry.partition(":")
        if ats.lower() not in ("greenhouse", "lever", "ashby") or not board:
            parser.error(f"{entry!r}: write it as greenhouse:<board>, lever:<site> or ashby:<board>")
        entries.append((ats.lower(), board))

    seen_file = pathlib.Path(args.seen_file)
    seen = set(json.loads(seen_file.read_text(encoding="utf-8"))) if seen_file.exists() else set()
    failed, printed = [], 0
    for n, (ats, board) in enumerate(entries):
        if n:
            time.sleep(1)  # be gentle: Lever's robots.txt asks for one second between requests
        try:
            jobs = fetch(ats, board)
        except (urllib.error.URLError, OSError, ValueError, KeyError) as error:
            reason = "board not found (HTTP 404): check the name in a job page address" \
                if isinstance(error, urllib.error.HTTPError) and error.code == 404 else getattr(error, "reason", error)
            print(f"ERROR  {ats}:{board}: {reason}", file=sys.stderr)
            failed.append(f"{ats}:{board}")
            continue
        for job_id, title, location, url in jobs:
            if job_id not in seen:
                print(f"NEW  {board}  {title}  ({location})  {url}")
                seen.add(job_id)
                printed += 1
    # Saved even when a board failed, so the boards that worked are not printed again next time.
    with open(seen_file, "w", encoding="utf-8", newline="\n") as f:  # Path.write_text(newline=) needs Python 3.10
        f.write(json.dumps(sorted(seen)))
    print(f"{printed} new jobs; {len(seen)} job IDs in {seen_file}", file=sys.stderr)
    if failed:
        print(f"{len(failed)} of {len(entries)} boards failed: {', '.join(failed)}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
