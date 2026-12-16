import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import annual_candidates as ac
import refresh_annual_sources as refresh

ROWS = [{'id': 'a', 'venue': 'x'}, {'id': 'b', 'venue': 'y'}, {'id': 'c', 'venue': 'x'}]


class AnnualCandidatesTests(unittest.TestCase):
    def year(self, tmp):
        year = Path(tmp) / '2026'
        year.mkdir()
        (year / 'ai4s.json').write_text(ac.render_compact(ROWS), encoding='utf-8', newline='\n')
        return year

    def test_split_keeps_every_record_and_order_per_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            year = self.year(tmp)
            self.assertEqual(ac.split(year), {'x': 2, 'y': 1})
            self.assertFalse((year / 'ai4s.json').exists())
            self.assertTrue(ac.is_split(year))
            self.assertEqual(json.loads((year / 'ai4s/x.json').read_text(encoding='utf-8')), [ROWS[0], ROWS[2]])
            self.assertEqual((year / 'ai4s/x.json').read_bytes(),
                             b'[\n{"id":"a","venue":"x"},\n{"id":"c","venue":"x"}\n]\n')
            self.assertEqual(sorted(r['id'] for r in ac.load(year)), ['a', 'b', 'c'])

    def test_both_layouts_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            year = self.year(tmp)
            (year / 'ai4s').mkdir()
            (year / 'ai4s/x.json').write_text('[]\n', encoding='utf-8')
            with self.assertRaises(ValueError):
                ac.load(year)

    def test_write_all_drops_sources_without_candidates(self):
        with tempfile.TemporaryDirectory() as tmp:
            year = self.year(tmp)
            ac.split(year)
            ac.write_all(year, [ROWS[1]])
            self.assertEqual(sorted(p.name for p in (year / 'ai4s').iterdir()), ['y.json'])

    def test_shard_rejects_foreign_records_and_bad_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                ac.write_shards(Path(tmp), {'x': [{'id': 'b', 'venue': 'y'}]})
            with self.assertRaises(ValueError):
                ac.shard_path(Path(tmp), '../x')

    def test_refresh_replaces_only_the_named_shards(self):
        with tempfile.TemporaryDirectory() as tmp:
            year = self.year(tmp)
            ac.split(year)
            before = (year / 'ai4s/y.json').read_bytes()
            removed = refresh.replace_candidates(year / 'ai4s.json', {'x': [{'id': 'd', 'venue': 'x'}],
                                                                    'z': [{'id': 'e', 'venue': 'z'}]})
            self.assertEqual(removed, {'x': 2})
            self.assertEqual((year / 'ai4s/y.json').read_bytes(), before)
            self.assertEqual(sorted(r['id'] for r in ac.load(year)), ['b', 'd', 'e'])
            self.assertFalse((year / 'ai4s.json').exists())


if __name__ == '__main__':
    unittest.main()
