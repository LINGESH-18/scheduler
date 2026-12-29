import json
import random
import re
import sys
from datetime import datetime

import finder

BANK = finder.ROOT / "bank.txt"
FEED_SUBJECTS = {
    "The Hindu, Economy": ("Economy", ["Prelims", "GS3"]),
    "The Hindu, Environment": ("Environment", ["Prelims", "GS3"]),
    "The Hindu, Science": ("Science and tech", ["Prelims", "GS3"]),
    "The Hindu, World": ("World", ["GS2"]),
    "Down To Earth": ("Environment", ["Prelims", "GS3"]),
    "Mongabay India": ("Environment", ["Prelims", "GS3"]),
}
KEYWORDS = [
    ("Environment", ["Prelims", "GS3"], r"climate|wildlife|species|forest|pollution|biodiversity|wetland|tiger"),
    ("Security", ["GS3"], r"terror|border|cyber|naxal|maoist|defence|missile|army|navy"),
    ("Economy", ["Prelims", "GS3"], r"econom|gdp|inflation|rbi|rupee|trade|tax|budget|gst|export|bank"),
    ("Science and tech", ["Prelims", "GS3"], r"isro|space|satellite|\bai\b|vaccine|quantum|nuclear|gene"),
    ("World", ["GS2"], r"\bu\.?s\.?\b|china|pakistan|bangladesh|russia|ukraine|iran|\bun\b|treaty|foreign|summit"),
    ("History and culture", ["Prelims", "GS1"], r"temple|heritage|archaeolog|ancient|festival|unesco"),
    ("Polity", ["Prelims", "GS2"], r"parliament|court|\bbill\b|constitution|election|governor|\bact\b|commission|panel|rights|scheme|ministry"),
]
NOISE = re.compile(r"\blive\b|quiz|\bwatch\b|horoscope|aspirants|topper|answers with|killed|injured|arrest|cricket|\bfilm\b|\bmcqs?\b|answer practice|membership drive|protest week", re.I)
ROUND_UP = re.compile(r"upsc key", re.I)
LIMITS = {"Indian Express, UPSC": 3, "Indian Express, Explained": 3, "The Hindu, Editorial": 2, "The Hindu, National": 4, "The Hindu, World": 4}
SCOPE_LIMITS = {"National": 8, "International": 5, "State": 5}
STATES = re.compile(r"\b(andhra|arunachal|assam|bihar|chhattisgarh|delhi|goa|gujarat|haryana|himachal|jharkhand|karnataka|keralam?|madhya pradesh|maharashtra|manipur|meghalaya|mizoram|nagaland|odisha|punjab|rajasthan|sikkim|tamil nadu|t\.n\.|telangana|tripura|uttar pradesh|uttarakhand|(?:west )?bengal|jammu|kashmir|j&k|ladakh|lakshadweep|puducherry|andaman|nicobar)\b", re.I)
STATE_FEEDS = {f"The Hindu, {name}" for name in ("Tamil Nadu", "Karnataka", "Kerala", "Andhra Pradesh", "Telangana", "Other States")}
ABROAD = re.compile(r"\b(u\.?s\.?a?|america|trump|china|chinese|pakistan|bangladesh|dhaka|hasina|sri lankan?|nepal|bhutan|myanmar|maldives|afghanistan|russian?|ukraine|israel|gaza|iran|iraq|syria|saudi|japan|korean?|canada|cuba|u\.?k\.?|britain|european?|eu|france|germany|spain|africa|brazil|australia|u\.?n\.?|who|hormuz|west asia|houthis?|taiwan|philippines|venezuela|imf|wto|g20|brics|quad|nato|world bank)\b", re.I)
STATE_NEWS = re.compile(r"drought|flood|cyclone|water|river|dam\b|pollut|forest|wildlife|tiger|elephant|tribal|tribe|outbreak|fever|nipah|disease|health scheme|\bbill\b|policy|scheme|census|reservation|heritage|archaeolog|inscription|\bgi tag\b|subsidy|crop|farmers|irrigation|solar|high court|panchayat|municipal|award|budget|literacy|jallikattu|fishermen", re.I)
LOCAL_NOISE = re.compile(r"\bheld\b|ganja|robber|accident|seized|gambling|\braid|protest week|demand to|statue|party|congress|bjp|\btdp\b|dmk|\bvs\b|festive|temple crowd", re.I)
MAINS = [
    ("GS2", "Explain the importance of this topic for Indian democracy and suggest reforms"),
    ("GS3", "Explain how this topic affects inclusive growth in India and suggest reforms"),
    ("GS1", "Discuss the main features of this topic and its lasting effect on India"),
    ("GS1", "Explain the causes and effects of this topic, with examples from India"),
    ("GS3", "Discuss the challenges India faces in this area and the steps taken so far"),
    ("GS3", "Discuss why this topic matters to India and what more should be done"),
    ("GS4", "Explain this topic with examples from public service"),
]
MAINS_POINTS = [
    "Start with a definition or one key fact",
    "Give the background in two or three lines",
    "Cover the main points under short headings, with an example for each",
    "Add a recent example from the news",
    "End with a balanced way forward",
]


def find_scope(item):
    headline = item["headline"]
    if ROUND_UP.match(headline):
        return "National"
    if "/international/" in item["url"] or item["feed"] == "The Hindu, World":
        return "International"
    if ABROAD.search(headline.replace("Who ", "").replace("who ", "")):
        return "International"
    if item["feed"] in STATE_FEEDS or re.search(r"/news/(national/[a-z-]+|cities)/", item["url"]):
        return "State"
    return "State" if STATES.search(headline) else "National"


def classify(item):
    if ROUND_UP.match(item["headline"]):
        return "All subjects", ["Prelims", "GS2", "GS3"]
    if item["feed"] in FEED_SUBJECTS:
        return FEED_SUBJECTS[item["feed"]]
    text = f"{item['headline']} {item['about']}".lower()
    for subject, papers, pattern in KEYWORDS:
        if re.search(pattern, text):
            return subject, papers
    return None


def pick_news(items):
    chosen, counts, scopes = [], {}, dict.fromkeys(SCOPE_LIMITS, 0)
    for item in sorted(items, key=lambda entry: not ROUND_UP.match(entry["headline"])):
        group, scope = classify(item), find_scope(item)
        if scopes[scope] >= SCOPE_LIMITS[scope]:
            continue
        if scope == "State" and (LOCAL_NOISE.search(item["headline"]) or not STATE_NEWS.search(item["headline"])):
            continue
        if scope == "State" and not group:
            group = ("Society", ["GS2"])
        if not group or NOISE.search(item["headline"]) or counts.get(item["feed"], 0) >= LIMITS.get(item["feed"], 1):
            continue
        counts[item["feed"]] = counts.get(item["feed"], 0) + 1
        scopes[scope] += 1
        chosen.append({
            "scope": scope, "subject": group[0], "papers": group[1], "title": item["headline"], "note": "",
            "url": item["url"], "source": item["source"], "published": item["published"],
        })
    return sorted(chosen, key=lambda news: list(SCOPE_LIMITS).index(news["scope"]))


def read_bank():
    groups = []
    for line in BANK.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            groups.append([])
        elif line.strip():
            groups[-1].append(line.split("|"))
    return groups


def make_question(text, right, wrong, why, rng):
    options = [right, *wrong]
    rng.shuffle(options)
    return {"q": text, "options": options, "answer": options.index(right), "why": why}


def pick_questions(day, rng):
    group = read_bank()[day.weekday()]
    week = max(0, (day - finder.START).days // 7)
    first = week * 5 % len(group)
    rows = [group[(first + step) % len(group)] for step in range(5)]
    return [make_question(row[0], row[1], row[2:5], row[5], rng) for row in rows]


def number_question(text, answer, unit, why, rng):
    wrong = rng.sample([value for value in (answer - 10, answer - 5, answer - 2, answer + 2, answer + 5, answer + 10) if value > 0], 3)
    return make_question(text, f"{answer}{unit}", [f"{value}{unit}" for value in wrong], why, rng)


def csat_question(rng):
    kind = rng.randrange(5)
    if kind == 0:
        base, rate = rng.randrange(200, 1000, 100), rng.randrange(5, 50, 5)
        return number_question(f"What is {rate}% of {base}?", base * rate // 100, "", f"{base} x {rate} / 100 = {base * rate // 100}.", rng)
    if kind == 1:
        speed, hours = rng.randrange(40, 95, 5), rng.randrange(2, 8)
        return number_question(f"A train runs at {speed} km an hour without stopping. How far does it go in {hours} hours?", speed * hours, " km", f"Distance is speed times time: {speed} x {hours} = {speed * hours} km.", rng)
    if kind == 2:
        first, second, days = rng.choice([(10, 15, 6), (12, 24, 8), (20, 30, 12), (15, 30, 10), (18, 36, 12), (21, 28, 12)])
        return number_question(f"A can finish a job in {first} days and B in {second} days. How many days do they need together?", days, " days", f"In one day they do 1/{first} + 1/{second} = 1/{days} of the job.", rng)
    if kind == 3:
        count, mean, added = rng.randrange(4, 10), rng.randrange(20, 50), rng.randrange(2, 7)
        new = mean + added * (count + 1)
        return number_question(f"The average of {count} numbers is {mean}. One more number is added and the average becomes {mean + added}. What is the new number?", new, "", f"New total {(count + 1) * (mean + added)} minus old total {count * mean} is {new}.", rng)
    start, step = rng.randrange(2, 9), rng.randrange(2, 6)
    series = [start]
    for index in range(5):
        series.append(series[-1] + step * (index + 1))
    return number_question(f"What comes next? {', '.join(map(str, series[:5]))}, ...", series[5], "", f"The gaps grow by {step} each time, so the next gap is {step * 5}.", rng)


def main():
    now = datetime.now(finder.INDIA)
    day = now.date()
    older = finder.read_archive()
    if any(record["day"] == day.isoformat() and record["news"] for record in older):
        finder.log.info("%s is already saved", day)
        return 0
    older = [record for record in older if record["day"] != day.isoformat()]
    if finder.collect(now):
        finder.log.warning("no news today, saving the lesson without it")
    payload = json.loads(finder.CANDIDATES.read_text(encoding="utf-8"))
    rng = random.Random(day.toordinal())
    plan = payload["plan"]
    paper, prompt = MAINS[day.weekday()]
    lesson = {
        "day": day.isoformat(), **plan, "news": pick_news(payload["items"]), "points": [],
        "mcq": pick_questions(day, rng), "csat": csat_question(rng),
        "mains": {"q": f"{plan['topic']}: {prompt[0].lower()}{prompt[1:]}.", "paper": paper, "points": MAINS_POINTS},
    }
    finder.write_days([lesson, *older])
    finder.log.info("saved %s with %d news links", day, len(lesson["news"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
