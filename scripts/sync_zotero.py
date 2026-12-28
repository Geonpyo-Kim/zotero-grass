#!/usr/bin/env python3
"""
Zotero Grass — Privacy-First Zotero PDF Annotation Sync & Sanitizer

Fetches items from Zotero Web API v3 (or a local raw JSON export for testing),
maps PDF annotations (highlights with comments, sticky notes, optional child notes)
to their parent papers, discards ALL private annotation/note text, matches
optional blog review URLs, and writes a sanitized public JSON for the frontend.

Uses only the Python 3.9+ standard library (optional `tzdata` for Windows IANA tz).
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

try:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
except ImportError:  # pragma: no cover
    ZoneInfo = None  # type: ignore
    ZoneInfoNotFoundError = Exception  # type: ignore


# Fallback fixed offsets when tzdata is not installed on Windows
COMMON_TZ_OFFSETS: dict[str, int] = {
    "UTC": 0,
    "Etc/UTC": 0,
    "Asia/Seoul": 9,
    "Asia/Tokyo": 9,
    "Asia/Shanghai": 8,
    "Asia/Singapore": 8,
    "Asia/Taipei": 8,
    "Asia/Hong_Kong": 8,
    "Asia/Kolkata": 5,
    "Europe/London": 0,
    "Europe/Berlin": 1,
    "Europe/Paris": 1,
    "America/New_York": -5,
    "America/Chicago": -6,
    "America/Denver": -7,
    "America/Los_Angeles": -8,
}

ARXIV_RE = re.compile(
    r"(?:arxiv\.org/(?:abs|pdf)/|arXiv[:\s]+)(\d{4}\.\d{4,5})(?:v\d+)?",
    re.IGNORECASE,
)
YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2})\b")
URL_RE = re.compile(r"https?://[^\s<>\"')]+", re.IGNORECASE)
HTML_TAG_RE = re.compile(r"<[^>]+>")


def get_tz(tz_name: str) -> Any:
    """Resolve an IANA timezone name or UTC±H offset string."""
    tz_name = (tz_name or "Asia/Seoul").strip()
    if ZoneInfo is not None:
        try:
            return ZoneInfo(tz_name)
        except ZoneInfoNotFoundError:
            pass
    if tz_name in COMMON_TZ_OFFSETS:
        return timezone(timedelta(hours=COMMON_TZ_OFFSETS[tz_name]))
    m = re.match(r"^(?:UTC|GMT)?([+-])(\d{1,2})(?::?(\d{2}))?$", tz_name, re.I)
    if m:
        sign = 1 if m.group(1) == "+" else -1
        hours = int(m.group(2))
        mins = int(m.group(3) or "0")
        return timezone(timedelta(minutes=sign * (hours * 60 + mins)))
    return timezone(timedelta(hours=9))


def parse_zotero_dt(iso_str: str | None, tz: Any) -> datetime | None:
    """Parse Zotero ISO-8601 UTC timestamp and convert to target timezone."""
    if not iso_str:
        return None
    s = iso_str.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(tz)


def normalize_tag(tag: str) -> str:
    """Normalize a Zotero tag for matching (strip leading #, lowercase)."""
    return tag.strip().lstrip("#").strip().lower()


def clean_display_tag(tag: str) -> str:
    """Keep nice casing for display tags while stripping leading #."""
    return tag.strip().lstrip("#").strip()


def normalize_doi(doi: str | None) -> str:
    if not doi:
        return ""
    d = doi.strip().lower()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi:"):
        if d.startswith(prefix):
            d = d[len(prefix) :]
    return d.strip()


def extract_arxiv_id(paper_data: dict[str, Any]) -> str | None:
    """Extract canonical arXiv ID (e.g. 2307.15818) from paper metadata fields."""
    candidates = [
        paper_data.get("url", ""),
        paper_data.get("DOI", ""),
        paper_data.get("extra", ""),
        paper_data.get("archiveID", ""),
        paper_data.get("publicationTitle", ""),
        paper_data.get("callNumber", ""),
    ]
    for text in candidates:
        if not text:
            continue
        m = ARXIV_RE.search(str(text))
        if m:
            return m.group(1)
    return None


def format_authors(creators: list[dict[str, Any]] | None) -> str:
    """Format Zotero creators list concisely (e.g., 'Brohan et al.')."""
    if not creators:
        return ""
    authors = [c for c in creators if c.get("creatorType", "author") == "author"]
    if not authors:
        authors = creators

    def name_of(c: dict[str, Any]) -> str:
        if c.get("lastName"):
            return str(c["lastName"]).strip()
        if c.get("name"):
            return str(c["name"]).strip()
        return str(c.get("firstName", "")).strip()

    names = [name_of(c) for c in authors if name_of(c)]
    if not names:
        return ""
    if len(names) == 1:
        return names[0]
    if len(names) == 2:
        return f"{names[0]} & {names[1]}"
    return f"{names[0]} et al."


def extract_year(date_str: str | None) -> int | None:
    if not date_str:
        return None
    m = YEAR_RE.search(str(date_str))
    return int(m.group(1)) if m else None


def extract_venue(paper_data: dict[str, Any]) -> str:
    """Pick the most informative venue/journal/conference label."""
    for field in (
        "conferenceName",
        "proceedingsTitle",
        "journalAbbreviation",
        "publicationTitle",
        "repository",
        "publisher",
    ):
        val = (paper_data.get(field) or "").strip()
        if val:
            return val
    if extract_arxiv_id(paper_data):
        return "arXiv"
    return ""


def extract_paper_url(paper_data: dict[str, Any]) -> str | None:
    url = (paper_data.get("url") or "").strip()
    if url.startswith(("http://", "https://")):
        return url
    doi = normalize_doi(paper_data.get("DOI"))
    if doi:
        return f"https://doi.org/{doi}"
    arxiv_id = extract_arxiv_id(paper_data)
    if arxiv_id:
        return f"https://arxiv.org/abs/{arxiv_id}"
    return None


def extract_blog_from_extra(
    extra: str | None, prefixes: list[str]
) -> tuple[str | None, str | None]:
    """
    Parse lines like:
      Blog: https://geonpyo-kim.github.io/blog/rt-2/
      Review: RT-2 Review | https://geonpyo-kim.github.io/blog/rt-2/
    """
    if not extra:
        return None, None
    norm_prefixes = [p.strip().lower() for p in prefixes if p.strip()]
    for raw_line in str(extra).splitlines():
        line = raw_line.strip()
        low = line.lower()
        for pref in norm_prefixes:
            if low.startswith(pref):
                rest = line[len(pref) :].strip()
                m = URL_RE.search(rest)
                if not m:
                    continue
                url = m.group(0).rstrip(".,;)")
                title_part = rest[: m.start()].strip().rstrip("|-:").strip()
                return url, (title_part or None)
    return None, None


def resolve_review_link(
    paper_key: str,
    paper_data: dict[str, Any],
    linked_uris: list[dict[str, str]],
    reviews_cfg: dict[str, Any],
    blog_base_url: str,
    extra_prefixes: list[str],
) -> tuple[str | None, str | None]:
    """
    3-tier blog review URL matcher:
      1. Zotero Extra field (e.g. 'Blog: https://...')
      2. Attached Link to URI matching profile.blogBaseUrl
      3. Manual data/reviews.json mapping (byZoteroKey -> byArxivId -> byDoi)
    """
    # Tier 1: Extra field
    url, title = extract_blog_from_extra(paper_data.get("extra"), extra_prefixes)
    if url:
        return url, title

    # Tier 2: Attached Link to URI matching blogBaseUrl
    base = (blog_base_url or "").strip().rstrip("/").lower()
    if base:
        for att in linked_uris:
            att_url = (att.get("url") or "").strip()
            if att_url.lower().startswith(base):
                att_title = (att.get("title") or "").strip() or None
                return att_url, att_title

    # Tier 3: Manual reviews.json
    def unpack_entry(entry: Any) -> tuple[str | None, str | None]:
        if isinstance(entry, str) and entry.strip():
            return entry.strip(), None
        if isinstance(entry, dict) and entry.get("url"):
            return str(entry["url"]).strip(), (
                str(entry["title"]).strip() if entry.get("title") else None
            )
        return None, None

    by_key = reviews_cfg.get("byZoteroKey") or {}
    if paper_key in by_key:
        return unpack_entry(by_key[paper_key])

    arxiv_id = extract_arxiv_id(paper_data)
    by_arxiv = reviews_cfg.get("byArxivId") or {}
    if arxiv_id and arxiv_id in by_arxiv:
        return unpack_entry(by_arxiv[arxiv_id])

    doi = normalize_doi(paper_data.get("DOI"))
    by_doi = {normalize_doi(k): v for k, v in (reviews_cfg.get("byDoi") or {}).items()}
    if doi and doi in by_doi:
        return unpack_entry(by_doi[doi])

    return None, None


def strip_html_has_text(note_html: str | None) -> bool:
    """Check whether a Zotero child note has non-empty text, without returning text."""
    if not note_html:
        return False
    plain = html.unescape(HTML_TAG_RE.sub(" ", str(note_html))).strip()
    return len(plain) > 0


def compute_level(
    notes: int, highlights: int, finished: int, grass_cfg: dict[str, Any]
) -> tuple[int, float]:
    """Compute grass activity score and GitHub-style level (0..4)."""
    min_notes = int(grass_cfg.get("minNotesForActive", 1))
    min_hl_fallback = int(grass_cfg.get("minHighlightsFallback", 0))
    note_weight = float(grass_cfg.get("noteWeight", 1))
    hl_weight = float(grass_cfg.get("highlightWeight", 0))
    fin_bonus = float(grass_cfg.get("finishedBonus", 0))
    thresholds = grass_cfg.get("levelThresholds") or [1, 2, 4, 7]
    if len(thresholds) != 4:
        thresholds = [1, 2, 4, 7]

    score = round(notes * note_weight + highlights * hl_weight + finished * fin_bonus, 2)
    is_active = (notes >= min_notes) or (
        min_hl_fallback > 0 and highlights >= min_hl_fallback
    )
    if not is_active:
        return 0, score

    if score >= thresholds[3]:
        level = 4
    elif score >= thresholds[2]:
        level = 3
    elif score >= thresholds[1]:
        level = 2
    elif score >= thresholds[0]:
        level = 1
    else:
        # Active via fallback rule even if weighted score < threshold[0]
        level = 1
    return level, score


def compute_streaks(active_dates: list[str], today_iso: str) -> tuple[int, int]:
    """Compute (current_streak, longest_streak) from sorted YYYY-MM-DD strings."""
    if not active_dates:
        return 0, 0
    parsed = sorted({date.fromisoformat(d) for d in active_dates})
    longest = 1
    run = 1
    for i in range(1, len(parsed)):
        if (parsed[i] - parsed[i - 1]).days == 1:
            run += 1
            if run > longest:
                longest = run
        else:
            run = 1

    today = date.fromisoformat(today_iso)
    active_set = set(parsed)
    cursor = today if today in active_set else (today - timedelta(days=1))
    current = 0
    while cursor in active_set:
        current += 1
        cursor -= timedelta(days=1)

    return current, longest


def zotero_api_get_all(
    user_id: str,
    api_key: str,
    endpoint: str,
    library_type: str = "users",
    extra_params: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Paginate through a Zotero Web API v3 endpoint using stdlib urllib."""
    base = f"https://api.zotero.org/{library_type}/{user_id}/{endpoint.lstrip('/')}"
    results: list[dict[str, Any]] = []
    start = 0
    limit = 100

    while True:
        params = {"format": "json", "limit": str(limit), "start": str(start)}
        if extra_params:
            params.update(extra_params)
        url = f"{base}?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(
            url,
            headers={
                "Zotero-API-Version": "3",
                "Zotero-API-Key": api_key,
                "User-Agent": "zotero-grass/1.0",
            },
        )
        retries = 0
        while True:
            try:
                with urllib.request.urlopen(req, timeout=30) as resp:
                    backoff = resp.headers.get("Backoff")
                    total_header = resp.headers.get("Total-Results")
                    batch = json.loads(resp.read().decode("utf-8"))
                    if backoff:
                        time.sleep(min(float(backoff), 10.0))
                    break
            except urllib.error.HTTPError as exc:
                if exc.code in (429, 503) and retries < 3:
                    retry_after = float(exc.headers.get("Retry-After", "3"))
                    time.sleep(min(retry_after, 15.0))
                    retries += 1
                    continue
                raise RuntimeError(
                    f"Zotero API error {exc.code} on {endpoint}: {exc.reason}"
                ) from exc

        if not batch:
            break
        results.extend(batch)
        start += len(batch)
        if total_header is not None and start >= int(total_header):
            break
        if len(batch) < limit:
            break

    return results


def build_public_dataset(
    raw_items: list[dict[str, Any]],
    config: dict[str, Any],
    reviews_cfg: dict[str, Any],
    collections: list[dict[str, Any]] | None = None,
    edit_history: dict[str, dict[str, int]] | None = None,
    now_dt: datetime | None = None,
) -> tuple[dict[str, Any], dict[str, dict[str, int]]]:
    """
    Transform raw Zotero items into the privacy-sanitized public JSON structure.
    Returns (public_data, updated_edit_history).
    """
    z_cfg = config.get("zotero") or {}
    p_cfg = config.get("profile") or {}
    g_cfg = config.get("grass") or {}
    s_cfg = config.get("site") or {}

    tz = get_tz(z_cfg.get("timezone", "Asia/Seoul"))
    now = now_dt.astimezone(tz) if now_dt else datetime.now(tz)
    today_iso = now.date().isoformat()

    tag_cfg = z_cfg.get("tags") or {}
    tag_reading = normalize_tag(tag_cfg.get("reading", "reading"))
    tag_finished = normalize_tag(tag_cfg.get("finished", "read"))
    tag_starred = normalize_tag(tag_cfg.get("starred", "star"))
    tag_private = normalize_tag(tag_cfg.get("private", "private"))
    system_tags = {tag_reading, tag_finished, tag_starred, tag_private}

    private_mode = (z_cfg.get("privateMode") or "mask").strip().lower()
    private_title = (z_cfg.get("privateTitle") or "Private Paper").strip()
    count_child_notes = bool(z_cfg.get("countChildNotes", True))
    blog_base_url = p_cfg.get("blogBaseUrl") or ""
    extra_prefixes = z_cfg.get("blogExtraPrefixes") or ["Blog:", "Review:", "Post:"]

    # Resolve excluded collection keys by key or case-insensitive name
    excluded_raw = {
        str(c).strip().lower() for c in (z_cfg.get("excludedCollections") or []) if c
    }
    excluded_collection_keys: set[str] = set()
    for col in collections or []:
        c_key = col.get("key") or col.get("data", {}).get("key", "")
        c_name = (col.get("data", {}).get("name") or "").strip().lower()
        if c_key.lower() in excluded_raw or c_name in excluded_raw:
            excluded_collection_keys.add(c_key)
    # Also allow direct keys if collections list wasn't fetched
    for raw_k in z_cfg.get("excludedCollections") or []:
        excluded_collection_keys.add(str(raw_k).strip())

    # 1. Partition items into papers, attachments, annotations, child notes
    papers: dict[str, dict[str, Any]] = {}
    attachment_parent: dict[str, str] = {}
    linked_uris_by_paper: dict[str, list[dict[str, str]]] = defaultdict(list)
    annotations: list[dict[str, Any]] = []
    child_notes: list[dict[str, Any]] = []

    for item in raw_items:
        data = item.get("data") or item
        if data.get("deleted") or data.get("itemType") is None:
            continue
        item_type = data.get("itemType")
        key = data.get("key") or item.get("key")
        if not key:
            continue

        if item_type == "attachment":
            parent = data.get("parentItem")
            if parent:
                attachment_parent[key] = parent
                if data.get("linkMode") == "linked_url" and data.get("url"):
                    linked_uris_by_paper[parent].append(
                        {
                            "url": str(data.get("url", "")),
                            "title": str(data.get("title", "")),
                        }
                    )
        elif item_type == "annotation":
            annotations.append(data)
        elif item_type == "note":
            if data.get("parentItem"):
                child_notes.append(data)
        else:
            papers[key] = data

    # 2. Build sanitized metadata for each paper
    paper_meta: dict[str, dict[str, Any]] = {}
    for p_key, p_data in papers.items():
        raw_tags = [
            t.get("tag", "") for t in (p_data.get("tags") or []) if isinstance(t, dict)
        ]
        norm_tags = {normalize_tag(t) for t in raw_tags if t}
        p_cols = set(p_data.get("collections") or [])

        is_private = (tag_private in norm_tags) or bool(
            p_cols & excluded_collection_keys
        )
        if is_private and private_mode == "exclude":
            continue

        display_tags: list[str] = []
        seen_t: set[str] = set()
        for t in raw_tags:
            nt = normalize_tag(t)
            if not nt or nt in system_tags or nt in seen_t:
                continue
            seen_t.add(nt)
            display_tags.append(clean_display_tag(t))

        if tag_finished in norm_tags:
            status = "finished"
        elif tag_reading in norm_tags:
            status = "reading"
        else:
            status = "unspecified"

        is_starred = tag_starred in norm_tags

        if is_private:
            anon_id = "private-" + hashlib.sha256(p_key.encode("utf-8")).hexdigest()[:8]
            paper_meta[p_key] = {
                "key": anon_id,
                "isPrivate": True,
                "title": private_title,
                "authors": "",
                "venue": "",
                "year": None,
                "url": None,
                "reviewUrl": None,
                "reviewTitle": None,
                "tags": [],
                "status": "reading" if status == "reading" else "unspecified",
                "isStarred": False,
                "dateAdded": p_data.get("dateAdded"),
                "dateModified": p_data.get("dateModified"),
            }
        else:
            review_url, review_title = resolve_review_link(
                paper_key=p_key,
                paper_data=p_data,
                linked_uris=linked_uris_by_paper.get(p_key, []),
                reviews_cfg=reviews_cfg,
                blog_base_url=blog_base_url,
                extra_prefixes=extra_prefixes,
            )
            paper_meta[p_key] = {
                "key": p_key,
                "isPrivate": False,
                "title": (p_data.get("title") or "Untitled Paper").strip(),
                "authors": format_authors(p_data.get("creators")),
                "venue": extract_venue(p_data),
                "year": extract_year(p_data.get("date")),
                "url": extract_paper_url(p_data),
                "reviewUrl": review_url,
                "reviewTitle": review_title,
                "tags": display_tags,
                "status": status,
                "isStarred": is_starred,
                "dateAdded": p_data.get("dateAdded"),
                "dateModified": p_data.get("dateModified"),
            }

    # 3. Aggregate daily activity per (day_iso, paper_key)
    # Structure: daily_paper[day_iso][p_key] = {"notes": int, "highlights": int, "pages": set[str]}
    daily_paper: dict[str, dict[str, dict[str, Any]]] = defaultdict(
        lambda: defaultdict(lambda: {"notes": 0, "highlights": 0, "pages": set()})
    )
    paper_totals: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"notes": 0, "highlights": 0, "pages": set(), "lastActiveDate": None}
    )

    updated_edit_history: dict[str, dict[str, int]] = {
        d: dict(pmap) for d, pmap in (edit_history or {}).items()
    }
    observed_mod_edits: dict[str, dict[str, int]] = defaultdict(
        lambda: defaultdict(int)
    )

    def record_event(
        day_iso: str,
        p_key: str,
        add_note: int = 0,
        add_highlight: int = 0,
        page_label: str = "",
        count_toward_total: bool = True,
    ) -> None:
        bucket = daily_paper[day_iso][p_key]
        bucket["notes"] += add_note
        bucket["highlights"] += add_highlight
        if page_label:
            bucket["pages"].add(page_label)

        tot = paper_totals[p_key]
        if count_toward_total:
            tot["notes"] += add_note
            tot["highlights"] += add_highlight
            if page_label:
                tot["pages"].add(page_label)
        if tot["lastActiveDate"] is None or day_iso > tot["lastActiveDate"]:
            tot["lastActiveDate"] = day_iso

    for ann in annotations:
        att_key = ann.get("parentItem")
        if not att_key:
            continue
        p_key = attachment_parent.get(att_key)
        if not p_key or p_key not in paper_meta:
            continue

        ann_type = (ann.get("annotationType") or "").strip().lower()
        # PRIVACY: Only inspect boolean presence of comment; NEVER keep its text!
        has_comment = bool((ann.get("annotationComment") or "").strip())
        is_note = (ann_type == "note") or has_comment
        is_highlight = ann_type in ("highlight", "underline", "image", "ink")
        page_label = str(ann.get("annotationPageLabel") or "").strip()

        dt_added = parse_zotero_dt(ann.get("dateAdded"), tz)
        dt_mod = parse_zotero_dt(ann.get("dateModified"), tz)
        if not dt_added and not dt_mod:
            continue

        added_day = (dt_added or dt_mod).date().isoformat()  # type: ignore[union-attr]
        record_event(
            day_iso=added_day,
            p_key=p_key,
            add_note=1 if is_note else 0,
            add_highlight=1 if is_highlight else 0,
            page_label=page_label,
        )

        # If a comment/note was edited on a later day, record that activity too
        if dt_mod and is_note:
            mod_day = dt_mod.date().isoformat()
            if mod_day > added_day:
                observed_mod_edits[mod_day][p_key] += 1

    if count_child_notes:
        for c_note in child_notes:
            p_key = c_note.get("parentItem")
            if not p_key or p_key not in paper_meta:
                continue
            # PRIVACY: Check non-empty only; discard HTML content immediately
            if not strip_html_has_text(c_note.get("note")):
                continue
            dt_added = parse_zotero_dt(c_note.get("dateAdded"), tz)
            dt_mod = parse_zotero_dt(c_note.get("dateModified"), tz)
            if not dt_added and not dt_mod:
                continue
            added_day = (dt_added or dt_mod).date().isoformat()  # type: ignore[union-attr]
            record_event(day_iso=added_day, p_key=p_key, add_note=1)
            if dt_mod:
                mod_day = dt_mod.date().isoformat()
                if mod_day > added_day:
                    observed_mod_edits[mod_day][p_key] += 1

    # Merge observed modification edits into persistent edit history (preserves overwritten days)
    for mod_day, pmap in observed_mod_edits.items():
        if mod_day not in updated_edit_history:
            updated_edit_history[mod_day] = {}
        for p_key, cnt in pmap.items():
            prev = updated_edit_history[mod_day].get(p_key, 0)
            updated_edit_history[mod_day][p_key] = max(prev, cnt)

    for edit_day, pmap in updated_edit_history.items():
        for p_key, cnt in pmap.items():
            if p_key in paper_meta and cnt > 0:
                record_event(
                    day_iso=edit_day,
                    p_key=p_key,
                    add_note=cnt,
                    count_toward_total=False,
                )

    # 4. Build dailyActivity dictionary with scores & levels
    daily_activity: dict[str, dict[str, Any]] = {}
    active_dates: list[str] = []
    this_year = str(now.year)
    active_days_this_year = 0
    total_notes_all = 0
    total_highlights_all = 0

    for day_iso in sorted(daily_paper.keys()):
        day_papers_map = daily_paper[day_iso]
        day_notes = 0
        day_highlights = 0
        day_pages = 0
        day_finished = 0
        day_paper_list: list[dict[str, Any]] = []

        for p_key, counts in day_papers_map.items():
            meta = paper_meta[p_key]
            p_notes = counts["notes"]
            p_hl = counts["highlights"]
            p_pages = len(counts["pages"])

            day_notes += p_notes
            day_highlights += p_hl
            day_pages += p_pages
            if (
                meta["status"] == "finished"
                and paper_totals[p_key]["lastActiveDate"] == day_iso
            ):
                day_finished += 1

            day_paper_list.append(
                {
                    "key": meta["key"],
                    "isPrivate": meta["isPrivate"],
                    "title": meta["title"],
                    "authors": meta["authors"],
                    "venue": meta["venue"],
                    "year": meta["year"],
                    "url": meta["url"],
                    "reviewUrl": meta["reviewUrl"],
                    "reviewTitle": meta["reviewTitle"],
                    "tags": meta["tags"],
                    "status": meta["status"],
                    "isStarred": meta["isStarred"],
                    "dayNotes": p_notes,
                    "dayHighlights": p_hl,
                    "dayPages": p_pages,
                }
            )

        # Sort papers on a given day: reviewed first, then notes desc, then highlights desc
        day_paper_list.sort(
            key=lambda x: (
                0 if x["reviewUrl"] else 1,
                -x["dayNotes"],
                -x["dayHighlights"],
                x["title"].lower(),
            )
        )

        level, score = compute_level(day_notes, day_highlights, day_finished, g_cfg)
        if level >= 1:
            active_dates.append(day_iso)
            if day_iso.startswith(this_year + "-"):
                active_days_this_year += 1

        total_notes_all += day_notes
        total_highlights_all += day_highlights

        daily_activity[day_iso] = {
            "level": level,
            "score": score,
            "notes": day_notes,
            "highlights": day_highlights,
            "pages": day_pages,
            "paperCount": len(day_paper_list),
            "papers": day_paper_list,
        }

    # 5. Build public papers catalog (excludes masked private items; includes reviewed/starred/active papers)
    public_papers: list[dict[str, Any]] = []
    tag_counter: dict[str, int] = defaultdict(int)
    finished_count = 0
    reviewed_count = 0
    touched_count = 0

    for p_key, meta in paper_meta.items():
        tot = paper_totals.get(p_key)
        has_activity = bool(tot and (tot["notes"] > 0 or tot["highlights"] > 0))
        if has_activity:
            touched_count += 1
        if meta["isPrivate"]:
            continue

        include_in_catalog = (
            has_activity
            or meta["status"] in ("reading", "finished")
            or meta["isStarred"]
            or bool(meta["reviewUrl"])
        )
        if not include_in_catalog:
            continue

        if meta["status"] == "finished":
            finished_count += 1
        if meta["reviewUrl"]:
            reviewed_count += 1
        for t in meta["tags"]:
            tag_counter[t] += 1

        public_papers.append(
            {
                "key": meta["key"],
                "title": meta["title"],
                "authors": meta["authors"],
                "venue": meta["venue"],
                "year": meta["year"],
                "url": meta["url"],
                "reviewUrl": meta["reviewUrl"],
                "reviewTitle": meta["reviewTitle"],
                "tags": meta["tags"],
                "status": meta["status"],
                "isStarred": meta["isStarred"],
                "totalNotes": tot["notes"] if tot else 0,
                "totalHighlights": tot["highlights"] if tot else 0,
                "totalPages": len(tot["pages"]) if tot else 0,
                "lastActiveDate": tot["lastActiveDate"] if tot else None,
            }
        )

    public_papers.sort(
        key=lambda x: (
            x["lastActiveDate"] or "0000-00-00",
            x["totalNotes"],
            x["totalHighlights"],
        ),
        reverse=True,
    )

    tag_stats = [
        {"tag": tag, "count": cnt}
        for tag, cnt in sorted(tag_counter.items(), key=lambda kv: (-kv[1], kv[0].lower()))
    ]

    current_streak, longest_streak = compute_streaks(active_dates, today_iso)

    public_data: dict[str, Any] = {
        "schemaVersion": 1,
        "updatedAt": now.isoformat(timespec="seconds"),
        "timezone": z_cfg.get("timezone", "Asia/Seoul"),
        "profile": p_cfg,
        "site": s_cfg,
        "grassConfig": {
            "minNotesForActive": int(g_cfg.get("minNotesForActive", 1)),
            "minHighlightsFallback": int(g_cfg.get("minHighlightsFallback", 0)),
            "noteWeight": float(g_cfg.get("noteWeight", 1)),
            "highlightWeight": float(g_cfg.get("highlightWeight", 0)),
            "levelThresholds": g_cfg.get("levelThresholds") or [1, 2, 4, 7],
        },
        "summary": {
            "currentStreak": current_streak,
            "longestStreak": longest_streak,
            "activeDaysTotal": len(active_dates),
            "activeDaysThisYear": active_days_this_year,
            "totalPapersTouched": touched_count,
            "totalPapersFinished": finished_count,
            "totalPapersReviewed": reviewed_count,
            "totalNotes": total_notes_all,
            "totalHighlights": total_highlights_all,
        },
        "tagStats": tag_stats,
        "dailyActivity": daily_activity,
        "papers": public_papers,
    }
    return public_data, updated_edit_history


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Sync Zotero PDF annotations into a privacy-safe public JSON."
    )
    parser.add_argument("--config", default="config.json", help="Path to config.json")
    parser.add_argument(
        "--reviews", default="data/reviews.json", help="Path to manual reviews.json"
    )
    parser.add_argument(
        "--edit-history",
        default="data/.edit-history.json",
        help="Path to lightweight modification-date history cache (counts only, no text)",
    )
    parser.add_argument(
        "--output",
        default="site/data/reading-data.json",
        help="Output path for sanitized public JSON",
    )
    parser.add_argument(
        "--svg",
        default="site/heatmap.svg",
        help="Output path for embeddable SVG heatmap (empty string to skip)",
    )
    parser.add_argument(
        "--input-json",
        default="",
        help="Optional local raw Zotero items JSON (skips API call; useful for testing)",
    )
    args = parser.parse_args()

    config_path = Path(args.config)
    if not config_path.exists():
        print(f"Error: config file not found at {config_path}", file=sys.stderr)
        return 1
    config = json.loads(config_path.read_text(encoding="utf-8"))

    reviews_cfg: dict[str, Any] = {}
    reviews_path = Path(args.reviews)
    if reviews_path.exists():
        reviews_cfg = json.loads(reviews_path.read_text(encoding="utf-8"))

    edit_history: dict[str, dict[str, int]] = {}
    edit_hist_path = Path(args.edit_history)
    if edit_hist_path.exists():
        try:
            edit_history = json.loads(edit_hist_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            edit_history = {}

    collections: list[dict[str, Any]] = []
    if args.input_json:
        raw_items = json.loads(Path(args.input_json).read_text(encoding="utf-8"))
    else:
        api_key = os.environ.get("ZOTERO_API_KEY", "").strip()
        user_id = os.environ.get("ZOTERO_USER_ID", "").strip()
        library_type = os.environ.get("ZOTERO_LIBRARY_TYPE", "users").strip() or "users"
        if not api_key or not user_id:
            print(
                "Error: ZOTERO_API_KEY and ZOTERO_USER_ID environment variables are required.",
                file=sys.stderr,
            )
            return 1

        print(f"Fetching Zotero library ({library_type}/{user_id})...")
        raw_items = zotero_api_get_all(
            user_id=user_id,
            api_key=api_key,
            endpoint="items",
            library_type=library_type,
            extra_params={"includeTrashed": "0"},
        )
        print(f"Fetched {len(raw_items)} raw items.")

        if (config.get("zotero") or {}).get("excludedCollections"):
            collections = zotero_api_get_all(
                user_id=user_id,
                api_key=api_key,
                endpoint="collections",
                library_type=library_type,
            )

    public_data, updated_edit_history = build_public_dataset(
        raw_items=raw_items,
        config=config,
        reviews_cfg=reviews_cfg,
        collections=collections,
        edit_history=edit_history,
    )

    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(public_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"Wrote {out_path} "
        f"(active days: {public_data['summary']['activeDaysTotal']}, "
        f"notes: {public_data['summary']['totalNotes']}, "
        f"papers: {len(public_data['papers'])})"
    )

    if updated_edit_history:
        edit_hist_path.parent.mkdir(parents=True, exist_ok=True)
        edit_hist_path.write_text(
            json.dumps(updated_edit_history, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    if args.svg:
        # Import sibling SVG generator
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from generate_svg import render_heatmap_svg

        svg_path = Path(args.svg)
        svg_path.parent.mkdir(parents=True, exist_ok=True)
        svg_path.write_text(render_heatmap_svg(public_data), encoding="utf-8")
        print(f"Wrote {svg_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
