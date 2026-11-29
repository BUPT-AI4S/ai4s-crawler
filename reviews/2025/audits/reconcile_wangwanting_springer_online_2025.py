"""Audit 2025 online publication against adjacent Springer Nature volumes."""
import argparse
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[3]
parser = argparse.ArgumentParser()
parser.add_argument("source")
parser.add_argument("journal")
parser.add_argument("volumes", nargs=2, type=int)
parser.add_argument("--issues", type=int, default=12)
parser.add_argument("--cached", type=Path, help="Previously fetched and validated issue pages")
args = parser.parse_args()
assert re.fullmatch(r"j-[a-f0-9]{10}", args.source)
assert args.volumes[1] == args.volumes[0] + 1 and args.issues > 0


def fetch(item):
    volume, issue = item
    url = f"https://link.springer.com/journal/{args.journal}/volumes-and-issues/{volume}-{issue}"
    pages, articles = [], []
    for page in range(1, 25):
        response = requests.get(url, params={"page": page}, timeout=45)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        title = soup.title.get_text(" ", strip=True)
        assert f"Volume {volume}, Issue {issue}" in title, title
        count = re.search(r"(\d+) articles in this issue", soup.get_text(" ", strip=True))
        assert count, title
        entries = []
        for card in soup.select("article.app-card-open"):
            link = card.select_one('a[href*="/article/10."]')
            published = re.search(r"\d{2} \w+ (\d{4})", card.get_text(" ", strip=True))
            if link:
                assert published, (url, link["href"])
                entries.append({"doi": link["href"].split("/article/", 1)[1].lower(),
                                "published_year": int(published.group(1))})
        assert entries and len(entries) == len({x["doi"] for x in entries}), (url, page)
        pages.append({"url": response.url, "articles": entries})
        articles.extend(entries)
        if len(entries) < 50:
            break
    else:
        raise AssertionError("Issue pagination exceeded 24 pages")
    assert len(articles) == int(count.group(1)), (url, len(articles), count.group(1))
    return {"volume": volume, "issue": issue, "url": url,
            "total": len(articles), "pages": pages}


if args.cached:
    issues = json.loads(args.cached.read_text())
else:
    with ThreadPoolExecutor(max_workers=4) as pool:
        issues = list(pool.map(fetch, [(v, i) for v in args.volumes
                                       for i in range(1, args.issues + 1)]))
assert {(x["volume"], x["issue"]) for x in issues} == {
    (v, i) for v in args.volumes for i in range(1, args.issues + 1)}
all_articles = [article for issue in issues for page in issue["pages"]
                for article in page["articles"]]
assert sum(x["total"] for x in issues) == len(all_articles)
assert len({a["doi"] for a in all_articles}) == len(all_articles)
official = {a["doi"] for a in all_articles if a["published_year"] == 2025}
local = json.loads(subprocess.check_output(
    ["git", "show", f"HEAD:metadata/{args.source}/2025/papers.json"], cwd=ROOT))
local_dois = {p["id"].lower() for p in local}
assert len(local_dois) == len(local)
snapshot = json.loads((ROOT / "metadata/2025/snapshot.json").read_text())
assert next(x["papers"] for x in snapshot["sources"] if x["source"] == args.source) == len(local)
missing = sorted(official - local_dois)
extra = sorted(local_dois - official)
audit = {"source_code": args.source, "year": 2025,
         "snapshot_at": snapshot["captured_at"], "checked_at": str(date.today()),
         "official_total": len(official), "snapshot_total": len(local),
         "scope": "Publisher article-card online publication year 2025 across adjacent formal volumes",
         "volume_counts": [{"volume": v,
                            "formal_volume_total": sum(x["total"] for x in issues if x["volume"] == v),
                            "online_2025": sum(a["published_year"] == 2025 for x in issues
                                               if x["volume"] == v for p in x["pages"]
                                               for a in p["articles"])} for v in args.volumes],
         "issue_counts": [{"volume": x["volume"], "issue": x["issue"], "url": x["url"],
                           "total": x["total"],
                           "online_2025_dois": [a["doi"] for p in x["pages"]
                                                for a in p["articles"] if a["published_year"] == 2025]}
                          for x in issues],
         "missing_in_snapshot": missing, "extra_in_snapshot": extra}
dest = ROOT / "reviews/2025/audits" / f"{args.source}-2025-official-issues.json"
dest.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n")
feedback_path = ROOT / "reviews/2025/feedback/Blueblue1101.json"
feedback = json.loads(feedback_path.read_text())
record = next(x for x in feedback if x["source_code"] == args.source)
record["evidence_urls"] = sorted(set(record.get("evidence_urls", []) +
                                     [x["url"] for x in issues]))
counts = audit["volume_counts"]
record["coverage_note"] += (f" Springer Nature 正式卷 {counts[0]['volume']} 共 {counts[0]['formal_volume_total']} 篇，"
                            f"其中 {counts[0]['online_2025']} 篇在 2025 年在线发表；"
                            f"正式卷 {counts[1]['volume']} 中另有 {counts[1]['online_2025']} 篇于 2025 年上线。"
                            f"按官网在线日期逐条汇总 {len(official)} 篇，快照 {len(local)} 条，"
                            f"缺 {len(missing)}、多 {len(extra)}。")
if not missing and not extra:
    record["official_total"] = len(official)
    record["official_scope"] = "Springer Nature 官网文章页在线发表年为 2025；跨相邻正式卷按 DOI 同口径逐条核对。"
    record["issues"] = [s for s in record["issues"] if "官网同口径年度总量" not in s]
    record["next_actions"] = [s for s in record["next_actions"] if "出版社年度目录" not in s]
else:
    record["issues"].append(f"官网在线年 DOI 对账：快照缺 {len(missing)}、多 {len(extra)}，详见 {dest.name}。")
    record["next_actions"].append("逐条处理官网在线年与固定快照 DOI 差异。")
record["checked_at"] = str(date.today())
feedback_path.write_text(json.dumps(feedback, ensure_ascii=False, indent=2) + "\n")
print({key: audit[key] for key in ("source_code", "official_total", "snapshot_total",
                                   "missing_in_snapshot", "extra_in_snapshot")})
