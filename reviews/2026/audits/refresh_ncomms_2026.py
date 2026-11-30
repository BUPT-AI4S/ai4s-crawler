"""Refresh Nature Communications 2026 without touching other owners' sources."""

import hashlib
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from ai4s_filter import select_ai4s
from nature_meta import crawl_nature


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def key(item):
    return (item["venue"], item["year"], item["id"].lower())


def digest(path):
    sha = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            sha.update(chunk)
    return {"sha256": sha.hexdigest(), "bytes": path.stat().st_size}


def main():
    source_path = ROOT / "metadata/ncomms/2026/papers.json"
    candidates_path = ROOT / "metadata/ncomms/2026/ai4s.json"
    annual_path = ROOT / "metadata/2026/papers.json"
    annual_candidates_path = ROOT / "metadata/2026/ai4s.json"
    snapshot_path = ROOT / "metadata/2026/snapshot.json"
    feedback_path = ROOT / "reviews/2026/feedback/Blueblue1101.json"
    old = read(source_path)
    candidates = read(candidates_path)
    annual = read(annual_path)
    annual_candidates = read(annual_candidates_path)
    snapshot = read(snapshot_path)
    feedback = read(feedback_path)
    if len(old) != 11203 or len(annual) < 300000 or len(annual_candidates) < 30000:
        raise RuntimeError("Source baseline or complete annual LFS bibliography is missing")
    old_keys = {key(p) for p in old}
    if len(old_keys) != len(old):
        raise RuntimeError("Duplicate source identities in baseline")
    source_entry = next(s for s in snapshot["sources"] if s["source"] == "ncomms")
    if source_entry["papers"] != len(old):
        raise RuntimeError("Snapshot source baseline differs from source bibliography")
    source_in_annual = {key(p) for p in annual if p.get("venue") == "ncomms" and p.get("year") == 2026}
    if source_in_annual != old_keys:
        raise RuntimeError("Annual LFS bibliography differs from source baseline")

    current = crawl_nature("ncomms", 2026, None, {p["id"]: p for p in old}, lambda p: None)
    found = {key(p): p for p in current}
    if len(found) != len(current):
        raise RuntimeError("Crossref returned duplicate source identities")
    if not old_keys.issubset(found):
        raise RuntimeError(f"Crossref no longer lists {len(old_keys - found.keys())} baseline DOIs")
    new = [p for p in current if key(p) not in old_keys]
    if not new:
        print("No newly registered Nature Communications 2026 records")
        return

    updated = old + new
    new_candidates = select_ai4s(new)
    candidate_keys = {key(p) for p in candidates}
    candidate_additions = [p for p in new_candidates if key(p) not in candidate_keys]
    # Preserve already reviewed records and explicitly supplemented candidate decisions.
    annual.extend(new)
    annual_candidate_keys = {key(p) for p in annual_candidates}
    missing_annual_candidates = [p for p in candidates + candidate_additions if key(p) not in annual_candidate_keys]
    annual_candidates.extend(missing_annual_candidates)
    source_entry["papers"] = len(updated)
    old_with = source_entry["with_abstract"]
    source_entry["with_abstract"] = sum(bool(p.get("abstract")) for p in updated)
    source_entry["ai4s"] = len(candidates) + len(candidate_additions)
    snapshot["totals"]["papers"] += len(new)
    snapshot["totals"]["with_abstract"] += source_entry["with_abstract"] - old_with
    snapshot["totals"]["ai4s"] += len(missing_annual_candidates)
    today = date.today().isoformat()
    snapshot["wangwanting_ncomms_2026_refresh"] = {
        "base_snapshot_at": snapshot["captured_at"],
        "checked_at": today,
        "source_before": len(old),
        "source_after": len(updated),
        "new_candidates": len(candidate_additions),
        "annual_candidates_added": len(missing_annual_candidates),
        "method": "Crossref 2026 online publication year and publisher Nature article pages; baseline identities retained",
    }
    entry = next(r for r in feedback if r["year"] == 2026 and r["source_code"] == "ncomms")
    entry["candidate_total"] = len(candidates) + len(candidate_additions)
    entry["candidate_missing_abstract"] = sum(not p.get("abstract") for p in candidates + candidate_additions)
    entry["snapshot_papers"] = len(updated)
    entry["coverage_note"] += f" {today} 按 Crossref 2026 在线发表年份续采，逐源及年度题录各新增 {len(new)} 条；新候选 {len(candidate_additions)} 条，待逐篇审核。"
    entry["checked_at"] = today

    write(source_path, updated)
    write(candidates_path, candidates + candidate_additions)
    write(annual_path, annual)
    write(annual_candidates_path, annual_candidates)
    snapshot["annual_files"]["papers.json"] = digest(annual_path)
    snapshot["annual_files"]["ai4s.json"] = digest(annual_candidates_path)
    write(snapshot_path, snapshot)
    write(feedback_path, feedback)
    print(json.dumps({"new_source": len(new), "new_candidates": len(candidate_additions), "source_total": len(updated)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
