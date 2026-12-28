#!/usr/bin/env python3
"""
Generate realistic demo/sample data by running synthetic Zotero raw items
through the real sync_zotero.py sanitizer pipeline (verifying privacy & schema).
"""

from __future__ import annotations

import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

from generate_svg import render_heatmap_svg
from sync_zotero import build_public_dataset


SAMPLE_PAPERS = [
    {
        "key": "P_RT2",
        "itemType": "conferencePaper",
        "title": "RT-2: Vision-Language-Action Models Transfer Web Knowledge to Robotic Control",
        "creators": [{"creatorType": "author", "firstName": "Anthony", "lastName": "Brohan"}, {"creatorType": "author", "firstName": "Noah", "lastName": "Brown"}, {"creatorType": "author", "firstName": "Justice", "lastName": "Carbajal"}],
        "conferenceName": "CoRL",
        "date": "2023",
        "url": "https://arxiv.org/abs/2307.15818",
        "extra": "Blog: https://geonpyo-kim.github.io/blog/rt-2/",
        "tags": [{"tag": "VLA"}, {"tag": "Robotics"}, {"tag": "read"}, {"tag": "star"}],
    },
    {
        "key": "P_RT1",
        "itemType": "conferencePaper",
        "title": "RT-1: Robotics Transformer for Real-World Control at Scale",
        "creators": [{"creatorType": "author", "firstName": "Anthony", "lastName": "Brohan"}, {"creatorType": "author", "firstName": "Noah", "lastName": "Brown"}, {"creatorType": "author", "firstName": "Justice", "lastName": "Carbajal"}],
        "conferenceName": "RSS",
        "date": "2023",
        "url": "https://arxiv.org/abs/2212.06817",
        "extra": "Blog: https://geonpyo-kim.github.io/blog/rt-1/",
        "tags": [{"tag": "VLA"}, {"tag": "Robotics"}, {"tag": "read"}, {"tag": "star"}],
    },
    {
        "key": "P_VIT",
        "itemType": "conferencePaper",
        "title": "An Image is Worth 16x16 Words: Transformers for Image Recognition at Scale",
        "creators": [{"creatorType": "author", "firstName": "Alexey", "lastName": "Dosovitskiy"}, {"creatorType": "author", "firstName": "Lucas", "lastName": "Beyer"}, {"creatorType": "author", "firstName": "Alexander", "lastName": "Kolesnikov"}],
        "conferenceName": "ICLR",
        "date": "2021",
        "url": "https://arxiv.org/abs/2010.11929",
        "extra": "Blog: https://geonpyo-kim.github.io/blog/vision-transformer/",
        "tags": [{"tag": "Vision"}, {"tag": "Transformer"}, {"tag": "read"}],
    },
    {
        "key": "P_TRFM",
        "itemType": "conferencePaper",
        "title": "Attention Is All You Need",
        "creators": [{"creatorType": "author", "firstName": "Ashish", "lastName": "Vaswani"}, {"creatorType": "author", "firstName": "Noam", "lastName": "Shazeer"}, {"creatorType": "author", "firstName": "Niki", "lastName": "Parmar"}],
        "conferenceName": "NeurIPS",
        "date": "2017",
        "url": "https://arxiv.org/abs/1706.03762",
        "extra": "Blog: https://geonpyo-kim.github.io/blog/transformer-decoder/",
        "tags": [{"tag": "Transformer"}, {"tag": "LLM"}, {"tag": "read"}, {"tag": "star"}],
    },
    {
        "key": "P_OPENVLA",
        "itemType": "conferencePaper",
        "title": "OpenVLA: An Open-Source Vision-Language-Action Model",
        "creators": [{"creatorType": "author", "firstName": "Moo Jin", "lastName": "Kim"}, {"creatorType": "author", "firstName": "Karl", "lastName": "Pertsch"}, {"creatorType": "author", "firstName": "Siddharth", "lastName": "Karamcheti"}],
        "conferenceName": "CoRL",
        "date": "2024",
        "url": "https://arxiv.org/abs/2406.09246",
        "tags": [{"tag": "VLA"}, {"tag": "Robotics"}, {"tag": "read"}, {"tag": "star"}],
    },
    {
        "key": "P_PI0",
        "itemType": "preprint",
        "title": "pi0: A Vision-Language-Action Flow Model for General Robot Control",
        "creators": [{"creatorType": "author", "firstName": "Kevin", "lastName": "Black"}, {"creatorType": "author", "firstName": "Noah", "lastName": "Brown"}, {"creatorType": "author", "firstName": "Danny", "lastName": "Driess"}],
        "repository": "arXiv",
        "date": "2024",
        "url": "https://arxiv.org/abs/2410.24164",
        "tags": [{"tag": "VLA"}, {"tag": "Flow Matching"}, {"tag": "Robotics"}, {"tag": "reading"}, {"tag": "star"}],
    },
    {
        "key": "P_DIFFPOL",
        "itemType": "conferencePaper",
        "title": "Diffusion Policy: Visuomotor Policy Learning via Action Diffusion",
        "creators": [{"creatorType": "author", "firstName": "Cheng", "lastName": "Chi"}, {"creatorType": "author", "firstName": "Siyuan", "lastName": "Feng"}, {"creatorType": "author", "firstName": "Yilun", "lastName": "Du"}],
        "conferenceName": "RSS",
        "date": "2023",
        "url": "https://arxiv.org/abs/2303.04137",
        "tags": [{"tag": "Diffusion"}, {"tag": "Robotics"}, {"tag": "read"}, {"tag": "star"}],
    },
    {
        "key": "P_ACT",
        "itemType": "conferencePaper",
        "title": "Learning Fine-Grained Bimanual Manipulation with Low-Cost Hardware",
        "creators": [{"creatorType": "author", "firstName": "Tony Z.", "lastName": "Zhao"}, {"creatorType": "author", "firstName": "Vikash", "lastName": "Kumar"}, {"creatorType": "author", "firstName": "Sergey", "lastName": "Levine"}],
        "conferenceName": "RSS",
        "date": "2023",
        "url": "https://arxiv.org/abs/2304.13705",
        "tags": [{"tag": "Robotics"}, {"tag": "Imitation Learning"}, {"tag": "read"}],
    },
    {
        "key": "P_OCTO",
        "itemType": "conferencePaper",
        "title": "Octo: An Open-Source Generalist Robot Policy",
        "creators": [{"creatorType": "author", "firstName": "Dibya", "lastName": "Ghosh"}, {"creatorType": "author", "firstName": "Homer", "lastName": "Walke"}, {"creatorType": "author", "firstName": "Karl", "lastName": "Pertsch"}],
        "conferenceName": "RSS",
        "date": "2024",
        "url": "https://arxiv.org/abs/2405.12213",
        "tags": [{"tag": "VLA"}, {"tag": "Robotics"}, {"tag": "read"}],
    },
    {
        "key": "P_SIGLIP",
        "itemType": "conferencePaper",
        "title": "Sigmoid Loss for Language Image Pre-Training",
        "creators": [{"creatorType": "author", "firstName": "Xiaohua", "lastName": "Zhai"}, {"creatorType": "author", "firstName": "Basil", "lastName": "Mustafa"}, {"creatorType": "author", "firstName": "Alexander", "lastName": "Kolesnikov"}],
        "conferenceName": "ICCV",
        "date": "2023",
        "url": "https://arxiv.org/abs/2303.15343",
        "tags": [{"tag": "Vision"}, {"tag": "VLM"}, {"tag": "read"}],
    },
    {
        "key": "P_GR00T",
        "itemType": "preprint",
        "title": "GR00T N1: An Open Foundation Model for Generalist Humanoid Robots",
        "creators": [{"creatorType": "author", "firstName": "NVIDIA", "lastName": "GEAR Team"}],
        "repository": "arXiv",
        "date": "2025",
        "url": "https://arxiv.org/abs/2503.14734",
        "tags": [{"tag": "VLA"}, {"tag": "Humanoid"}, {"tag": "reading"}],
    },
    {
        "key": "P_FAST",
        "itemType": "preprint",
        "title": "FAST: Efficient Action Tokenization for Vision-Language-Action Models",
        "creators": [{"creatorType": "author", "firstName": "Karl", "lastName": "Pertsch"}, {"creatorType": "author", "firstName": "Kyle", "lastName": "Stachowicz"}, {"creatorType": "author", "firstName": "Brian", "lastName": "Ichter"}],
        "repository": "arXiv",
        "date": "2025",
        "url": "https://arxiv.org/abs/2501.09747",
        "tags": [{"tag": "VLA"}, {"tag": "Tokenization"}, {"tag": "reading"}],
    },
    {
        "key": "P_PRIV",
        "itemType": "preprint",
        "title": "SECRET UNPUBLISHED DRAFT IDEA — DO NOT LEAK",
        "creators": [{"creatorType": "author", "firstName": "Secret", "lastName": "Author"}],
        "repository": "Internal",
        "date": "2026",
        "url": "https://internal.example.com/secret",
        "tags": [{"tag": "private"}, {"tag": "secret-topic"}],
    },
]


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    config = json.loads((root / "config.json").read_text(encoding="utf-8"))
    reviews = json.loads((root / "data" / "reviews.json").read_text(encoding="utf-8"))

    rng = random.Random(20261229)
    now = datetime(2026, 12, 29, 1, 15, tzinfo=timezone(timedelta(hours=9)))

    raw_items: list[dict] = []
    for p in SAMPLE_PAPERS:
        raw_items.append({"key": p["key"], "data": p})
        raw_items.append(
            {
                "key": f"PDF_{p['key']}",
                "data": {
                    "key": f"PDF_{p['key']}",
                    "itemType": "attachment",
                    "parentItem": p["key"],
                    "linkMode": "imported_file",
                    "contentType": "application/pdf",
                },
            }
        )

    # Generate realistic reading activity over the past ~340 days
    ann_id = 1
    paper_keys = [p["key"] for p in SAMPLE_PAPERS]
    for offset in range(340, -1, -1):
        day = now - timedelta(days=offset)
        # Keep recent 6-day streak + natural rhythm across the year
        if offset <= 5:
            read_prob = 1.0
        elif day.weekday() in (5, 6):
            read_prob = 0.28
        else:
            read_prob = 0.45

        if rng.random() > read_prob:
            continue

        num_papers = 2 if rng.random() < 0.24 else 1
        # Bias recent days toward newer VLA papers
        pool = paper_keys[-6:] if offset < 30 else paper_keys
        chosen = rng.sample(pool, k=min(num_papers, len(pool)))

        for pk in chosen:
            # 1..8 highlights with comments + 0..6 plain highlights
            n_commented = rng.choices([1, 2, 3, 4, 5, 7, 9], weights=[22, 24, 18, 14, 10, 8, 4])[0]
            n_plain = rng.randint(1, 6)
            for i in range(n_commented):
                ts = (day - timedelta(minutes=rng.randint(5, 180))).astimezone(timezone.utc)
                raw_items.append(
                    {
                        "key": f"ANN_{ann_id}",
                        "data": {
                            "key": f"ANN_{ann_id}",
                            "itemType": "annotation",
                            "parentItem": f"PDF_{pk}",
                            "annotationType": "highlight",
                            "annotationText": "PRIVATE HIGHLIGHT SENTENCE SHOULD NEVER APPEAR",
                            "annotationComment": "PRIVATE MEMO COMMENT SHOULD NEVER APPEAR",
                            "annotationPageLabel": str(rng.randint(1, 14)),
                            "dateAdded": ts.strftime("%Y-%m-%dT%H:%M:%SZ"),
                            "dateModified": ts.strftime("%Y-%m-%dT%H:%M:%SZ"),
                        },
                    }
                )
                ann_id += 1
            for i in range(n_plain):
                ts = (day - timedelta(minutes=rng.randint(5, 180))).astimezone(timezone.utc)
                raw_items.append(
                    {
                        "key": f"ANN_{ann_id}",
                        "data": {
                            "key": f"ANN_{ann_id}",
                            "itemType": "annotation",
                            "parentItem": f"PDF_{pk}",
                            "annotationType": "highlight",
                            "annotationText": "PRIVATE PLAIN HIGHLIGHT SHOULD NEVER APPEAR",
                            "annotationComment": "",
                            "annotationPageLabel": str(rng.randint(1, 14)),
                            "dateAdded": ts.strftime("%Y-%m-%dT%H:%M:%SZ"),
                            "dateModified": ts.strftime("%Y-%m-%dT%H:%M:%SZ"),
                        },
                    }
                )
                ann_id += 1

    public_data, _ = build_public_dataset(
        raw_items=raw_items,
        config=config,
        reviews_cfg=reviews,
        now_dt=now,
    )

    serialized = json.dumps(public_data, ensure_ascii=False, indent=2) + "\n"
    # Privacy sanity assertion!
    assert "SHOULD NEVER APPEAR" not in serialized
    assert "SECRET UNPUBLISHED DRAFT" not in serialized
    assert "secret-topic" not in serialized

    for target in (
        root / "site" / "data" / "sample-data.json",
        root / "site" / "data" / "reading-data.json",
    ):
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(serialized, encoding="utf-8")
        print(f"Wrote {target}")

    svg_path = root / "site" / "heatmap.svg"
    svg_path.write_text(render_heatmap_svg(public_data), encoding="utf-8")
    print(f"Wrote {svg_path}")


if __name__ == "__main__":
    main()
