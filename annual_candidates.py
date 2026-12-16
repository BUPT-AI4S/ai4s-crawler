"""Read and write a year's AI4S candidate list in either layout.

A year keeps its candidates in ``metadata/<year>/ai4s.json``. When that file
outgrows GitHub's 100 MB limit (2026 did after the December 2026 gap filling),
the year is split into one file per source: ``metadata/<year>/ai4s/<source>.json``.
The presence of that directory is what makes a year split; the monitor tools in
the website repository read both layouts the same way and refuse a year that
has both.

Shard files keep one compact record per line (LF), the layout
``tools/restore_abstracts.py`` edits line by line.
"""
import json
from pathlib import Path

SINGLE = 'ai4s.json'
SHARDS = 'ai4s'


def is_split(year_dir: Path) -> bool:
    return (Path(year_dir) / SHARDS).is_dir()


def candidate_files(year_dir: Path) -> list[Path]:
    year_dir = Path(year_dir)
    single, shards = year_dir / SINGLE, sorted((year_dir / SHARDS).glob('*.json'))
    if single.exists() and shards:
        raise ValueError(f'{year_dir}: both {SINGLE} and {SHARDS}/*.json exist; keep one layout')
    return [single] if single.exists() else shards


def load(year_dir: Path) -> list[dict]:
    rows = []
    for path in candidate_files(year_dir):
        data = json.loads(path.read_text(encoding='utf-8-sig'))
        if not isinstance(data, list):
            raise ValueError(f'{path}: candidate file is not a list')
        rows.extend(data)
    return rows


def render_compact(rows: list[dict]) -> str:
    if not rows:
        return '[]\n'
    return '[\n' + ',\n'.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) for r in rows) + '\n]\n'


def shard_path(year_dir: Path, venue: str) -> Path:
    if not venue or '/' in venue or '\\' in venue or venue.startswith('.'):
        raise ValueError(f'unusable source code for a shard file name: {venue!r}')
    return Path(year_dir) / SHARDS / f'{venue}.json'


def digest(year_dir: Path) -> dict:
    """Fingerprint of a split year's candidates for snapshot.json annual_files['ai4s/']."""
    import hashlib
    total, files, records = hashlib.sha256(), 0, 0
    for path in sorted((Path(year_dir) / SHARDS).glob('*.json')):
        data = path.read_bytes()
        total.update(path.name.encode() + b'\0' + hashlib.sha256(data).hexdigest().encode() + b'\n')
        files += 1
        records += len(json.loads(data))
    return {'layout': 'per_source', 'files': files, 'records': records,
            'sha256': total.hexdigest(),
            'sha256_scope': 'sha256 of "<file name>\\0<file sha256>\\n" lines, files sorted by name'}


def write_shards(year_dir: Path, blocks: dict[str, list[dict]]) -> None:
    """Write the given sources' shards; a source with no candidates loses its file."""
    for venue, rows in blocks.items():
        path = shard_path(year_dir, venue)
        if not rows:
            path.unlink(missing_ok=True)
            continue
        if any(r.get('venue') != venue for r in rows):
            raise ValueError(f'{path}: every record must have venue {venue!r}')
        path.parent.mkdir(parents=True, exist_ok=True)
        text = render_compact(rows)
        if not path.exists() or path.read_text(encoding='utf-8') != text:
            with path.open('w', encoding='utf-8', newline='\n') as handle:
                handle.write(text)


def group(rows: list[dict]) -> dict[str, list[dict]]:
    blocks: dict[str, list[dict]] = {}
    for row in rows:
        blocks.setdefault(row.get('venue'), []).append(row)
    return blocks


def write_all(year_dir: Path, rows: list[dict]) -> None:
    """Replace a split year's whole candidate list (sources missing from rows are removed)."""
    blocks = group(rows)
    for path in candidate_files(year_dir):
        blocks.setdefault(path.stem, [])
    write_shards(year_dir, blocks)


def split(year_dir: Path) -> dict[str, int]:
    """Turn metadata/<year>/ai4s.json into per-source files, keeping each source's record order."""
    year_dir = Path(year_dir)
    rows = load(year_dir)
    blocks = group(rows)
    write_shards(year_dir, blocks)
    (year_dir / SINGLE).unlink()
    assert sum(len(v) for v in group(load(year_dir)).values()) == len(rows)
    return {venue: len(items) for venue, items in blocks.items()}


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description='Split a year\'s AI4S candidates into per-source files.')
    parser.add_argument('year_dir', type=Path, help='e.g. metadata/2026')
    counts = split(parser.parse_args().year_dir)
    print(f'{len(counts)} sources, {sum(counts.values())} candidates')
