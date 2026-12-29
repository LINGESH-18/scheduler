import argparse
import html
import json
import logging
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
PLAN = ROOT / "plan.json"
ARCHIVE = DATA / "all_days.jsonl"
CANDIDATES = DATA / "candidates.json"
LESSON = DATA / "lesson.json"
PAGE_DATA = ROOT / "days.json"

INDIA = timezone(timedelta(hours=5, minutes=30))
START = date(2026, 12, 28)
PER_FEED = 14
PAGE_DAYS = 400
AGENT = {"User-Agent": "Mozilla/5.0 (compatible; daily-digest/1.0)"}

HINDU = "https://www.thehindu.com/{}/feeder/default.rss"
FEEDS = {
    "Indian Express, UPSC": ("https://indianexpress.com/section/upsc-current-affairs/feed/", 48),
    "Indian Express, Explained": ("https://indianexpress.com/section/explained/feed/", 36),
    "The Hindu, National": (HINDU.format("news/national"), 24),
    "The Hindu, Editorial": (HINDU.format("opinion/editorial"), 36),
    "The Hindu, Opinion": (HINDU.format("opinion/lead"), 48),
    "The Hindu, Economy": (HINDU.format("business/Economy"), 36),
    "The Hindu, Environment": (HINDU.format("sci-tech/energy-and-environment"), 48),
    "The Hindu, Science": (HINDU.format("sci-tech/science"), 48),
    "The Hindu, World": (HINDU.format("news/international"), 24),
    "Down To Earth": ("https://www.downtoearth.org.in/feed", 48),
    "Mongabay India": ("https://india.mongabay.com/feed/", 72),
    "The Hindu, Tamil Nadu": (HINDU.format("news/national/tamil-nadu"), 24),
    "The Hindu, Karnataka": (HINDU.format("news/national/karnataka"), 24),
    "The Hindu, Kerala": (HINDU.format("news/national/kerala"), 24),
    "The Hindu, Andhra Pradesh": (HINDU.format("news/national/andhra-pradesh"), 24),
    "The Hindu, Telangana": (HINDU.format("news/national/telangana"), 24),
    "The Hindu, Other States": (HINDU.format("news/national/other-states"), 36),
}
SUBJECTS = ("Polity", "Economy", "History and culture", "Geography", "Environment", "Science and tech", "World", "Security", "Society")
PAPERS = ("Prelims", "GS1", "GS2", "GS3", "GS4", "Essay")


def get_logger():
    logger = logging.getLogger("daily_upsc")
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger


log = get_logger()


def clean(text):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text or "")).split())


def download(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=30) as response:
        return response.read()


def read_archive():
    if not ARCHIVE.exists():
        return []
    return [json.loads(line) for line in ARCHIVE.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_days(days):
    days = sorted(days, key=lambda record: record["day"], reverse=True)
    ARCHIVE.write_text("\n".join(json.dumps(day, ensure_ascii=False) for day in days) + "\n", encoding="utf-8")
    page = [json.dumps({"day": day["day"], "news": day["news"]}, ensure_ascii=False) for day in days[:PAGE_DAYS]]
    PAGE_DATA.write_text("[\n" + ",\n".join(page) + "\n]\n", encoding="utf-8")


def plan_for(day):
    subjects = json.loads(PLAN.read_text(encoding="utf-8"))
    entry = subjects[day.weekday()]
    week = max(0, (day - START).days // 7)
    return {"subject": entry["subject"], "topic": entry["topics"][week % len(entry["topics"])], "read": entry["read"]}


def read_feed(name, url, hours, seen, now):
    try:
        root = ET.fromstring(download(url))
    except (urllib.error.URLError, TimeoutError, ConnectionError, ET.ParseError) as error:
        log.warning("%s failed: %s", name, error)
        return None
    records = []
    for item in root.iter("item"):
        link = (item.findtext("link") or "").strip().split("?")[0]
        stamp = item.findtext("pubDate")
        if not link.startswith("https://") or link in seen or not stamp:
            continue
        published = parsedate_to_datetime(stamp.strip())
        published = published if published.tzinfo else published.replace(tzinfo=INDIA)
        if now - published > timedelta(hours=hours):
            continue
        records.append({
            "url": link,
            "source": name.split(",")[0],
            "feed": name,
            "headline": clean(item.findtext("title")),
            "about": clean(item.findtext("description"))[:320],
            "published": published.astimezone(INDIA).date().isoformat(),
        })
    return records[:PER_FEED]


def collect(now):
    today = now.date().isoformat()
    seen = {news["url"] for day in read_archive() if day["day"] != today for news in day["news"]}
    with ThreadPoolExecutor(max_workers=6) as pool:
        jobs = [pool.submit(read_feed, name, url, hours, seen, now) for name, (url, hours) in FEEDS.items()]
        results = [job.result() for job in jobs]
    items, used = [], set()
    for records in results:
        for record in records or []:
            if record["url"] not in used:
                used.add(record["url"])
                items.append({"id": f"n{len(items) + 1}", **record})
    failed = [name for name, records in zip(FEEDS, results) if records is None]
    DATA.mkdir(exist_ok=True)
    payload = {"day": today, "failed_feeds": failed, "plan": plan_for(now.date()), "items": items}
    CANDIDATES.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    log.info("saved %d news items, failed feeds: %s", len(items), ", ".join(failed) or "none")
    return 0 if items else 1


def show():
    payload = json.loads(CANDIDATES.read_text(encoding="utf-8"))
    print(f"day {payload['day']}\nplan {json.dumps(payload['plan'], ensure_ascii=False)}")
    print(f"failed feeds: {payload['failed_feeds'] or 'none'}\n\nQuestions already used, do not repeat:")
    for day in read_archive()[:21]:
        if day["day"] != payload["day"]:
            print("\n".join(f"- {question['q'][:140]}" for question in day["mcq"] + [day["csat"]]))
    feed = ""
    for item in payload["items"]:
        if item["feed"] != feed:
            feed = item["feed"]
            print(f"\n## {feed}")
        print(f"{item['id']} [{item['published']}] {item['headline']} | {item['about'][:220]}")
    return 0


def read_article(news_id):
    items = {item["id"]: item for item in json.loads(CANDIDATES.read_text(encoding="utf-8"))["items"]}
    if news_id not in items:
        log.error("%s is not in candidates.json", news_id)
        return 1
    try:
        page = download(items[news_id]["url"]).decode("utf-8", "ignore")
    except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
        log.error("%s could not be opened: %s", news_id, error)
        return 1
    page = re.sub(r"(?s)<(script|style|header|footer|nav)\b.*?</\1>", " ", page)
    paragraphs = [clean(text) for text in re.findall(r"(?s)<p\b[^>]*>(.*?)</p>", page)]
    print(f"{news_id} {items[news_id]['headline']}\n" + "\n".join(text for text in paragraphs if len(text) > 60)[:3500])
    return 0


def question_problems(name, question):
    problems = []
    options = question.get("options", [])
    if len(options) != 4 or len(set(options)) != 4:
        problems.append(f"{name}: needs 4 different options")
    if question.get("answer") not in (0, 1, 2, 3):
        problems.append(f"{name}: answer must be 0, 1, 2 or 3")
    if not clean(question.get("q")) or not clean(question.get("why")):
        problems.append(f"{name}: needs q and why")
    return problems


def problems_in(lesson, items, used_questions):
    problems = []
    if not 4 <= len(lesson.get("points", [])) <= 7:
        problems.append("points: write 4 to 7")
    news = lesson.get("news", [])
    if not 5 <= len(news) <= 10:
        problems.append(f"news: choose 5 to 10, has {len(news)}")
    if len({entry.get("id") for entry in news}) != len(news):
        problems.append("news: an id is used twice")
    for entry in news:
        name = f"news {entry.get('id')}"
        if entry.get("id") not in items:
            problems.append(f"{name}: not in candidates.json")
        if entry.get("subject") not in SUBJECTS:
            problems.append(f"{name}: subject must be one of {', '.join(SUBJECTS)}")
        if not entry.get("papers") or set(entry["papers"]) - set(PAPERS):
            problems.append(f"{name}: papers must come from {', '.join(PAPERS)}")
        if not 0 < len(clean(entry.get("title"))) <= 110 or not 0 < len(clean(entry.get("note"))) <= 420:
            problems.append(f"{name}: title up to 110 characters, note up to 420")
        source = items.get(entry.get("id"), {}).get("headline", "")
        if source and clean(entry.get("title")).lower() == source.lower():
            problems.append(f"{name}: write your own title, do not copy the headline")
    questions = lesson.get("mcq", [])
    if len(questions) != 5:
        problems.append("mcq: write exactly 5")
    for index, question in enumerate(questions, 1):
        problems += question_problems(f"mcq {index}", question)
        if clean(question.get("q")).lower() in used_questions:
            problems.append(f"mcq {index}: used on an earlier day")
    problems += question_problems("csat", lesson.get("csat", {}))
    if questions and max(Counter(question.get("answer") for question in questions).values()) > 2:
        problems.append("mcq: the same answer position is used more than twice")
    mains = lesson.get("mains", {})
    if not clean(mains.get("q")) or mains.get("paper") not in PAPERS or not 3 <= len(mains.get("points", [])) <= 7:
        problems.append("mains: needs q, paper and 3 to 7 points")
    return problems


def save(now):
    payload = json.loads(CANDIDATES.read_text(encoding="utf-8"))
    if payload["day"] != now.date().isoformat():
        log.error("candidates are from %s, run collect first", payload["day"])
        return 1
    lesson = json.loads(LESSON.read_text(encoding="utf-8"))
    items = {item["id"]: item for item in payload["items"]}
    older = [day for day in read_archive() if day["day"] != payload["day"]]
    used = {clean(question["q"]).lower() for day in older for question in day["mcq"]}
    problems = problems_in(lesson, items, used)
    if problems:
        for problem in problems:
            log.error(problem)
        return 1
    news = []
    for entry in lesson["news"]:
        source = items[entry["id"]]
        news.append({
            "subject": entry["subject"],
            "papers": entry["papers"],
            "title": clean(entry["title"]),
            "note": clean(entry["note"]),
            "url": source["url"],
            "source": source["source"],
            "published": source["published"],
        })
    parts = {key: lesson[key] for key in ("points", "mcq", "csat", "mains")}
    days = [{"day": payload["day"], **payload["plan"], "news": news, **parts}, *older]
    write_days(days)
    log.info("saved %s with %d news items, page holds %d days", payload["day"], len(news), min(len(days), PAGE_DAYS))
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=("collect", "show", "read", "save"))
    parser.add_argument("news_id", nargs="?")
    options = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    now = datetime.now(INDIA)
    if options.step == "collect":
        return collect(now)
    if options.step == "show":
        return show()
    if options.step == "read":
        return read_article(options.news_id)
    return save(now)


if __name__ == "__main__":
    sys.exit(main())
