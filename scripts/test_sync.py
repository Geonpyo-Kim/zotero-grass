#!/usr/bin/env python3
"""Unit tests for sync_zotero.py & generate_svg.py (privacy, levels, blog linking, timezone)."""

from __future__ import annotations

import json
import unittest
from datetime import datetime, timedelta, timezone

from generate_svg import render_heatmap_svg
from sync_zotero import build_public_dataset


BASE_CONFIG = {
    "profile": {
        "name": "Test Researcher",
        "blogBaseUrl": "https://geonpyo-kim.github.io/",
    },
    "site": {"accentPalette": "green"},
    "zotero": {
        "timezone": "Asia/Seoul",
        "tags": {
            "reading": "reading",
            "finished": "read",
            "starred": "star",
            "private": "private",
        },
        "privateMode": "mask",
        "privateTitle": "Private Paper",
        "excludedCollections": [],
        "blogExtraPrefixes": ["Blog:", "Review:"],
        "countChildNotes": True,
    },
    "grass": {
        "minNotesForActive": 1,
        "minHighlightsFallback": 0,
        "noteWeight": 1,
        "highlightWeight": 0,
        "finishedBonus": 0,
        "levelThresholds": [1, 2, 4, 7],
    },
}


class TestZoteroSync(unittest.TestCase):
    def test_highlight_comment_levels_and_privacy_sanitization(self) -> None:
        raw_items = [
            {
                "key": "P1",
                "data": {
                    "key": "P1",
                    "itemType": "conferencePaper",
                    "title": "Public VLA Paper",
                    "creators": [{"creatorType": "author", "lastName": "Kim"}],
                    "conferenceName": "CoRL",
                    "date": "2025",
                    "url": "https://arxiv.org/abs/2501.00001",
                    "extra": "Blog: My VLA Summary | https://geonpyo-kim.github.io/blog/vla/",
                    "tags": [{"tag": "VLA"}, {"tag": "read"}, {"tag": "star"}],
                },
            },
            {
                "key": "ATT1",
                "data": {
                    "key": "ATT1",
                    "itemType": "attachment",
                    "parentItem": "P1",
                    "linkMode": "imported_file",
                },
            },
            # 1 commented highlight on Dec 28 KST (2026-12-27T16:00:00Z -> 2026-12-28 01:00 KST)
            {
                "key": "A1",
                "data": {
                    "key": "A1",
                    "itemType": "annotation",
                    "parentItem": "ATT1",
                    "annotationType": "highlight",
                    "annotationText": "TOP SECRET HIGHLIGHT TEXT",
                    "annotationComment": "TOP SECRET MY MEMO",
                    "annotationPageLabel": "3",
                    "dateAdded": "2026-12-27T16:00:00Z",
                    "dateModified": "2026-12-27T16:00:00Z",
                },
            },
            # Plain highlight without comment on Dec 27 KST -> should NOT activate grass (level 0)
            {
                "key": "A2",
                "data": {
                    "key": "A2",
                    "itemType": "annotation",
                    "parentItem": "ATT1",
                    "annotationType": "highlight",
                    "annotationText": "ANOTHER SECRET TEXT",
                    "annotationComment": "",
                    "annotationPageLabel": "4",
                    "dateAdded": "2026-12-27T05:00:00Z",
                    "dateModified": "2026-12-27T05:00:00Z",
                },
            },
            # Private paper (masked mode)
            {
                "key": "P_PRIV",
                "data": {
                    "key": "P_PRIV",
                    "itemType": "preprint",
                    "title": "CONFIDENTIAL PROJECT TITLE",
                    "url": "https://secret.internal/doc",
                    "tags": [{"tag": "private"}, {"tag": "secret-tag"}],
                },
            },
            {
                "key": "ATT_PRIV",
                "data": {
                    "key": "ATT_PRIV",
                    "itemType": "attachment",
                    "parentItem": "P_PRIV",
                },
            },
            {
                "key": "A_PRIV",
                "data": {
                    "key": "A_PRIV",
                    "itemType": "annotation",
                    "parentItem": "ATT_PRIV",
                    "annotationType": "highlight",
                    "annotationText": "CONFIDENTIAL QUOTE",
                    "annotationComment": "CONFIDENTIAL THOUGHT",
                    "annotationPageLabel": "1",
                    "dateAdded": "2026-12-28T05:00:00Z",
                    "dateModified": "2026-12-28T05:00:00Z",
                },
            },
        ]

        now = datetime(2026, 12, 28, 22, 0, tzinfo=timezone(timedelta(hours=9)))
        data, _ = build_public_dataset(raw_items, BASE_CONFIG, {}, now_dt=now)
        dumped = json.dumps(data, ensure_ascii=False)

        # Zero secret leaks!
        for secret in (
            "TOP SECRET HIGHLIGHT TEXT",
            "TOP SECRET MY MEMO",
            "ANOTHER SECRET TEXT",
            "CONFIDENTIAL PROJECT TITLE",
            "CONFIDENTIAL QUOTE",
            "CONFIDENTIAL THOUGHT",
            "secret.internal",
            "secret-tag",
        ):
            self.assertNotIn(secret, dumped)

        # Timezone check: 2026-12-27T16:00:00Z is 2026-12-28 in KST!
        self.assertIn("2026-12-28", data["dailyActivity"])
        day28 = data["dailyActivity"]["2026-12-28"]
        self.assertEqual(day28["notes"], 2)  # 1 public + 1 masked private
        self.assertEqual(day28["level"], 2)  # threshold [1, 2, 4, 7] -> 2 is Level 2

        # Dec 27 had only 1 plain highlight (0 comments) -> level 0
        day27 = data["dailyActivity"]["2026-12-27"]
        self.assertEqual(day27["notes"], 0)
        self.assertEqual(day27["highlights"], 1)
        self.assertEqual(day27["level"], 0)

        # Blog review Extra field linking
        self.assertEqual(len(data["papers"]), 1)  # private paper excluded from public library
        p1 = data["papers"][0]
        self.assertEqual(p1["reviewUrl"], "https://geonpyo-kim.github.io/blog/vla/")
        self.assertEqual(p1["reviewTitle"], "My VLA Summary")
        self.assertTrue(p1["isStarred"])
        self.assertEqual(p1["status"], "finished")

        # Masked entry on day28 keeps title='Private Paper'
        priv_entries = [p for p in day28["papers"] if p["isPrivate"]]
        self.assertEqual(len(priv_entries), 1)
        self.assertEqual(priv_entries[0]["title"], "Private Paper")
        self.assertIsNone(priv_entries[0]["url"])

        # SVG renders cleanly
        svg = render_heatmap_svg(data)
        self.assertIn("<svg", svg)
        self.assertIn("Paper Reading Grass", svg)

    def test_uri_attachment_and_reviews_json_fallback(self) -> None:
        raw_items = [
            {
                "key": "P_URI",
                "data": {
                    "key": "P_URI",
                    "itemType": "preprint",
                    "title": "URI Linked Paper",
                    "url": "https://arxiv.org/abs/2401.11111",
                    "tags": [{"tag": "read"}],
                },
            },
            {
                "key": "ATT_LINK",
                "data": {
                    "key": "ATT_LINK",
                    "itemType": "attachment",
                    "parentItem": "P_URI",
                    "linkMode": "linked_url",
                    "title": "My Portfolio Post",
                    "url": "https://geonpyo-kim.github.io/posts/uri-paper/",
                },
            },
            {
                "key": "P_JSON",
                "data": {
                    "key": "P_JSON",
                    "itemType": "preprint",
                    "title": "JSON Mapped Paper",
                    "url": "https://arxiv.org/abs/2402.22222",
                    "tags": [{"tag": "read"}],
                },
            },
        ]
        reviews = {
            "byArxivId": {
                "2402.22222": {
                    "url": "https://geonpyo-kim.github.io/posts/json-paper/",
                    "title": "JSON Post",
                }
            }
        }
        data, _ = build_public_dataset(raw_items, BASE_CONFIG, reviews)
        by_key = {p["key"]: p for p in data["papers"]}
        self.assertEqual(
            by_key["P_URI"]["reviewUrl"],
            "https://geonpyo-kim.github.io/posts/uri-paper/",
        )
        self.assertEqual(by_key["P_URI"]["reviewTitle"], "My Portfolio Post")
        self.assertEqual(
            by_key["P_JSON"]["reviewUrl"],
            "https://geonpyo-kim.github.io/posts/json-paper/",
        )

    def test_private_exclude_mode_and_edit_history_preservation(self) -> None:
        cfg = json.loads(json.dumps(BASE_CONFIG))
        cfg["zotero"]["privateMode"] = "exclude"
        raw_items = [
            {
                "key": "P_PUB",
                "data": {
                    "key": "P_PUB",
                    "itemType": "journalArticle",
                    "title": "Public Paper",
                    "tags": [{"tag": "Robotics"}],
                },
            },
            {
                "key": "ATT_PUB",
                "data": {
                    "key": "ATT_PUB",
                    "itemType": "attachment",
                    "parentItem": "P_PUB",
                },
            },
            {
                "key": "ANN_EDITED",
                "data": {
                    "key": "ANN_EDITED",
                    "itemType": "annotation",
                    "parentItem": "ATT_PUB",
                    "annotationType": "highlight",
                    "annotationComment": "Updated thought",
                    "dateAdded": "2026-12-20T05:00:00Z",
                    "dateModified": "2026-12-25T05:00:00Z",
                },
            },
            # Child note with HTML content
            {
                "key": "NOTE1",
                "data": {
                    "key": "NOTE1",
                    "itemType": "note",
                    "parentItem": "P_PUB",
                    "note": "<p>PRIVATE CHILD NOTE BODY</p>",
                    "dateAdded": "2026-12-26T05:00:00Z",
                    "dateModified": "2026-12-26T05:00:00Z",
                },
            },
            # Orphan PDF attachment (no parentItem) should be ignored gracefully
            {
                "key": "ORPHAN_PDF",
                "data": {"key": "ORPHAN_PDF", "itemType": "attachment"},
            },
            {
                "key": "ORPHAN_ANN",
                "data": {
                    "key": "ORPHAN_ANN",
                    "itemType": "annotation",
                    "parentItem": "ORPHAN_PDF",
                    "annotationType": "highlight",
                    "annotationComment": "Orphan",
                    "dateAdded": "2026-12-26T05:00:00Z",
                },
            },
            # Private paper should be completely excluded in exclude mode
            {
                "key": "P_PRIV",
                "data": {
                    "key": "P_PRIV",
                    "itemType": "preprint",
                    "title": "Hidden Paper",
                    "tags": [{"tag": "private"}],
                },
            },
            {
                "key": "ATT_PRIV",
                "data": {
                    "key": "ATT_PRIV",
                    "itemType": "attachment",
                    "parentItem": "P_PRIV",
                },
            },
            {
                "key": "ANN_PRIV",
                "data": {
                    "key": "ANN_PRIV",
                    "itemType": "annotation",
                    "parentItem": "ATT_PRIV",
                    "annotationType": "highlight",
                    "annotationComment": "Hidden note",
                    "dateAdded": "2026-12-26T05:00:00Z",
                },
            },
        ]
        # Simulate previously preserved edit on Dec 22 that Zotero dateModified already overwrote
        prev_history = {"2026-12-22": {"P_PUB": 1}}
        now = datetime(2026, 12, 27, 10, 0, tzinfo=timezone(timedelta(hours=9)))
        data, new_hist = build_public_dataset(
            raw_items, cfg, {}, edit_history=prev_history, now_dt=now
        )
        dumped = json.dumps(data, ensure_ascii=False)
        self.assertNotIn("PRIVATE CHILD NOTE BODY", dumped)
        self.assertNotIn("Hidden Paper", dumped)
        self.assertNotIn("Private Paper", dumped)

        # Dec 20 (created), Dec 22 (preserved edit), Dec 25 (latest edit), Dec 26 (child note)
        for day in ("2026-12-20", "2026-12-22", "2026-12-25", "2026-12-26"):
            self.assertIn(day, data["dailyActivity"])
            self.assertEqual(data["dailyActivity"][day]["level"], 1)

        # Streak counts Dec 25 + Dec 26 (yesterday relative to Dec 27 -> streak = 2)
        self.assertEqual(data["summary"]["currentStreak"], 2)
        self.assertEqual(data["summary"]["longestStreak"], 2)
        self.assertIn("2026-12-25", new_hist)
        self.assertIn("2026-12-22", new_hist)


if __name__ == "__main__":
    unittest.main()
