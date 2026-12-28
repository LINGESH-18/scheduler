import argparse
import json
import logging
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
ARCHIVE = DATA / "all_items.jsonl"
CANDIDATES = DATA / "candidates.json"
PICKS = DATA / "picks.json"
DIGEST = ROOT / "digest.json"

GITHUB_GAP_SECONDS = 1.0
ARXIV_GAP_SECONDS = 3.5
CANDIDATES_PER_GROUP = 8
PAPER_CANDIDATES = 14
MAX_PICKS = 5
PAGE_DAYS = 60
NOTE_LIMIT = 220
BOUGHT_STAR_MINIMUM = 40
FORKS_PER_STAR_MINIMUM = 0.01

TOPICS = {
    "point-cloud": {
        "github": ['"point cloud"', "topic:point-cloud"],
        "arxiv": 'abs:"point cloud" OR abs:"point clouds"',
        "min_stars": 5,
        "paper_days": 14,
    },
    "lidar": {
        "github": ["lidar", "topic:lidar"],
        "arxiv": "abs:lidar",
        "min_stars": 5,
        "paper_days": 14,
    },
    "3d-reconstruction": {
        "github": ['"3d reconstruction"', "topic:3d-reconstruction"],
        "arxiv": 'abs:"3D reconstruction" OR abs:"gaussian splatting" OR abs:"multi-view stereo"',
        "min_stars": 5,
        "paper_days": 14,
    },
    "nerf": {
        "github": ['"neural radiance"', "topic:nerf"],
        "popular_term": "topic:nerf",
        "arxiv": 'abs:NeRF OR abs:"neural radiance field" OR abs:"neural radiance fields"',
        "min_stars": 3,
        "paper_days": 30,
    },
    "ransac": {
        "github": ["ransac"],
        "arxiv": 'abs:RANSAC OR abs:MAGSAC OR abs:"robust model fitting"',
        "min_stars": 1,
        "popular_stars": 5,
        "paper_days": 60,
    },
    "mmwave-radar": {
        "github": ["mmwave radar", "topic:mmwave"],
        "arxiv": 'abs:"mmwave radar" OR abs:"millimeter-wave radar" OR abs:"millimeter wave radar" OR abs:"4D radar"',
        "min_stars": 1,
        "paper_days": 45,
    },
}

ATOM = {"a": "http://www.w3.org/2005/Atom", "x": "http://arxiv.org/schemas/atom"}
BAIT = re.compile(r"crack|keygen|cheat|aimbot|portable|activat|free-download|full-version|-(pc|windows|download|install|setup|review)$")
CODE_LINK = re.compile(r"https?://github\.com/[\w.-]+/[\w.-]+")


def get_logger():
    logger = logging.getLogger("daily_3d_sensing")
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger


log = get_logger()


def wait_for_quota(headers):
    if headers.get("X-RateLimit-Remaining") != "0":
        return
    pause = int(headers.get("X-RateLimit-Reset", "0")) - time.time() + 2
    if pause > 0:
        log.info("GitHub search quota used, waiting %d s", pause)
        time.sleep(min(pause, 90))


def fetch(url, gap, attempts=4):
    for attempt in range(1, attempts + 1):
        time.sleep(gap)
        headers = {"User-Agent": "daily-digest/1.0"}
        if url.startswith("https://api.github.com/") and os.environ.get("GITHUB_TOKEN"):
            headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
        request = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                body = response.read()
                wait_for_quota(response.headers)
                return body
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            log.warning("attempt %d failed: %s", attempt, error)
            time.sleep(15 * attempt)
    return None


def clean(text):
    return " ".join((text or "").split())


def read_archive():
    if not ARCHIVE.exists():
        return []
    lines = ARCHIVE.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def github_search(query, sort):
    params = urllib.parse.urlencode({"q": query, "sort": sort, "order": "desc", "per_page": 100})
    body = fetch(f"https://api.github.com/search/repositories?{params}", GITHUB_GAP_SECONDS)
    return json.loads(body).get("items", []) if body else None


def looks_fake(repo):
    stars, forks = repo["stargazers_count"], repo["forks_count"]
    bought = stars >= BOUGHT_STAR_MINIMUM and forks < max(1, stars * FORKS_PER_STAR_MINIMUM)
    names = [repo["name"].lower(), *repo.get("topics", [])]
    bait = sum(1 for name in names if BAIT.search(name))
    return bought or bait >= 2


def project_record(repo, topic, group):
    return {
        "id": "gh:" + repo["full_name"].lower(),
        "topic": topic,
        "kind": "project",
        "group": group,
        "title": repo["full_name"],
        "url": repo["html_url"],
        "about": clean(repo["description"])[:300],
        "stars": repo["stargazers_count"],
        "language": repo["language"] or "",
        "created": repo["created_at"][:10],
        "updated": repo["pushed_at"][:10],
    }


def find_projects(topic, config, seen, today):
    recent = (today - timedelta(days=45)).isoformat()
    active = (today - timedelta(days=7)).isoformat()
    stars = config["min_stars"]
    searches = []
    for term in config["github"]:
        scope = "" if term.startswith("topic:") else " in:name,description,topics"
        searches.append(("new", f"{term}{scope} created:>={recent} stars:>={stars}"))
        searches.append(("active", f"{term}{scope} pushed:>={active} stars:>={stars * 3}"))
    popular = config.get("popular_stars", 20)
    popular_term = config.get("popular_term", config["github"][0])
    searches.append(("popular", f"{popular_term} in:name,description,topics stars:>={popular}"))
    found, fakes, failures = {}, set(), 0
    for group, query in searches:
        repos = github_search(query, "stars")
        if repos is None:
            failures += 1
            continue
        for repo in repos:
            record = project_record(repo, topic, group)
            if repo["archived"] or repo["fork"] or not record["about"] or record["id"] in seen:
                continue
            if looks_fake(repo):
                fakes.add(record["title"])
                continue
            found.setdefault(record["id"], record)
    picked = []
    for group in ("new", "active", "popular"):
        members = [record for record in found.values() if record["group"] == group]
        members.sort(key=lambda record: record["stars"], reverse=True)
        picked.extend(members[:CANDIDATES_PER_GROUP])
    log.info("%s: %d unseen projects, %d offered, %d dropped as fake", topic, len(found), len(picked), len(fakes))
    log.info("%s dropped: %s", topic, ", ".join(sorted(fakes)) or "none")
    return picked, failures


def plain_title(text):
    return clean(re.sub(r"[$^{}\\]", "", text))


def code_url(text):
    match = CODE_LINK.search(text)
    if not match:
        return ""
    return match.group(0).rstrip(".").removesuffix(".git").replace("http://", "https://")


def paper_record(entry, topic):
    link = entry.findtext("a:id", "", ATOM)
    paper_id = re.sub(r"v\d+$", "", link.rsplit("/abs/", 1)[-1])
    summary = clean(entry.findtext("a:summary", "", ATOM))
    comment = clean(entry.findtext("x:comment", "", ATOM))
    authors = [clean(author.findtext("a:name", "", ATOM)) for author in entry.findall("a:author", ATOM)]
    return {
        "id": "arxiv:" + paper_id,
        "topic": topic,
        "kind": "paper",
        "title": plain_title(entry.findtext("a:title", "", ATOM)),
        "url": f"https://arxiv.org/abs/{paper_id}",
        "about": summary[:900],
        "comment": comment[:160],
        "authors": authors[0] + (" et al." if len(authors) > 1 else "") if authors else "",
        "published": entry.findtext("a:published", "", ATOM)[:10],
        "code": code_url(f"{summary} {comment}"),
    }


def find_papers(topic, config, seen, today):
    params = urllib.parse.urlencode({
        "search_query": f"({config['arxiv']}) AND (cat:cs.* OR cat:eess.*)",
        "sortBy": "submittedDate",
        "sortOrder": "descending",
        "max_results": 60,
    })
    body = fetch(f"https://export.arxiv.org/api/query?{params}", ARXIV_GAP_SECONDS)
    if body is None:
        return [], 1
    oldest = (today - timedelta(days=config["paper_days"])).isoformat()
    records = [paper_record(entry, topic) for entry in ET.fromstring(body).findall("a:entry", ATOM)]
    fresh = [record for record in records if record["id"] not in seen and record["published"] >= oldest]
    log.info("%s: %d unseen papers", topic, len(fresh))
    return fresh[:PAPER_CANDIDATES], 0


def kept_candidates(today, only):
    if not only or not CANDIDATES.exists():
        return []
    payload = json.loads(CANDIDATES.read_text(encoding="utf-8"))
    if payload["day"] != today.isoformat():
        return []
    return [item for item in payload["items"] if item["topic"] != only]


def collect(today, only=None):
    chosen = {only: TOPICS[only]} if only else TOPICS
    seen = {item["id"] for item in read_archive() if item["day"] != today.isoformat()}
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [
            pool.submit(lambda find: [find(topic, config, seen, today) for topic, config in chosen.items()], finder)
            for finder in (find_projects, find_papers)
        ]
        results = [result for job in jobs for result in job.result()]
    candidates = kept_candidates(today, only) + [record for records, _ in results for record in records]
    failures = sum(failed for _, failed in results)
    DATA.mkdir(exist_ok=True)
    payload = {"day": today.isoformat(), "failed_searches": failures, "items": candidates}
    CANDIDATES.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    log.info("saved %d candidates, %d failed searches", len(candidates), failures)
    return 0 if candidates else 1


def is_dead(url):
    request = urllib.request.Request(url, headers={"User-Agent": "daily-digest/1.0"}, method="HEAD")
    try:
        with urllib.request.urlopen(request, timeout=20):
            return False
    except urllib.error.HTTPError as error:
        return error.code in (404, 410, 451)
    except (urllib.error.URLError, TimeoutError, ConnectionError):
        return False


def problems_in(picks, candidates):
    problems, counts, used = [], {}, set()
    for pick in picks:
        source = candidates.get((pick.get("topic"), pick.get("id")))
        label = f"{pick.get('topic')} {pick.get('id')}"
        if source is None:
            problems.append(f"{label}: not in candidates.json under that topic")
            continue
        if pick["id"] in used:
            problems.append(f"{label}: picked twice")
        used.add(pick["id"])
        note = clean(pick.get("note"))
        if not note or len(note) > NOTE_LIMIT:
            problems.append(f"{label}: note must be 1 to {NOTE_LIMIT} characters, has {len(note)}")
        key = (source["topic"], source["kind"])
        counts[key] = counts.get(key, 0) + 1
    for (topic, kind), count in counts.items():
        if count > MAX_PICKS:
            problems.append(f"{topic} {kind}: {count} picks, the limit is {MAX_PICKS}")
    if not picks:
        problems.append("no picks")
    return problems


def save(today):
    payload = json.loads(CANDIDATES.read_text(encoding="utf-8"))
    if payload["day"] != today.isoformat():
        log.error("candidates are from %s, run collect first", payload["day"])
        return 1
    candidates = {(item["topic"], item["id"]): item for item in payload["items"]}
    picks = json.loads(PICKS.read_text(encoding="utf-8"))
    problems = problems_in(picks, candidates)
    if problems:
        for problem in problems:
            log.error(problem)
        return 1
    keep = ("id", "topic", "kind", "title", "url", "stars", "language", "created", "updated", "authors", "published", "code")
    items = [item for item in read_archive() if item["day"] != payload["day"]]
    for pick in picks:
        source = candidates[(pick["topic"], pick["id"])]
        record = {"day": payload["day"], "note": clean(pick["note"])}
        record.update({key: source[key] for key in keep if source.get(key) not in (None, "")})
        if "code" in record and is_dead(record["code"]):
            log.warning("%s: dropped dead code link %s", record["id"], record.pop("code"))
        items.append(record)
    items.sort(key=lambda item: item["day"], reverse=True)
    lines = [json.dumps(item, ensure_ascii=False) for item in items]
    ARCHIVE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    days = sorted({item["day"] for item in items}, reverse=True)[:PAGE_DAYS]
    recent = [line for item, line in zip(items, lines) if item["day"] in days]
    DIGEST.write_text("[\n" + ",\n".join(recent) + "\n]\n", encoding="utf-8")
    log.info("saved %d picks for %s, page holds %d days", len(picks), payload["day"], len(days))
    return 0


def show(topic):
    payload = json.loads(CANDIDATES.read_text(encoding="utf-8"))
    sys.stdout.reconfigure(encoding="utf-8")
    print(f"day {payload['day']}, failed searches {payload['failed_searches']}")
    for item in payload["items"]:
        if item["topic"] != topic:
            continue
        if item["kind"] == "project":
            facts = f"{item['group']}, {item['stars']} stars, created {item['created']}, updated {item['updated']}, {item['language'] or 'no code language'}"
        else:
            facts = f"paper, {item['published']}, {'has code' if item['code'] else 'no code link'}"
        print(f"\n{item['id']} [{facts}]\n{item['title']}: {item['about'][:600]}")
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=("collect", "show", "save"))
    parser.add_argument("topic", nargs="?", choices=tuple(TOPICS))
    options = parser.parse_args()
    if options.step == "show":
        if not options.topic:
            parser.error("show needs a topic")
        return show(options.topic)
    today = datetime.now().date()
    return collect(today, options.topic) if options.step == "collect" else save(today)


if __name__ == "__main__":
    sys.exit(main())
