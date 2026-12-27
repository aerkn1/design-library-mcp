"""Render an offline review log and validate a one-to-one match to every wire response."""

import argparse
import json
from html import escape
from pathlib import Path


def pretty(value):
    return "<pre>" + escape(json.dumps(value, indent=2, ensure_ascii=False)) + "</pre>"


def link(url, label):
    return f'<a href="{escape(url, quote=True)}">{escape(label)}</a>'


def render(root):
    traces = root / "questions"
    summary = json.loads((traces / "summary.json").read_bytes())
    raw = (traces / "session.jsonl").read_bytes().splitlines(keepends=True)
    messages = [json.loads(line) for line in raw]
    requests = {m["id"]: m for m in messages if "method" in m and "id" in m}
    replies = {m["id"]: (m, len(line)) for m, line in zip(messages, raw) if "result" in m or "error" in m}
    assert requests.keys() == replies.keys()
    seen = set()
    records = []
    menu = []
    for c in summary["questions"]:
        qid = c["id"]
        case = json.loads((traces / (qid + ".json")).read_bytes())
        menu.append(f"<li>{link('#' + qid, qid + ' · ' + c['question'])}</li>")
        steps = []
        for step in case["steps"]:
            rpc = step["request"]
            key = rpc["id"]
            assert key not in seen and rpc == requests[key]
            seen.add(key)
            reply, raw_size = replies[key]
            blocks = reply["result"].get("contents", reply["result"].get("content"))
            assert json.loads(blocks[0]["text"]) == step["response_content"]
            assert len(blocks[0]["text"].encode()) == step["content_bytes"] and raw_size == step["response_wire_bytes"]
            target = rpc["params"].get("uri", rpc["params"].get("name"))
            citations = [
                link(r["source"], f"{r['path']} · lines {r['lines'][0]}–{r['lines'][1]}") for r in step["sources_cited"]
            ]
            cited = (
                "<ul>" + "".join(f"<li>{a}</li>" for a in citations) + "</ul>"
                if citations
                else "<p>There are no source citations on this page.</p>"
            )
            steps.append(
                f"<section><h3>Page {step['page_number']} · RPC {key}</h3><p><code>{escape(rpc['method'])} → {escape(target)}</code></p>"
                + "<details open><summary>Request</summary>"
                + pretty(rpc)
                + "</details>"
                + "<details><summary>Response · decoded content</summary>"
                + pretty(step["response_content"])
                + "</details>"
                + "<details><summary>Response · full JSON-RPC envelope</summary>"
                + pretty(reply)
                + "</details>"
                + f"<details><summary>Source locations ({len(citations)})</summary>{cited}</details></section>"
            )
        baselines = case["baseline_sources_bytes"]
        if baselines:
            baseline = ", ".join(f"{path} ({size:,} B)" for path, size in baselines.items())
            baseline = (
                "Whole originals used for comparison: "
                + escape(baseline)
                + f". Content reduction: {case['reduction_percent']}%."
            )
        else:
            baseline = "Collection-wide lookup. A whole-document baseline is inapplicable."
        records.append(
            f'<article id="{qid}"><a class="back" href="#questions">All questions ↑</a>'
            + f"<h2>{qid} · {escape(c['question'])}</h2><p><b>Expected</b> {escape(c['expected'])}</p>"
            + f"<p><b>Observed</b> {escape(c['observed'])}</p>"
            + f'<p class="measure">{c["pages"]} pages · {c["content_bytes"]:,} content bytes · '
            + f"{c['response_wire_bytes']:,} response wire bytes · {c['estimated_tokens']:,} estimated tokens · {c['round_trip_ms']} ms</p>"
            + f"<p>{baseline}</p><p>{link('questions/' + qid + '.json', 'Download this question’s JSON record')}</p>"
            + "".join(steps)
            + "</article>"
        )
    discovery = [m for m in messages if m.get("id") not in seen]
    assert {r for r in requests if requests[r]["method"] in ("tools/call", "resources/read")} == seen
    assert [m["method"] for m in discovery if "method" in m] == [
        "initialize",
        "notifications/initialized",
        "tools/list",
        "resources/list",
        "resources/templates/list",
    ]
    report = (
        link("README.md", "Release decision and reproduction commands") + " · " if (root / "README.md").exists() else ""
    )
    body = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Release 09 · Question log</title><style>
:root {{color-scheme:light;color:#242928;background:#f7f8f5;font:16px/1.55 system-ui,sans-serif}}body {{max-width:960px;margin:auto;padding:24px}}
h1,h2,h3 {{line-height:1.22}} h1 {{font-size:clamp(2rem,5vw,3rem)}}h2 {{margin-top:.35em}}a {{color:#15594d}}
article,header,nav {{padding:clamp(16px,4vw,38px);border:1px solid #cbd5cc;border-radius:12px;background:white;margin:20px 0}}
section {{border-top:1px solid #d4dcd6;margin-top:24px}}code,pre {{overflow-wrap:anywhere}}pre {{white-space:pre-wrap;font-size:13px;background:#f1f4f1;padding:14px;border-radius:5px;tab-size:2}}
summary {{cursor:pointer;padding:6px 0;color:#174e42;font-weight:600}} .measure {{font-variant-numeric:tabular-nums;font-weight:600}} .back {{font-size:.9rem}}
li {{margin-bottom:6px}}nav ul {{padding-left:1.2em}}@media print {{body {{max-width:100%}}}}
</style><header><h1>Release 09 question log</h1>
<p>For each of the 20 questions, a Python SDK client sent predefined MCP calls to one offline container. Expand a response to inspect the returned content or its complete protocol envelope. Each page links to the source lines cited by that response.</p>
<p>Image <code>{escape(summary["image"])}</code><br>Source <code>{escape(summary["snapshot"])}</code></p>
<p>{report}{link("questions/session.jsonl", "Exact chronological stdio trace")} · {link("manifest.json", "Packaged source manifest")}</p>
<details><summary>Initialize and discover the six tools and five resource forms</summary>{pretty(discovery)}</details></header>
<nav id="questions"><h2>Questions</h2><ul>{"".join(menu)}</ul></nav>{"".join(records)}
<footer>Source excerpts © 2026 VoltAgent. {link("LICENSE", "MIT license")}</footer></html>"""
    (root / "index.html").write_text(body)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    render(parser.parse_args().root)
