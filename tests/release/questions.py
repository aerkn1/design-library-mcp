"""Requests and independent source anchors for the approved release question set."""

from pathlib import Path

LINEAR = "linear.app"
AIRBNB = "airbnb"
NOTION = "notion"
SPACING = ["spacing", "md"]
SURFACE = {"design": AIRBNB, "components": ["Search Surface"]}
LINEAR_MD = {"design": LINEAR, "paths": [SPACING]}
AIRBNB_MD = {"design": AIRBNB, "paths": [SPACING]}
NAV = "responsive_behavior/collapsing_strategy"
ABSENT = ["spacing", "release_unrecorded"]
# The last column names originals used for a fair full-document byte baseline.
CASES = [
    ("read", "design://catalog", []),
    ("search_designs", {"query": "stripe", "limit": 1}, []),
    ("read", "design://linear.app/sections/responsive_behavior%2Fcollapsing_strategy", [LINEAR]),
    ("get_design", {"design": AIRBNB, "sections": ["responsive_behavior"]}, [AIRBNB]),
    ("get_design", {"design": NOTION, "sections": ["known_gaps"]}, [NOTION]),
    ("read", "design://linear.app/full", [LINEAR]),
    ("get_design_tokens", LINEAR_MD, [LINEAR]),
    ("get_design_tokens", {"design": AIRBNB, "paths": [["rounded", "md"]]}, [AIRBNB]),
    ("get_design_tokens", {"design": LINEAR, "paths": [ABSENT]}, [LINEAR]),
    ("search_designs", {"query": LINEAR}, []),
    ("search_designs", {"query": "navy sticky"}, []),
    ("search_designs", {"query": "near-black canvas", "surface": "marketing"}, []),
    ("search_patterns", {"query": "navigation", "designs": [AIRBNB, LINEAR]}, [AIRBNB, LINEAR]),
    ("search_patterns", {"query": "search overlay", "designs": [AIRBNB]}, [AIRBNB]),
    ("search_patterns", {"query": "forms", "designs": [NOTION, AIRBNB]}, [NOTION, AIRBNB]),
    ("compare_designs", {"designs": [LINEAR, AIRBNB], "dimensions": [{"token": SPACING}]}, [LINEAR, AIRBNB]),
    ("compare_designs", {"designs": [LINEAR, "stripe"], "dimensions": [{"section": "known_gaps"}]}, [LINEAR, "stripe"]),
    (
        "compose_design_context",
        {"references": [{"design": NOTION, "sections": ["typography"]}, LINEAR_MD, SURFACE], "max_tokens": 400},
        [NOTION, LINEAR, AIRBNB],
    ),
    (
        "compose_design_context",
        {"references": [SURFACE, {"design": AIRBNB, "sections": ["components/search_surface"]}, LINEAR_MD, AIRBNB_MD]},
        [AIRBNB, LINEAR],
    ),
    (
        "compare_designs",
        {"designs": [LINEAR, NOTION, AIRBNB], "dimensions": [{"section": "responsive_behavior"}]},
        [LINEAR, NOTION, AIRBNB],
    ),
]


def check_case(n, pages, manifest, report, originals):
    items = [i for page in pages for i in page["items"]]
    gaps = [g for page in pages for g in page["gaps"]]
    ids = [i.get("design") for i in items]
    text = "".join(i.get("text", "") for i in items)

    def source(design):
        return originals[f"design-md/{design}/DESIGN.md"]

    def block(design, first, last):
        return "".join(source(design).splitlines(keepends=True)[first - 1 : last])

    if n == 1:
        assert ids == sorted(Path(p).parent.name for p in manifest["files"])
        assert {i["design"]: i["diagnostics"] for i in items if i["status"] == "partial"} == report["partial"]
        return f"{len(ids)} unique designs, {len(report['partial'])} partial, all manifest entries accounted for."
    if n == 2:
        (hit,) = items
        assert hit["design"] == "stripe" and hit["display_name"] == "Stripi-Inspired-design-analysis"
        assert hit["name_citation"]["lines"] == [3, 3]
        return "Directory ID stripe; display name Stripi-Inspired-design-analysis, line 3."
    if n in (3, 4, 5):
        anchors = {
            3: (LINEAR, 520, 526, "hamburger below 768px"),
            4: (AIRBNB, 518, 538, "| Mobile | < 744px"),
            5: (NOTION, 816, 821, "timings not extracted; recommend 150–200ms ease"),
        }
        design, first, last, anchor = anchors[n]
        assert text == block(design, first, last) and anchor in text
        if n == 5:
            assert any(
                g["kind"] == "source_limitation" and g["citation"]["lines"][0] <= 819 <= g["citation"]["lines"][1]
                for g in gaps
            )
        return f"{design} lines {first}–{last} reconstructed, including “{anchor}”."
    if n == 6:
        assert len(pages) > 1 and text == source(LINEAR)
        return f"All {len(text.encode())} bytes of Linear reconstructed, including frontmatter."
    if n in (7, 8):
        (hit,) = items
        design, path, value, line = (
            (LINEAR, SPACING, "16px", 125) if n == 7 else (AIRBNB, ["rounded", "md"], "14px", 146)
        )
        assert (hit["design"], hit["path"], hit["raw"], hit["unit"], hit["citation"]["lines"]) == (
            design,
            path,
            value,
            "px",
            [line, line],
        )
        return f"{design} {'.'.join(path)} = {value}, line {line}."
    if n == 9:
        assert not items and ABSENT[-1] not in source(LINEAR)
        assert gaps == [dict(kind="missing_evidence", design=LINEAR, path=ABSENT)]
        return "One explicit missing_evidence gap for the requested Linear path."
    if n in (10, 11, 12):
        assert len(set(ids)) == len(ids) <= 5
        if n == 10:
            assert ids[0] == LINEAR and items[0]["matched_field"] == "design_id"
        if n == 11:
            hit = items[ids.index(NOTION)]
            assert hit["matched_field"] == "description" and hit["citation"]["lines"] == [4, 4]
            assert "navy" in hit["text"] and "sticky" in hit["text"]
        if n == 12:
            assert LINEAR in ids
            for hit in items:
                lo, hi = hit["surface_citation"]["lines"]
                assert hit["surface"] == "marketing" and "marketing" in block(hit["design"], lo, hi).lower()
        result = "Ranked designs: " + ", ".join(ids) + "."
        if n == 12:
            result += " Cursor is a relevance miss: its source describes a warm-cream canvas and near-black ink."
        return result
    if n in (13, 14, 15):
        expected = {
            13: [(AIRBNB, "Top Navigation", 472), (LINEAR, "Navigation", 472)],
            14: [(AIRBNB, "Collapsing Strategy", 535)],
            15: [(NOTION, "Inputs & Forms", 664), (AIRBNB, "Forms", 510)],
        }[n]
        assert set(ids) <= {d for d, _, _ in expected}
        for design, heading, line in expected:
            hit = next(
                i
                for i in items
                if i["design"] == design and i["heading_path"][-1] == heading and i["citation"]["lines"] == [line, line]
            )
            if n == 14:
                assert "full-screen search overlay on mobile" in hit["text"]
        return "; ".join(f"{design} {heading}, line {line}" for design, heading, line in expected) + "."
    if n == 16:
        a, b = items[0]["cells"]
        assert [(c["design"], c["column"], c["raw"], c["citation"]["lines"]) for c in (a, b)] == [
            (LINEAR, 0, "16px", [125, 125]),
            (AIRBNB, 1, "12px", [155, 155]),
        ]
        return "Linear 16px at line 125; Airbnb 12px at line 155."
    if n == 17:
        a, b = items[0]["cells"]
        assert a["text"] == block(LINEAR, 542, 548) and b["design"] == "stripe" and b["status"] == "missing_evidence"
        assert {g["kind"] for g in gaps} == {"source_limitation", "missing_evidence"}
        assert "## Known Gaps" not in source("stripe")
        return "Linear’s cited Known Gaps section and a missing section cell for Stripe."
    if n in (18, 19):
        refs = [i["reference"] for i in items]
        assert refs == sorted(refs) and sorted(set(refs)) == ([0, 1, 2] if n == 18 else [0, 2, 3])
        for design, first, last in [(AIRBNB, 464, 469)] + ([(NOTION, 527, 556)] if n == 18 else []):
            assert "".join(i["text"] for i in items if i["design"] == design and "text" in i) == block(
                design, first, last
            )
        assert [(i["design"], i["raw"]) for i in items if "raw" in i] == (
            [(LINEAR, "16px")] if n == 18 else [(LINEAR, "16px"), (AIRBNB, "12px")]
        )
        assert not gaps and all(p["omitted"]["reason"] == "budget" for p in pages[:-1]) and pages[-1]["omitted"] is None
        if n == 18:
            assert len(pages) > 1
            return "Notion typography, Linear spacing and Airbnb Search Surface recovered in caller order."
        return "One Airbnb Search Surface and two separately cited spacing values, 16px and 12px."
    assert n == 20
    cells = [c for row in items for c in row["cells"]]
    assert all(row["dimension"] == {"section": "responsive_behavior"} and row["row"] == 0 for row in items)
    assert [c["column"] for c in cells] == sorted(c["column"] for c in cells)
    for col, (design, first, last, anchor) in enumerate(
        [
            (LINEAR, 502, 531, "hamburger below 768px"),
            (NOTION, 776, 805, "below 1024px collapses to hamburger"),
            (AIRBNB, 518, 538, "full-screen search overlay on mobile"),
        ]
    ):
        selected = [c for c in cells if c["column"] == col]
        assert all(c["design"] == design for c in selected)
        joined = "".join(c["text"] for c in selected)
        assert joined == block(design, first, last) and anchor in joined
    return "All three complete responsive sections reconstructed, preserving each design’s breakpoints and mobile behavior."
