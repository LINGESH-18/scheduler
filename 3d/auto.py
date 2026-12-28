import json
import re
import sys
from datetime import datetime, timedelta, timezone

import finder

INDIA = timezone(timedelta(hours=5, minutes=30))
ABOUT = {
    "point-cloud": r"point[ -]?clouds?",
    "lidar": r"lidar",
    "3d-reconstruction": r"3d reconstruction|reconstruct|gaussian splat|photogrammetry|multi-view stereo",
    "nerf": r"\bnerfs?\b|neural radiance|radiance field|neural field",
    "ransac": r"\bransac\b|magsac|prosac",
    "mmwave-radar": r"mm-?wave|millimet(er|re)[- ]wave|4d radar|\bradar\b",
}
UNWANTED = re.compile(r"\bcheat|\bdma\b|crack|portable|full version|aimbot|activat(or|ion key)|lidarr|awesome|interview", re.I)


def shorten(text):
    sentence = re.split(r"(?<=[.!?])\s", text.strip())[0]
    if len(sentence) <= finder.NOTE_LIMIT:
        return sentence
    return sentence[:finder.NOTE_LIMIT - 3].rsplit(" ", 1)[0] + "..."


def main():
    today = datetime.now(INDIA).date()
    if any(item["day"] == today.isoformat() for item in finder.read_archive()):
        finder.log.info("%s is already saved", today)
        return 0
    if finder.collect(today):
        return 1
    items = json.loads(finder.CANDIDATES.read_text(encoding="utf-8"))["items"]
    picks, used, counts = [], set(), {}
    for item in items:
        text = f"{item['title']} {item['about']}"
        key = (item["topic"], item["kind"])
        limit = finder.MAX_PICKS
        if item["id"] in used or UNWANTED.search(text) or not re.search(ABOUT[item["topic"]], text, re.I):
            continue
        if item.get("group") == "new" and counts.get((*key, "new"), 0) >= 3:
            continue
        if counts.get(key, 0) >= limit:
            continue
        used.add(item["id"])
        counts[key] = counts.get(key, 0) + 1
        if item.get("group") == "new":
            counts[(*key, "new")] = counts.get((*key, "new"), 0) + 1
        picks.append({"topic": item["topic"], "id": item["id"], "note": shorten(item["about"])})
    finder.PICKS.write_text(json.dumps(picks, ensure_ascii=False, indent=1), encoding="utf-8")
    return finder.save(today)


if __name__ == "__main__":
    sys.exit(main())
