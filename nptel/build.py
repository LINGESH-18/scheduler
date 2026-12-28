import html
import json
import logging
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

def get_logger():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    return logging.getLogger("nptel")


def inline(text):
    text = html.escape(text.strip(), quote=False)
    text = re.sub(r"==(.+?)==", r"<mark>\1</mark>", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"_\{(.+?)\}", r"<sub>\1</sub>", text)
    return re.sub(r"\^\{(.+?)\}", r"<sup>\1</sup>", text)


def credit(course):
    return (
        f'<footer><small>Notes based on the lectures by {html.escape(course["teacher"])}, from '
        f'<a href="{course["link"]}">NPTEL</a>. Summarised and reworded with AI from the lecture transcripts, '
        'so check with the lecture. Shared under <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/">CC BY-NC-SA</a> '
        'for learning only. Not made or approved by NPTEL.</small></footer>'
    )


def page(title, body, style="../style.css"):
    return (
        '<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">\n'
        f"<title>{html.escape(title)}</title>\n"
        '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&amp;display=swap">\n'
        f'<link rel="stylesheet" href="{style}"></head><body>\n{body}\n</body></html>\n'
    )


def watch(video, seconds=0):
    start = f"&amp;t={seconds}s" if seconds else ""
    return f'href="https://www.youtube.com/watch?v={video}{start}" target="_blank" rel="noopener"'


def kernel(line):
    caption, values = line.split("|")
    cells = "".join(
        f'<b class="x">{html.escape(v[:-1])}</b>' if v.endswith("*") else f"<b>{html.escape(v)}</b>"
        for v in values.replace("-", "−").split()
    )
    return f'<figure><div class="k">{cells}</div><figcaption>{inline(caption)}</figcaption></figure>'


def table(rows):
    cells = [[inline(c) for c in row.split("|")] for row in rows]
    head = "".join(f"<th>{c}</th>" for c in cells[0])
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in cells[1:])
    return f"<table><tr>{head}</tr>{body}</table>"


GROUPS = {
    "- ": lambda rows: "<ul>" + "".join(f"<li>{inline(r)}</li>" for r in rows) + "</ul>",
    "= ": lambda rows: "".join(f'<div class="eq">{inline(r)}</div>' for r in rows),
    "# ": lambda rows: '<div class="kernels">' + "".join(kernel(r) for r in rows) + "</div>",
    "| ": table,
    "": lambda rows: "".join(f"<p>{inline(r)}</p>" for r in rows),
}


def blocks(lines):
    out, rows, current = [], [], None
    for line in [*lines, None]:
        mark = None if line is None else next(m for m in GROUPS if line.startswith(m))
        if mark != current and rows:
            out.append(GROUPS[current](rows))
            rows = []
        current = mark
        if line is not None:
            rows.append(line[len(mark):])
    return "".join(out)


def section(text, video):
    heading, *lines = text.strip().splitlines()
    title, _, time = heading.partition("|")
    link = ""
    if time:
        minutes, seconds = time.strip().split(":")
        link = f"<a {watch(video, int(minutes) * 60 + int(seconds))}>Watch from {time.strip()}</a>"
    body = blocks([line for line in lines if line.strip()])
    return f'<section><div class="head"><h2>{inline(title)}</h2>{link}</div>{body}</section>'


def neighbour(item, label):
    return f'<a href="{item["number"]:02}.html">{label}: {html.escape(item["title"])}</a>' if item else ""


def lesson(course, item, text, before, after):
    intro, *sections = re.split(r"^## ", text, flags=re.M)
    optional = ", optional" if item["optional"] else ""
    body = (
        f'<header><a class="back" href="./">All videos</a><br><small>{html.escape(course["title"])}, week {item["week"]}, '
        f'lecture {item["number"]}{optional}</small><h1>{html.escape(item["title"])}</h1>{blocks(intro.strip().splitlines())}'
        f'<a class="watch" {watch(item["video"])}>Watch the lecture</a></header><main>'
        + "".join(section(s, item["video"]) for s in sections)
        + f'<nav class="nav" aria-label="Other notes">{neighbour(before, "Previous")}{neighbour(after, "Next")}</nav></main>'
        + credit(course)
    )
    return page(f'{item["title"]} notes', body)


def row(item, ready):
    title = html.escape(item["title"])
    extra = " (optional)" if item["optional"] else ""
    if item["number"] in ready:
        return f'<li><a href="{item["number"]:02}.html">{item["number"]}. {title}{extra}</a></li>'
    return f'<li>{item["number"]}. {title}{extra}<br><small>Notes not written yet. <a {watch(item["video"])}>Watch the video</a></small></li>'


def course_page(course, ready):
    videos = course["videos"]
    weeks = []
    for week in sorted({v["week"] for v in videos}):
        items = [v for v in videos if v["week"] == week]
        opened = " open" if any(v["number"] in ready for v in items) else ""
        rows = "".join(row(v, ready) for v in items)
        weeks.append(f'<details class="week"{opened}><summary>Week {week}</summary><ul class="videos">{rows}</ul></details>')
    title = html.escape(course["title"])
    head = (
        f'<header><a class="back" href="../">All courses</a><h1>{title}</h1><p>{html.escape(course["teacher"])}</p>'
        f'<p class="soft">{len(ready)} of {len(videos)} videos have notes.</p></header>'
    )
    return page(f"{title} notes", head + "<main>" + "".join(weeks) + "</main>" + credit(course))


def home(courses):
    parts = []
    for subject in sorted({c["subject"] for c, _ in courses}):
        rows = "".join(
            f'<li><a href="{c["slug"]}/">{html.escape(c["title"])}</a><br><small>{html.escape(c["teacher"])}. '
            f'{len(ready)} of {len(c["videos"])} videos have notes.</small></li>'
            for c, ready in courses
            if c["subject"] == subject
        )
        parts.append(f'<section><h2>{html.escape(subject)}</h2><ul class="videos">{rows}</ul></section>')
    head = "<header><h1>NPTEL lecture notes</h1><p>Short notes for each video. Pick a course, then a video.</p></header>"
    foot = (
        '<footer><small>Based on lectures from <a href="https://nptel.ac.in">NPTEL</a>. Summarised and reworded with AI. '
        'Shared under <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/">CC BY-NC-SA</a> for learning only. '
        'Not made or approved by NPTEL.</small></footer>'
    )
    return page("NPTEL lecture notes", head + "<main>" + "".join(parts) + "</main>" + foot, "style.css")


def build_course(folder):
    course = json.loads((folder / "course.json").read_text(encoding="utf-8"))
    course["slug"] = folder.name
    out = HERE / folder.name
    out.mkdir(exist_ok=True)
    source = {int(f.stem): f.read_text(encoding="utf-8") for f in (folder / "notes").glob("*.txt")}
    written = [v for v in course["videos"] if v["number"] in source]
    for i, item in enumerate(written):
        before = written[i - 1] if i else None
        after = written[i + 1] if i + 1 < len(written) else None
        text = lesson(course, item, source[item["number"]], before, after)
        (out / f'{item["number"]:02}.html').write_text(text, encoding="utf-8", newline="\n")
    ready = {v["number"] for v in written}
    (out / "index.html").write_text(course_page(course, ready), encoding="utf-8", newline="\n")
    return course, ready


def main():
    log = get_logger()
    courses = [build_course(f.parent) for f in sorted((HERE / "courses").glob("*/course.json"))]
    (HERE / "index.html").write_text(home(courses), encoding="utf-8", newline="\n")
    for course, ready in courses:
        log.info("%s: %s of %s videos have notes", course["title"], len(ready), len(course["videos"]))


if __name__ == "__main__":
    main()
