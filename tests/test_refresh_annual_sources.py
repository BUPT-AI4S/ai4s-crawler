import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import refresh_annual_sources as refresh

ROWS = [{'id': 'a', 'venue': 'x', 'title': 'Ä'}, {'id': 'b', 'venue': 'y'}, {'id': 'c', 'venue': 'x'}]


def compact(rows):
    return '[\n' + ',\n'.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) for r in rows) + '\n]\n'


def indented(rows):
    return json.dumps(rows, ensure_ascii=False, indent=2).replace('\n', '\r\n') + '\r\n'


class RefreshAnnualSourcesTests(unittest.TestCase):
    def check(self, render):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'ai4s.json'
            path.write_bytes(render(ROWS).encode('utf-8'))
            removed = refresh.replace_candidates(path, {'x': [{'id': 'd', 'venue': 'x'}], 'z': [{'id': 'e', 'venue': 'z'}]})
            self.assertEqual(removed, {'x': 2})
            expected = [{'id': 'd', 'venue': 'x'}, {'id': 'b', 'venue': 'y'}, {'id': 'e', 'venue': 'z'}]
            self.assertEqual(path.read_bytes().decode('utf-8'), render(expected))

    def test_compact_layout_is_preserved(self):
        self.check(compact)

    def test_indented_crlf_layout_is_preserved(self):
        self.check(indented)

    def test_unknown_layout_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'ai4s.json'
            path.write_text(json.dumps(ROWS, indent=4), encoding='utf-8')
            with self.assertRaises(AssertionError):
                refresh.load_candidates(path)

    def test_papers_block_swap_streams(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'papers.json'
            path.write_text(json.dumps(ROWS, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
            removed = refresh.replace_papers(path, {'x': [{'id': 'd', 'venue': 'x'}]})
            self.assertEqual(removed, {'x': 2})
            self.assertEqual(json.loads(path.read_text(encoding='utf-8')),
                             [{'id': 'd', 'venue': 'x'}, {'id': 'b', 'venue': 'y'}])


if __name__ == '__main__':
    unittest.main()
