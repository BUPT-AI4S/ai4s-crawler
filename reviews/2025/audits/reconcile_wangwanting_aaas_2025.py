"""Compare AAAS Science 2025 issue DOI lists with the fixed source snapshot."""
import argparse
import json
import re
import subprocess
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
parser = argparse.ArgumentParser()
parser.add_argument("source")
parser.add_argument("official_json", type=Path)
parser.add_argument("journal_slug")
args = parser.parse_args()
assert re.fullmatch(r"j-[a-f0-9]{10}", args.source)
pages = json.loads(args.official_json.read_text())
assert pages and all(f"science.org/toc/{args.journal_slug}/" in x["url"] and
                     "2025" in x["issue_date"] for x in pages)
official = [doi.lower() for page in pages for doi in page["dois"]]
assert len(official) == len(set(official))
local = json.loads(subprocess.check_output(
    ["git", "show", f"HEAD:metadata/{args.source}/2025/papers.json"], cwd=ROOT))
local_dois = {p["id"].lower() for p in local}
assert len(local_dois) == len(local)
snapshot = json.loads((ROOT / "metadata/2025/snapshot.json").read_text())
assert next(x["papers"] for x in snapshot["sources"] if x["source"] == args.source) == len(local)
missing = sorted(set(official) - local_dois)
extra = sorted(local_dois - set(official))
audit = {"source_code": args.source, "year": 2025,
         "snapshot_at": snapshot["captured_at"], "checked_at": str(date.today()),
         "official_total": len(official), "snapshot_total": len(local),
         "issue_counts": [{"title": x["title"], "url": x["url"],
                           "issue_date": x["issue_date"], "dois": x["dois"]} for x in pages],
         "missing_in_snapshot": missing, "extra_in_snapshot": extra}
dest = ROOT / "reviews/2025/audits" / f"{args.source}-2025-official-issues.json"
dest.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n")
feedback_path = ROOT / "reviews/2025/feedback/Blueblue1101.json"
feedback = json.loads(feedback_path.read_text())
record = next(x for x in feedback if x["source_code"] == args.source)
record["evidence_urls"] = sorted(set(record.get("evidence_urls", []) +
                                     [x["url"] for x in pages]))
counts = "+".join(str(len(x["dois"])) for x in pages)
record["coverage_note"] += (f" AAAS 官网 2025 年正式期次 {counts}={len(official)} 篇，"
                            f"与固定快照 {len(local)} 条按 DOI 对账，缺 {len(missing)}、多 {len(extra)}。")
if not missing and not extra:
    record["official_total"] = len(official)
    record["official_scope"] = "AAAS 官网 2025 年正式卷期全部目录论文；与固定快照按 DOI 同口径逐条核对。"
    record["issues"] = [s for s in record["issues"] if "官网同口径年度总量" not in s]
    record["next_actions"] = [s for s in record["next_actions"] if "出版社年度目录" not in s]
else:
    record["issues"].append(f"AAAS 官网 DOI 对账：快照缺 {len(missing)}、多 {len(extra)}，详见 {dest.name}。")
    record["next_actions"].append("逐条处理 AAAS 正式目录与快照 DOI 差异。")
record["checked_at"] = str(date.today())
feedback_path.write_text(json.dumps(feedback, ensure_ascii=False, indent=2) + "\n")
print({key: audit[key] for key in ("source_code", "official_total", "snapshot_total",
                                   "missing_in_snapshot", "extra_in_snapshot")})
