"""Compare a Springer Nature 2025 volume issue with the fixed DOI snapshot."""
import argparse
import json
import re
import subprocess
from datetime import date
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[3]
parser = argparse.ArgumentParser()
parser.add_argument("source")
parser.add_argument("journal")
parser.add_argument("volume", type=int)
parser.add_argument("issue", type=int)
args = parser.parse_args()
assert re.fullmatch(r"j-[a-f0-9]{10}", args.source)

url = f"https://link.springer.com/journal/{args.journal}/volumes-and-issues/{args.volume}-{args.issue}"
session = requests.Session()
pages = []
for page in range(1, 25):
    response = session.get(url, params={"page": page}, timeout=45)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    title = soup.title.get_text(" ", strip=True)
    assert f"Volume {args.volume}, Issue {args.issue}" in title, title
    count = re.search(r"(\d+) articles in this issue", soup.get_text(" ", strip=True))
    assert count, title
    listed = int(count.group(1))
    dois = [a["href"].split("/article/", 1)[1].lower()
            for a in soup.select('a[href*="/article/10."]')]
    assert len(dois) == len(set(dois)), (page, len(dois))
    assert dois, (page, title)
    pages.append({"url": response.url, "page": page, "dois": dois})
    if len(dois) < 50:
        break
else:
    raise AssertionError("Pagination exceeded 24 pages")
official = [doi for part in pages for doi in part["dois"]]
assert len(official) == listed == len(set(official)), (listed, len(official))
local = json.loads(subprocess.check_output(
    ["git", "show", f"HEAD:metadata/{args.source}/2025/papers.json"], cwd=ROOT))
local_dois = [p["id"].lower() for p in local]
assert len(local_dois) == len(set(local_dois))
snapshot = json.loads((ROOT / "metadata/2025/snapshot.json").read_text())
assert next(x["papers"] for x in snapshot["sources"] if x["source"] == args.source) == len(local)
missing = sorted(set(official) - set(local_dois))
extra = sorted(set(local_dois) - set(official))
audit = {"source_code": args.source, "year": 2025,
         "snapshot_at": snapshot["captured_at"], "checked_at": str(date.today()),
         "official_total": listed, "snapshot_total": len(local),
         "official_issue_url": url, "official_pages": pages,
         "missing_in_snapshot": missing, "extra_in_snapshot": extra}
dest = ROOT / "reviews/2025/audits" / f"{args.source}-2025-official-issues.json"
dest.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n")
feedback_path = ROOT / "reviews/2025/feedback/Blueblue1101.json"
feedback = json.loads(feedback_path.read_text())
record = next(x for x in feedback if x["source_code"] == args.source)
record["evidence_urls"] = sorted(set(record.get("evidence_urls", []) + [url]))
record["coverage_note"] += (f" Springer Nature 2025 年第 {args.volume} 卷第 {args.issue} 期，"
                            f"官网 {listed} 篇（目录 {len(pages)} 页）；与固定快照 {len(local)} 条按 DOI 逐项比对，"
                            f"缺 {len(missing)}、多 {len(extra)}。")
if not missing and not extra:
    record["official_total"] = listed
    record["official_scope"] = "Springer Nature 2025 年正式卷期全部文献类型；与固定快照按 DOI 同口径逐条核对。"
    record["issues"] = [s for s in record["issues"] if "官网同口径年度总量" not in s]
    record["next_actions"] = [s for s in record["next_actions"] if "出版社年度目录" not in s]
else:
    record["issues"].append(f"官网 DOI 对账：快照缺 {len(missing)}、额外 {len(extra)}，详见 {dest.name}。")
    record["next_actions"].append("逐项核对正式卷年与在线发表年的差异后处理 DOI 缺额。")
record["checked_at"] = str(date.today())
feedback_path.write_text(json.dumps(feedback, ensure_ascii=False, indent=2) + "\n")
print({key: audit[key] for key in ("source_code", "official_total", "snapshot_total",
                                   "missing_in_snapshot", "extra_in_snapshot")})
