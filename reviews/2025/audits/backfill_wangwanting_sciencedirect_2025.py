"""Backfill 93 publisher-page abstracts for Wang Wanting's 2025 candidates.

The audit JSON was transcribed from the official ScienceDirect article pages;
each row retains the publisher PII, DOI and title for independent checks.
"""

import difflib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
EVIDENCE = Path(__file__).with_name('wangwanting-sciencedirect-2025-abstracts.json')
ROWS = json.loads(EVIDENCE.read_text())
assert len(ROWS) == 93 and len({x['pii'] for x in ROWS}) == 93

def norm(s):
    return re.sub(r'[^a-z0-9]', '', s.lower())

by_doi = {}
for x in ROWS:
    assert x['requested'] == x['pii'] and x['doi'] and x['title']
    abstract = re.sub(r'^(?:Abstract|Summary)\n', '', x['abstract']).strip()
    assert len(abstract) > 350 and not abstract.startswith('•'), x['pii']
    by_doi[x['doi'].lower()] = (x, abstract)
assert len(by_doi) == 93

for rel in ['metadata/2025/ai4s.json', 'reviews/2025/Blueblue1101.json']:
    path = ROOT / rel
    rows = json.loads(path.read_text())
    seen = set()
    for p in rows:
        key = (p.get('doi') or p['id']).lower()
        if key not in by_doi:
            continue
        x, abstract = by_doi[key]
        assert p['year'] == 2025 and re.search(r'/pii/(S[0-9X]+)', p['publisher_url']).group(1) == x['pii']
        assert difflib.SequenceMatcher(None, norm(p['title']), norm(x['title'])).ratio() >= .9
        assert not p.get('abstract') or p['abstract'] == abstract
        p['abstract'] = abstract
        if p.get('screening_status') == 'needs_abstract':
            p['screening_status'] = 'ready'
        seen.add(key)
    assert seen == set(by_doi), (rel, len(seen), set(by_doi) - seen)
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + '\n')
    print(rel, len(seen))
