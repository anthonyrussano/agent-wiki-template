#!/usr/bin/env python3
"""Deterministic, read-only full-corpus scanner for the agent-wiki-triage skill.

Scans every Markdown article under source/content/_posts/ without external
dependencies so an agent can achieve 100% corpus coverage before deep-reading
the highest-signal articles.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
import json
from pathlib import Path
import re
import subprocess
import sys
from zoneinfo import ZoneInfo

TZ_LA = ZoneInfo("America/Los_Angeles")

MONTHS = {
    "january": 1, "jan": 1,
    "february": 2, "feb": 2,
    "march": 3, "mar": 3,
    "april": 4, "apr": 4,
    "may": 5,
    "june": 6, "jun": 6,
    "july": 7, "jul": 7,
    "august": 8, "aug": 8,
    "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10,
    "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}

INACTIVE_STATUS_RE = re.compile(
    r"\b(historical|superseded|completed|archived|deprecated|retired)\b", re.I
)
PENDING_STATUS_RE = re.compile(
    r"\b(investigating|pending|not deployed|production unchanged|planned|"
    r"partly (?:re)?verified|unverified|reboot verification|login test|"
    r"replication pending|validation pending|proposed|blocked|in progress|"
    r"recovered once|workload qualification remains limited)\b",
    re.I,
)
ACTIONABLE_HEADING_RE = re.compile(
    r"\b(next(?: steps?)?|follow[- ]up|open questions?|actions?|remaining|"
    r"pending|blockers?|risks?|milestones?|timeline|priorit(?:y|ies)|"
    r"issues?|things to try|what remains|todo|deadlines?|recommendations?)\b",
    re.I,
)
DEADLINE_CUE_RE = re.compile(
    r"\b(deadline|due|expires?|expiration|cutoff|cut-?off|migrat(?:e|ion)|"
    r"sunset|deprecat(?:e|ed|ion)|enforce(?:d|ment)|required by|before|"
    r"until|target date|schedule[d]?|closing|window|interview|sweep|tracker|"
    r"rollout|renewal|renew|end of life|eol)\b",
    re.I,
)
PRIORITY_CUE_RE = re.compile(
    r"\b(blocker|blocking|p0|p1|high[- ]priority|urgent|critical|outage|"
    r"unusable|broken|failing|failures?|crash(?:es|ing)?|not deployed|"
    r"validation pending|reboot verification pending|production unchanged|"
    r"regression|security risk|data loss)\b",
    re.I,
)

ISO_DATE_RE = re.compile(r"\b(20\d{2})-(\d{2})-(\d{2})\b")
MONTH_DAY_YEAR_RE = re.compile(
    r"\b(January|February|March|April|May|June|July|August|September|October|"
    r"November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"
    r"\.?\s+(\d{1,2}),?\s+(20\d{2})\b",
    re.I,
)
DAY_MONTH_YEAR_RE = re.compile(
    r"\b(\d{1,2})\s+"
    r"(January|February|March|April|May|June|July|August|September|October|"
    r"November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"
    r"\.?\s+(20\d{2})\b",
    re.I,
)
MONTH_YEAR_RE = re.compile(
    r"\b(January|February|March|April|May|June|July|August|September|October|"
    r"November|December)\s+(20\d{2})\b",
    re.I,
)

FENCED_CODE_RE = re.compile(r"```.*?```|~~~.*?~~~", re.S)
FENCE_LINE_RE = re.compile(r"^\s*(```|~~~)")
POST_LINK_RE = re.compile(r"""\{%\s*post_link\s+(?:"([^"]+)"|'([^']+)')""")
MD_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)")
TODO_RE = re.compile(r"(?:^|[\s>(\"'`#-])(TODO|FIXME)(?:\([^)\n]{0,80}\))?:")
TODO_FENCE_RE = re.compile(r"```triage-todos\r?\n(.*?)```", re.S)

TRIAGE_CATEGORIES = {"Briefings", "Planning"}
STUB_WORD_LIMIT = 120
CORPUS_SCOPES = {"", "corpus"}


def today_la() -> date:
    return datetime.now(TZ_LA).date()


def strip_quotes(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1]
    return value


def parse_front_matter(text: str) -> tuple[dict, str]:
    match = re.match(r"\A---\r?\n(.*?)\r?\n---\r?\n?(.*)", text, re.S)
    if not match:
        return {}, text
    raw_fm, body = match.group(1), match.group(2)
    data: dict = {}
    current_list_key: str | None = None
    for line in raw_fm.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        list_match = re.match(r"^\s*-\s+(.*)$", line)
        if list_match and current_list_key is not None:
            data.setdefault(current_list_key, []).append(strip_quotes(list_match.group(1)))
            continue
        kv_match = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if kv_match:
            key, val = kv_match.group(1), kv_match.group(2).strip()
            if val == "":
                data[key] = []
                current_list_key = key
            else:
                current_list_key = None
                lower = val.lower()
                if lower == "true":
                    data[key] = True
                elif lower == "false":
                    data[key] = False
                elif val.startswith("[") and val.endswith("]"):
                    items = [strip_quotes(x) for x in val[1:-1].split(",") if x.strip()]
                    data[key] = items
                else:
                    data[key] = strip_quotes(val)
    return data, body


def load_git_dates(repo_root: Path) -> dict[str, dict[str, str]]:
    """Collect created and updated dates for all posts in one git log call."""
    dates: dict[str, dict[str, str]] = {}
    try:
        output = subprocess.check_output(
            [
                "git",
                "-C",
                str(repo_root),
                "-c",
                "core.quotePath=false",
                "log",
                "--format=__COMMIT__%aI",
                "--name-only",
                "--",
                "source/content/_posts",
            ],
            text=True,
            stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError):
        return dates

    current_day: str | None = None
    for raw_line in output.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("__COMMIT__"):
            current_day = line[len("__COMMIT__"):][:10]
            continue
        if current_day is None:
            continue
        rel = line.strip('"')
        entry = dates.get(rel)
        if entry is None:
            dates[rel] = {"updated": current_day, "created": current_day}
        else:
            entry["created"] = current_day
    return dates


def classify_lifecycle(categories: list[str], front_matter: dict) -> str:
    if front_matter.get("triage_report") is True or (categories and categories[0] in TRIAGE_CATEGORIES):
        return "prior_triage"
    status = str(front_matter.get("status", "")).strip()
    if (
        len(categories) >= 2
        and categories[0] == "Active Projects"
        and categories[1] == "Example Knowledge Base"
    ) or status.lower() == "sample":
        return "sample"
    if status and INACTIVE_STATUS_RE.search(status):
        return "inactive"
    if status and PENDING_STATUS_RE.search(status):
        return "pending_or_investigating"
    return "current_or_unmarked"


def is_overview(file_name: str, title: str, front_matter: dict) -> bool:
    if front_matter.get("overview") is True:
        return True
    if front_matter.get("overview") is False:
        return False
    return bool(re.search(r"(^|-)overview(-|\.md$)", file_name) or re.search(r"\boverview\b", title, re.I))


def compact_text(text: str, limit: int = 240) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: limit - 1].rstrip(" ,;:") + "…"


def extract_actionable_sections(body_no_code: str, max_sections: int = 4, max_chars: int = 260) -> list[dict[str, str]]:
    lines = body_no_code.splitlines()
    sections: list[dict[str, str]] = []
    current_heading: str | None = None
    current_lines: list[str] = []

    def flush() -> None:
        if current_heading is None:
            return
        snippet = compact_text("\n".join(current_lines), max_chars)
        if snippet:
            sections.append({"heading": current_heading, "excerpt": snippet})

    for line in lines:
        heading_match = re.match(r"^(#{2,4})\s+(.+?)\s*$", line)
        if heading_match:
            flush()
            heading_text = heading_match.group(2).strip()
            if ACTIONABLE_HEADING_RE.search(heading_text):
                current_heading = heading_text
                current_lines = []
            else:
                current_heading = None
                current_lines = []
        elif current_heading is not None:
            stripped = line.strip()
            if stripped:
                current_lines.append(stripped)

    flush()
    return sections[:max_sections]


def safe_date(year: int, month: int, day_num: int) -> date | None:
    try:
        return date(year, month, day_num)
    except ValueError:
        return None


def extract_time_signals(title: str, body_no_code: str, today: date, max_hits: int = 5) -> list[dict]:
    hits: list[dict] = []
    seen_keys: set[tuple[str, str]] = set()
    lines = [title] + body_no_code.splitlines()

    for idx, raw_line in enumerate(lines):
        line = raw_line.strip()
        if not line or line.startswith("[^"):
            continue
        has_cue = bool(DEADLINE_CUE_RE.search(line))
        candidates: list[tuple[date, str]] = []

        for m in ISO_DATE_RE.finditer(line):
            d = safe_date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            if d:
                candidates.append((d, m.group(0)))

        for m in MONTH_DAY_YEAR_RE.finditer(line):
            month = MONTHS.get(m.group(1).lower().rstrip("."))
            if month:
                d = safe_date(int(m.group(3)), month, int(m.group(2)))
                if d:
                    candidates.append((d, m.group(0)))

        for m in DAY_MONTH_YEAR_RE.finditer(line):
            month = MONTHS.get(m.group(2).lower().rstrip("."))
            if month:
                d = safe_date(int(m.group(3)), month, int(m.group(1)))
                if d:
                    candidates.append((d, m.group(0)))

        if not candidates:
            for m in MONTH_YEAR_RE.finditer(line):
                month = MONTHS.get(m.group(1).lower())
                if month:
                    d = safe_date(int(m.group(2)), month, 1)
                    if d:
                        candidates.append((d, m.group(0)))

        for parsed, raw_token in candidates:
            delta = (parsed - today).days
            horizon: str | None = None
            if 0 <= delta <= 30:
                horizon = "near_term_future"
            elif 31 <= delta <= 365:
                horizon = "upcoming_horizon"
            elif -14 <= delta < 0 and has_cue:
                horizon = "recent_deadline_or_window"
            elif delta < -14 and delta >= -45 and has_cue and idx == 0:
                horizon = "recent_deadline_or_window"

            if horizon is None:
                continue
            key = (parsed.isoformat(), horizon)
            if key in seen_keys:
                continue
            seen_keys.add(key)
            hits.append(
                {
                    "date": parsed.isoformat(),
                    "delta_days": delta,
                    "horizon": horizon,
                    "has_deadline_cue": has_cue,
                    "token": raw_token,
                    "context": compact_text(line, 180),
                }
            )
            if len(hits) >= max_hits:
                return hits

    return hits


def extract_priority_signals(body_no_code: str, max_hits: int = 4) -> list[str]:
    hits: list[str] = []
    seen: set[str] = set()
    for raw_line in body_no_code.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith("[^"):
            continue
        if PRIORITY_CUE_RE.search(line):
            snippet = compact_text(line, 180)
            norm = snippet.lower()
            if norm not in seen:
                seen.add(norm)
                hits.append(snippet)
                if len(hits) >= max_hits:
                    break
    return hits


def resolve_clock(today: date | None, now: datetime | None) -> tuple[date, datetime]:
    if now is not None:
        if now.tzinfo is None:
            now = now.replace(tzinfo=TZ_LA)
        else:
            now = now.astimezone(TZ_LA)
        return (today or now.date()), now
    if today is not None:
        return today, datetime(today.year, today.month, today.day, 23, 59, 59, tzinfo=TZ_LA)
    current = datetime.now(TZ_LA)
    return current.date(), current


def looks_like_bot(name: str) -> bool:
    return bool(re.search(r"\b(bot|keeper)\b", name, re.I))


def contributor_label(author: str, subject: str, body: str) -> str:
    """Prefer a bot named in the commit over the git author when the message shows one."""
    text = f"{subject}\n{body}"
    explicit = re.search(r"(?im)^[ \t>*-]*bot:\s*(.+?)\s*$", text)
    if explicit:
        name = explicit.group(1).strip().strip("\"'")
        if name:
            return name
    via = re.search(
        r"\b(?:via|by|from)\s+([A-Z][\w.'’+-]*(?:\s+[A-Z][\w.'’+-]*){0,3})",
        text,
    )
    if via and looks_like_bot(via.group(1)):
        return via.group(1).strip()
    bracket = re.search(r"\[([^\[\]]{2,60})\]", subject)
    if bracket and looks_like_bot(bracket.group(1)):
        return bracket.group(1).strip()
    named = re.search(r"\b([A-Z][\w.'’+-]*(?:\s+[A-Z][\w.'’+-]*){0,3}\s+Bot)\b", text)
    if named:
        return named.group(1).strip()
    if re.search(r"\bWiki Keeper\b", text):
        return "Wiki Keeper"
    coauthor = re.search(r"(?m)^Co-authored-by:\s*([^<]+)", text)
    if coauthor and looks_like_bot(coauthor.group(1)):
        return coauthor.group(1).strip()
    return author.strip() or "Unknown"


def extract_todo_markers(raw_text: str, limit: int = 8) -> list[dict[str, str]]:
    """Match TODO: and FIXME: markers, including TODO(name):, outside code fences."""
    lines = raw_text.splitlines()
    start = 0
    if lines and lines[0].strip() == "---":
        for index in range(1, len(lines)):
            if lines[index].strip() == "---":
                start = index + 1
                break
    hits: list[dict[str, str]] = []
    fenced = False
    for number, line in enumerate(lines[start:], start=start + 1):
        if FENCE_LINE_RE.match(line):
            fenced = not fenced
            continue
        if fenced:
            continue
        match = TODO_RE.search(line)
        if not match:
            continue
        hits.append({"marker": match.group(1), "line": str(number), "context": compact_text(line, 160)})
        if len(hits) >= limit:
            break
    return hits


def extract_post_link_targets(body_no_code: str) -> list[str]:
    targets: list[str] = []
    for match in POST_LINK_RE.finditer(body_no_code):
        raw = match.group(1) if match.group(1) is not None else match.group(2)
        target = raw.split("#", 1)[0].strip()
        if target:
            targets.append(target)
    return targets


def extract_relative_md_links(body_no_code: str) -> list[str]:
    links: list[str] = []
    for match in MD_LINK_RE.finditer(body_no_code):
        target = match.group(1).strip().strip("<>")
        path_only = target.split("#", 1)[0]
        if path_only.endswith(".md") and not re.match(r"^[a-z][a-z0-9+.-]*:", path_only, re.I):
            links.append(path_only)
    return links


def title_slug(title: str) -> str:
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", title.lower())).strip("-")


def parse_todo_fence(body: str) -> list[dict[str, str]]:
    match = TODO_FENCE_RE.search(body)
    if not match:
        return []
    items: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    for line in match.group(1).splitlines():
        if not line.strip():
            continue
        item_match = re.match(r"^- id:\s*(.*)$", line)
        if item_match:
            if current:
                items.append(current)
            current = {
                "id": strip_quotes(item_match.group(1)),
                "state": "open",
                "opened": "",
                "closed": "",
                "source": "",
                "text": "",
            }
            continue
        field_match = re.match(r"^  ([a-z_]+):\s*(.*)$", line)
        if current and field_match:
            current[field_match.group(1)] = strip_quotes(field_match.group(2))
    if current:
        items.append(current)
    return [item for item in items if item.get("id")]


def parse_name_status(files_part: str) -> list[dict[str, str]]:
    pages: list[dict[str, str]] = []
    for raw_line in files_part.splitlines():
        line = raw_line.strip().strip('"')
        if not line or line.startswith("__"):
            continue
        bits = line.split("\t")
        code = bits[0]
        if code.startswith(("R", "C")) and len(bits) >= 3:
            pages.append({"code": code[0], "old_path": bits[1].strip('"'), "path": bits[2].strip('"')})
        elif len(bits) >= 2:
            pages.append({"code": code[:1], "old_path": "", "path": bits[-1].strip('"')})
    return pages


def load_recent_commits(repo_root: Path, since: datetime) -> list[dict]:
    since_iso = since.astimezone(TZ_LA).isoformat()
    try:
        output = subprocess.check_output(
            [
                "git", "-C", str(repo_root),
                "-c", "core.quotePath=false",
                "log",
                f"--since={since_iso}",
                "--format=__COMMIT__%H%x1f%aN%x1f%aE%x1f%aI%x1f%s%x1f%b%n__NAMESTATUS__",
                "--name-status",
                "-M",
            ],
            text=True,
            stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError):
        return []

    commits: list[dict] = []
    for chunk in output.split("__COMMIT__"):
        if not chunk.strip():
            continue
        header, _, files_part = chunk.partition("__NAMESTATUS__")
        parts = header.split("\x1f")
        if len(parts) < 5:
            continue
        full_hash, author, email, authored, subject = (part.strip() for part in parts[:5])
        body = "\x1f".join(parts[5:])
        commits.append(
            {
                "hash": full_hash,
                "short_hash": full_hash[:12],
                "author": author,
                "email": email,
                "date": authored,
                "subject": subject,
                "body": body.strip(),
                "contributor": contributor_label(author, subject, body),
                "files": parse_name_status(files_part),
            }
        )
    return commits


def paths_known_before(repo_root: Path, since: datetime) -> set[str]:
    since_iso = since.astimezone(TZ_LA).isoformat()
    try:
        output = subprocess.check_output(
            [
                "git", "-C", str(repo_root),
                "-c", "core.quotePath=false",
                "log",
                f"--until={since_iso}",
                "--pretty=format:",
                "--name-only",
                "--",
                "source/content/_posts",
            ],
            text=True,
            stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.SubprocessError):
        return set()
    return {line.strip().strip('"') for line in output.splitlines() if line.strip()}


def page_change_label(entry: dict, known_before: set[str]) -> str:
    code = entry["code"]
    path = entry["path"]
    if code == "D":
        return "removed"
    if code == "A" or (code == "R" and entry.get("old_path") not in known_before and path not in known_before):
        return "new"
    if code == "R":
        return "moved"
    return "edited"


def is_article_path(path: str) -> bool:
    return path.startswith("source/content/_posts/") and path.endswith(".md")


def group_recent_changes(commits: list[dict], known_before: set[str]) -> dict:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for commit in commits:
        pages = []
        for entry in commit["files"]:
            if not is_article_path(entry["path"]) and not (
                entry.get("old_path") and is_article_path(entry["old_path"])
            ):
                continue
            pages.append(
                {
                    "path": entry["path"],
                    "old_path": entry.get("old_path") or "",
                    "change": page_change_label(entry, known_before),
                }
            )
        grouped[commit["contributor"]].append(
            {
                "hash": commit["hash"],
                "short_hash": commit["short_hash"],
                "author": commit["author"],
                "email": commit["email"],
                "date": commit["date"][:10],
                "subject": commit["subject"],
                "pages": pages,
            }
        )
    groups = []
    for name, items in grouped.items():
        groups.append(
            {
                "contributor": name,
                "commit_count": len(items),
                "page_count": sum(len(item["pages"]) for item in items),
                "commits": items,
            }
        )
    groups.sort(key=lambda item: (-item["commit_count"], item["contributor"].lower()))
    return {"commit_count": len(commits), "groups": groups}


def folder_key(categories: list[str]) -> str:
    return "/".join(categories) if categories else "(uncategorized)"


def build_gaps(records: list[dict], posts_root: Path, repo_root: Path) -> dict:
    titles = {record["title"] for record in records}
    slugs = {title_slug(title) for title in titles}
    by_folder: dict[str, list[dict]] = defaultdict(list)
    for record in records:
        by_folder[folder_key(record["categories"])].append(record)
    folder_names = set(by_folder)

    empty_categories = []
    if posts_root.is_dir():
        for directory in sorted(posts_root.rglob("*")):
            if not directory.is_dir():
                continue
            if any(directory.rglob("*.md")):
                continue
            empty_categories.append({"category": directory.relative_to(posts_root).as_posix()})

    thin_categories = []
    for name, items in sorted(by_folder.items()):
        if not name or name == "(uncategorized)":
            continue
        top = items[0]["top_category"]
        if top in TRIAGE_CATEGORIES or "Example Knowledge Base" in name:
            continue
        child_prefix = f"{name}/"
        is_leaf = not any(other.startswith(child_prefix) for other in folder_names)
        words = sum(item["word_count"] for item in items)
        if is_leaf and len(items) == 1:
            thin_categories.append(
                {
                    "category": name,
                    "articles": 1,
                    "words": words,
                    "reason": "single-article category",
                    "title": items[0]["title"],
                }
            )
            continue
        if "/" in name:
            continue
        subtree = sum(
            len(children)
            for folder_name, children in by_folder.items()
            if folder_name == name or folder_name.startswith(child_prefix)
        )
        if subtree < 3:
            thin_categories.append(
                {
                    "category": name,
                    "articles": subtree,
                    "words": sum(
                        child["word_count"]
                        for folder_name, children in by_folder.items()
                        if folder_name == name or folder_name.startswith(child_prefix)
                        for child in children
                    ),
                    "reason": "top-level category with fewer than 3 articles",
                    "title": "",
                }
            )
    thin_categories.sort(key=lambda item: (item["words"], item["category"]))

    stubs = []
    todo_markers = []
    broken_links = []
    for record in records:
        if record["lifecycle"] not in ("sample", "prior_triage", "inactive"):
            if record["word_count"] < STUB_WORD_LIMIT:
                stubs.append(
                    {"title": record["title"], "source": record["source"], "words": record["word_count"]}
                )
            for marker in record["todo_markers"]:
                todo_markers.append({"title": record["title"], "source": record["source"], **marker})
        if record["lifecycle"] == "sample":
            continue
        for target in record["post_link_targets"]:
            if target not in titles and title_slug(target) not in slugs:
                broken_links.append(
                    {
                        "title": record["title"],
                        "source": record["source"],
                        "kind": "post_link",
                        "target": target,
                    }
                )
        article_dir = repo_root / Path(record["source"]).parent
        for link in record["md_links"]:
            candidate = (article_dir / link).resolve()
            repo_candidate = (repo_root / link).resolve()
            if not candidate.is_file() and not repo_candidate.is_file():
                broken_links.append(
                    {
                        "title": record["title"],
                        "source": record["source"],
                        "kind": "markdown",
                        "target": link,
                    }
                )

    stubs.sort(key=lambda item: (item["words"], item["title"]))
    return {
        "empty_categories": empty_categories,
        "thin_categories": thin_categories,
        "stubs": stubs,
        "todo_markers": todo_markers,
        "broken_internal_links": broken_links,
    }


def is_corpus_triage(record: dict) -> bool:
    return (record.get("triage_scope") or "corpus").lower() in CORPUS_SCOPES


def build_todo_rollup(records: list[dict], prior_triage: list[dict], top_candidates: list[dict]) -> dict:
    by_title = {record["title"]: record for record in records}
    corpus_reports = [record for record in prior_triage if is_corpus_triage(record)]
    previous = corpus_reports[0] if corpus_reports else None
    still_open = []
    done_since_previous = []
    already_done = []
    if previous:
        for item in previous.get("carried_todos") or []:
            state = (item.get("state") or "open").lower()
            if state == "done":
                already_done.append(item)
                continue
            source = item.get("source") or ""
            article = by_title.get(source) if source else None
            reason = ""
            if source and article is None:
                reason = "source article is no longer published"
            elif article and article["lifecycle"] == "inactive":
                reason = "source article is inactive"
            if reason:
                done_since_previous.append({**item, "state": "done", "reason": reason})
            else:
                still_open.append(item)

    claimed = {
        item.get("source")
        for item in [*still_open, *done_since_previous, *already_done]
        if item.get("source")
    }
    new_candidates = []
    for record in top_candidates:
        if record["title"] in claimed:
            continue
        new_candidates.append(
            {
                "title": record["title"],
                "source": record["source"],
                "signal_score": record["signal_score"],
                "status": record["status"],
                "why": ", ".join(record["signal_reasons"]),
            }
        )
        if len(new_candidates) >= 8:
            break
    return {
        "previous_report": (
            {"title": previous["title"], "source": previous["source"], "updated": previous["updated"]}
            if previous
            else None
        ),
        "still_open": still_open,
        "done_since_previous": done_since_previous,
        "already_done": already_done,
        "new_candidates": new_candidates,
    }


def scan_corpus(
    repo_root: Path,
    today: date | None = None,
    recent_days: int = 30,
    now: datetime | None = None,
    mode: str = "weekly",
) -> dict:
    repo_root = repo_root.resolve()
    posts_root = repo_root / "source/content/_posts"
    if not posts_root.is_dir():
        raise FileNotFoundError(f"Posts directory not found: {posts_root}")

    today, now = resolve_clock(today, now)
    since_24h = now - timedelta(hours=24)
    git_dates = load_git_dates(repo_root)
    recent_commits = load_recent_commits(repo_root, since_24h)
    known_before = paths_known_before(repo_root, since_24h)

    records: list[dict] = []
    lifecycle_counts: Counter[str] = Counter()
    top_category_counts: Counter[str] = Counter()

    for path in sorted(posts_root.rglob("*.md")):
        rel_from_repo = path.relative_to(repo_root).as_posix()
        rel_from_posts = path.relative_to(posts_root)
        categories = list(rel_from_posts.parent.parts) if rel_from_posts.parent != Path(".") else []
        top_category = categories[0] if categories else "Uncategorized"
        project = categories[1] if len(categories) >= 2 and categories[0] == "Active Projects" else None

        raw_text = path.read_text(encoding="utf-8", errors="replace")
        fm, body = parse_front_matter(raw_text)
        title = str(fm.get("title") or path.stem).strip()
        status = str(fm.get("status") or "").strip()
        description = str(fm.get("description") or "").strip()
        tags = fm.get("tags") if isinstance(fm.get("tags"), list) else []

        lifecycle = classify_lifecycle(categories, fm)
        lifecycle_counts[lifecycle] += 1
        top_category_counts[top_category] += 1

        dates = git_dates.get(rel_from_repo)
        if dates:
            updated_str = dates["updated"]
            created_str = dates["created"]
        else:
            mtime_day = datetime.fromtimestamp(path.stat().st_mtime, TZ_LA).date().isoformat()
            updated_str = mtime_day
            created_str = mtime_day

        try:
            days_since_update = (today - date.fromisoformat(updated_str)).days
        except ValueError:
            days_since_update = None

        body_no_code = FENCED_CODE_RE.sub("", body)
        triage_scope = str(fm.get("triage_scope") or "").strip().lower()
        word_count = len(re.findall(r"\S+", body_no_code))
        excluded_from_primary = lifecycle in ("prior_triage", "sample", "inactive")

        actionable = [] if excluded_from_primary else extract_actionable_sections(body_no_code)
        time_signals = [] if excluded_from_primary else extract_time_signals(title, body_no_code, today)
        priority_signals = [] if excluded_from_primary else extract_priority_signals(body_no_code)

        score = 0
        reasons: list[str] = []
        if not excluded_from_primary:
            if lifecycle == "pending_or_investigating":
                score += 40
                reasons.append(f"status:{status}")
            if any(h["horizon"] == "near_term_future" for h in time_signals):
                score += 35
                reasons.append("near-term-date")
            elif any(h["horizon"] == "recent_deadline_or_window" for h in time_signals):
                score += 30
                reasons.append("recent-window-or-deadline")
            elif any(h["horizon"] == "upcoming_horizon" for h in time_signals):
                score += 18
                reasons.append("upcoming-horizon-date")
            if days_since_update is not None and days_since_update <= 7:
                score += 20
                reasons.append("updated<=7d")
            elif days_since_update is not None and days_since_update <= recent_days:
                score += 10
                reasons.append(f"updated<={recent_days}d")
            if project:
                score += 10
                reasons.append("active-project")
            if priority_signals:
                score += min(20, 6 * len(priority_signals))
                reasons.append(f"priority-cues:{len(priority_signals)}")
            if actionable:
                score += min(12, 3 * len(actionable))
                reasons.append(f"actionable-sections:{len(actionable)}")

        records.append(
            {
                "title": title,
                "source": rel_from_repo,
                "categories": categories,
                "top_category": top_category,
                "project": project,
                "overview": is_overview(path.name, title, fm),
                "status": status,
                "description": compact_text(description, 200) if description else "",
                "tags": tags,
                "bytes": len(raw_text.encode("utf-8")),
                "created": created_str,
                "updated": updated_str,
                "days_since_update": days_since_update,
                "lifecycle": lifecycle,
                "triage_scope": triage_scope,
                "word_count": word_count,
                "todo_markers": [] if lifecycle in ("sample", "prior_triage") else extract_todo_markers(raw_text),
                "post_link_targets": extract_post_link_targets(body_no_code),
                "md_links": extract_relative_md_links(body_no_code),
                "carried_todos": parse_todo_fence(body) if lifecycle == "prior_triage" else [],
                "signal_score": score,
                "signal_reasons": reasons,
                "time_signals": time_signals,
                "priority_signals": priority_signals,
                "actionable_sections": actionable,
            }
        )

    prior_triage = sorted(
        [r for r in records if r["lifecycle"] == "prior_triage"],
        key=lambda r: (r["updated"], r["title"]),
        reverse=True,
    )

    project_groups: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        if r["project"] and r["lifecycle"] != "sample":
            project_groups[r["project"]].append(r)

    active_projects = []
    for proj_name, items in project_groups.items():
        latest = max((i["updated"] for i in items), default="")
        overview_item = next((i for i in items if i["overview"]), None)
        pending_items = [i["title"] for i in items if i["lifecycle"] == "pending_or_investigating"]
        inactive_only = all(i["lifecycle"] == "inactive" for i in items)
        try:
            days_idle = (today - date.fromisoformat(latest)).days
        except ValueError:
            days_idle = None
        active_projects.append(
            {
                "project": proj_name,
                "articles": len(items),
                "updated": latest,
                "days_idle": days_idle,
                "overview_title": overview_item["title"] if overview_item else None,
                "overview_source": overview_item["source"] if overview_item else None,
                "overview_status": overview_item["status"] if overview_item else "",
                "pending_articles": pending_items,
                "all_inactive": inactive_only,
                "recent": days_idle is not None and days_idle <= recent_days,
            }
        )
    active_projects.sort(key=lambda p: (p["updated"], p["project"]), reverse=True)

    primary = [r for r in records if r["lifecycle"] not in ("prior_triage", "sample", "inactive")]
    pending_list = sorted(
        [r for r in primary if r["lifecycle"] == "pending_or_investigating"],
        key=lambda r: (r["updated"], r["signal_score"]),
        reverse=True,
    )
    time_sensitive = sorted(
        [r for r in primary if r["time_signals"]],
        key=lambda r: (
            min(abs(h["delta_days"]) for h in r["time_signals"]),
            -r["signal_score"],
        ),
    )
    high_priority = sorted(
        [r for r in primary if r["priority_signals"]],
        key=lambda r: (r["signal_score"], r["updated"]),
        reverse=True,
    )
    top_candidates = sorted(
        primary,
        key=lambda r: (r["signal_score"], r["updated"], r["title"]),
        reverse=True,
    )

    gaps = build_gaps(records, posts_root, repo_root)
    changes = group_recent_changes(recent_commits, known_before)
    changes["since"] = since_24h.isoformat()
    changes["until"] = now.isoformat()
    todo_rollup = build_todo_rollup(records, prior_triage, top_candidates)

    return {
        "generated_for_date": today.isoformat(),
        "generated_at": now.isoformat(),
        "mode": mode,
        "recent_window_days": recent_days,
        "repo_root": str(repo_root),
        "changes_24h": changes,
        "todo_rollup": todo_rollup,
        "gaps": gaps,
        "totals": {
            "articles_scanned": len(records),
            "bytes_scanned": sum(r["bytes"] for r in records),
            "by_lifecycle": dict(lifecycle_counts),
            "by_top_category": dict(top_category_counts),
        },
        "prior_triage_reports": [
            {
                "title": r["title"],
                "source": r["source"],
                "updated": r["updated"],
                "status": r["status"],
                "triage_scope": r.get("triage_scope") or "corpus",
                "open_todos": sum(1 for item in r.get("carried_todos") or [] if (item.get("state") or "open") != "done"),
            }
            for r in prior_triage
        ],
        "active_projects": active_projects,
        "pending_and_investigating": pending_list,
        "time_sensitive": time_sensitive,
        "high_priority_issues": high_priority,
        "top_candidates": top_candidates,
        "all_articles": [
            {
                "title": r["title"],
                "source": r["source"],
                "categories": r["categories"],
                "updated": r["updated"],
                "status": r["status"],
                "lifecycle": r["lifecycle"],
                "bytes": r["bytes"],
                "signal_score": r["signal_score"],
                "signal_reasons": r["signal_reasons"],
            }
            for r in sorted(records, key=lambda x: (x["updated"], x["title"]), reverse=True)
        ],
    }


def append_recent_changes(lines: list[str], report: dict, max_commits: int = 40) -> None:
    changes = report.get("changes_24h") or {}
    lines.append("## Changes in the Last 24 Hours")
    lines.append(f"- Window: `{changes.get('since', '')}` to `{changes.get('until', '')}` ({changes.get('commit_count', 0)} commits)")
    groups = changes.get("groups") or []
    if not groups:
        lines.append("- No commits in this window.")
        lines.append("")
        return
    shown = 0
    for group in groups:
        lines.append(
            f"### {group['contributor']} ({group['commit_count']} commits, {group['page_count']} article paths)"
        )
        for commit in group["commits"]:
            if shown >= max_commits:
                lines.append(f"- … {changes.get('commit_count', 0) - shown} more commits omitted")
                lines.append("")
                return
            shown += 1
            lines.append(f"- `{commit['short_hash']}` {commit['date']} {commit['subject']}")
            if commit["author"] != group["contributor"]:
                lines.append(f"  - git author: {commit['author']}")
            for page in commit["pages"]:
                moved = f" from `{page['old_path']}`" if page.get("old_path") else ""
                lines.append(f"  - {page['change']}: `{page['path']}`{moved}")
    lines.append("")


def append_todo_rollup(lines: list[str], report: dict) -> None:
    rollup = report.get("todo_rollup") or {}
    previous = rollup.get("previous_report")
    lines.append("## Carried To-dos")
    if previous:
        lines.append(
            f"- Previous corpus report: **{previous['title']}** ({previous['updated']}) · `{previous['source']}`"
        )
    else:
        lines.append("- No previous corpus triage report with a ledger.")
    lines.append(f"### New candidates ({len(rollup.get('new_candidates') or [])})")
    if rollup.get("new_candidates"):
        for item in rollup["new_candidates"]:
            lines.append(
                f"- **{item['title']}** (score {item['signal_score']}, {item['why']}) · `{item['source']}`"
            )
    else:
        lines.append("- None.")
    lines.append(f"### Still open ({len(rollup.get('still_open') or [])})")
    if rollup.get("still_open"):
        for item in rollup["still_open"]:
            source = f" · source: {item['source']}" if item.get("source") else ""
            lines.append(f"- `{item['id']}` (opened {item.get('opened') or 'unknown'}) {item.get('text', '')}{source}")
    else:
        lines.append("- None.")
    lines.append(f"### Done since previous ({len(rollup.get('done_since_previous') or [])})")
    if rollup.get("done_since_previous"):
        for item in rollup["done_since_previous"]:
            lines.append(f"- `{item['id']}` {item.get('text', '')} — {item.get('reason', 'done')}")
    else:
        lines.append("- None.")
    already = rollup.get("already_done") or []
    if already:
        lines.append(f"### Already done ({len(already)})")
        for item in already:
            lines.append(f"- `{item['id']}` closed {item.get('closed') or 'unknown'} {item.get('text', '')}")
    lines.append("")


def append_gaps(lines: list[str], report: dict, max_list: int) -> None:
    gaps = report.get("gaps") or {}
    lines.append("## Category and Article Gaps")
    empty = gaps.get("empty_categories") or []
    thin = gaps.get("thin_categories") or []
    stubs = gaps.get("stubs") or []
    markers = gaps.get("todo_markers") or []
    broken = gaps.get("broken_internal_links") or []
    lines.append(
        f"- Empty categories: {len(empty)}. Thin categories: {len(thin)}. "
        f"Stubs under {STUB_WORD_LIMIT} words: {len(stubs)}. "
        f"TODO/FIXME markers: {len(markers)}. Broken internal links: {len(broken)}."
    )
    if empty:
        lines.append("### Empty categories")
        for item in empty[:max_list]:
            lines.append(f"- `{item['category']}`")
    if thin:
        lines.append(f"### Thin categories (top {max_list})")
        for item in thin[:max_list]:
            title = f" · {item['title']}" if item.get("title") else ""
            lines.append(
                f"- `{item['category']}` — {item['articles']} article(s), {item['words']} words, {item['reason']}{title}"
            )
    if stubs:
        lines.append(f"### Stubs (top {max_list})")
        for item in stubs[:max_list]:
            lines.append(f"- **{item['title']}** ({item['words']} words) · `{item['source']}`")
    if markers:
        lines.append(f"### TODO / FIXME (top {max_list})")
        for item in markers[:max_list]:
            lines.append(f"- **{item['title']}** line {item['line']} {item['marker']}: {item['context']}")
    if broken:
        lines.append(f"### Broken internal links (top {max_list})")
        for item in broken[:max_list]:
            lines.append(f"- **{item['title']}** {item['kind']} `{item['target']}` · `{item['source']}`")
    if not any((empty, thin, stubs, markers, broken)):
        lines.append("- No empty categories, thin categories, stubs, TODO/FIXME markers, or broken internal links.")
    lines.append("")


def format_daily(report: dict, max_list: int) -> str:
    totals = report["totals"]
    short_list = min(max_list, 8)
    lines = [
        f"# Agent Wiki Daily Digest Scan ({report['generated_for_date']})",
        "",
        f"- **Mode**: daily",
        f"- **Articles scanned**: {totals['articles_scanned']} ({totals['bytes_scanned']:,} bytes)",
        f"- **Recent window**: last {report['recent_window_days']} days",
        f"- **By lifecycle**: "
        + ", ".join(f"{k}: {v}" for k, v in sorted(totals["by_lifecycle"].items())),
        "",
    ]
    append_recent_changes(lines, report)
    append_todo_rollup(lines, report)
    append_gaps(lines, report, short_list)
    lines.append(f"## Top Deep-Read Candidates (top {short_list})")
    for record in report["top_candidates"][:short_list]:
        status = f" · status: {record['status']}" if record["status"] else ""
        lines.append(
            f"- [{record['signal_score']}] **{record['title']}** (updated {record['updated']}{status}) — "
            f"{', '.join(record['signal_reasons'])} · `{record['source']}`"
        )
    lines.append("")
    lines.append("Weekly mode includes project rollup, deadlines, and the longer blocker lists.")
    lines.append("")
    return "\n".join(lines)


def format_markdown(report: dict, max_list: int = 25) -> str:
    if report.get("mode") == "daily":
        return format_daily(report, max_list)
    totals = report["totals"]
    lines = [
        f"# Agent Wiki Corpus Triage Scan ({report['generated_for_date']})",
        "",
        f"- **Mode**: {report.get('mode', 'weekly')}",
        f"- **Articles scanned**: {totals['articles_scanned']} ({totals['bytes_scanned']:,} bytes)",
        f"- **Recent window**: last {report['recent_window_days']} days",
        f"- **By top category**: "
        + ", ".join(f"{k}: {v}" for k, v in sorted(totals["by_top_category"].items())),
        f"- **By lifecycle**: "
        + ", ".join(f"{k}: {v}" for k, v in sorted(totals["by_lifecycle"].items())),
        "",
    ]

    lines.append("## Prior Triage Reports")
    if report["prior_triage_reports"]:
        for item in report["prior_triage_reports"]:
            status = f" ({item['status']})" if item["status"] else ""
            scope = item.get("triage_scope") or "corpus"
            lines.append(
                f"- {item['updated']} — **{item['title']}**{status} · scope `{scope}` · "
                f"{item.get('open_todos', 0)} open ledger items · `{item['source']}`"
            )
    else:
        lines.append("- None yet (baseline triage run).")
    lines.append("")
    append_recent_changes(lines, report)
    append_todo_rollup(lines, report)
    append_gaps(lines, report, max_list)

    lines.append("## Active Projects Rollup (excluding Sample)")
    for proj in report["active_projects"]:
        tag = "RECENT" if proj["recent"] else f"idle {proj['days_idle']}d"
        pending = f" · pending: {len(proj['pending_articles'])}" if proj["pending_articles"] else ""
        status = f" · overview status: {proj['overview_status']}" if proj["overview_status"] else ""
        lines.append(
            f"- **{proj['project']}** ({proj['articles']} articles, updated {proj['updated']}, {tag}{pending}{status})"
        )
    lines.append("")

    lines.append(f"## Pending / Investigating / Unfinished Statuses ({len(report['pending_and_investigating'])})")
    for r in report["pending_and_investigating"]:
        lines.append(
            f"- **{r['title']}** — `{r['status']}` · updated {r['updated']} · `{r['source']}`"
        )
    lines.append("")

    lines.append(f"## Time-Sensitive Date & Deadline Candidates ({len(report['time_sensitive'])} total, top {max_list})")
    for r in report["time_sensitive"][:max_list]:
        hit = r["time_signals"][0]
        lines.append(
            f"- **{r['title']}** (updated {r['updated']}, {hit['horizon']} `{hit['date']}`, delta {hit['delta_days']:+d}d) · `{r['source']}`"
        )
        lines.append(f"  - {hit['context']}")
    lines.append("")

    lines.append(f"## High-Priority Issue / Blocker Candidates ({len(report['high_priority_issues'])} total, top {max_list})")
    for r in report["high_priority_issues"][:max_list]:
        lines.append(
            f"- **{r['title']}** (score {r['signal_score']}, updated {r['updated']}, {', '.join(r['signal_reasons'])}) · `{r['source']}`"
        )
        for cue in r["priority_signals"][:2]:
            lines.append(f"  - {cue}")
    lines.append("")

    lines.append(f"## Top Overall Deep-Read Candidates (top {max_list})")
    for r in report["top_candidates"][:max_list]:
        status = f" · status: {r['status']}" if r["status"] else ""
        lines.append(
            f"- [{r['signal_score']}] **{r['title']}** (updated {r['updated']}{status}) — {', '.join(r['signal_reasons'])} · `{r['source']}`"
        )
        for sec in r["actionable_sections"][:2]:
            lines.append(f"  - *{sec['heading']}*: {sec['excerpt']}")
    lines.append("")

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=".", help="Path to the Agent Wiki repository root")
    parser.add_argument("--today", help="Override reference date (YYYY-MM-DD, America/Los_Angeles)")
    parser.add_argument("--mode", choices=("weekly", "daily"), default="weekly", help="weekly is the full scan; daily is the short digest scan")
    parser.add_argument("--days", type=int, default=None, help="Recent activity window in days (weekly default 30, daily default 1)")
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    parser.add_argument("--max-list", type=int, default=25, help="Max items per shortlist in Markdown output")
    args = parser.parse_args(argv)

    recent_days = args.days if args.days is not None else (1 if args.mode == "daily" else 30)
    ref_date = date.fromisoformat(args.today) if args.today else None
    report = scan_corpus(Path(args.repo), today=ref_date, recent_days=recent_days, mode=args.mode)
    if args.format == "json":
        sys.stdout.write(json.dumps(report, indent=2) + "\n")
    else:
        sys.stdout.write(format_markdown(report, max_list=args.max_list))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
