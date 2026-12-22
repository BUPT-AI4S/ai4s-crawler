import json
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import publish_annual
from paper_record import dump_records


class PublishAnnualTests(unittest.TestCase):
    def test_snapshot_totals_and_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp); root = base / 'metadata'
            row = {'id': '1', 'venue': 'aa', 'year': 2023, 'abstract': 'x'}
            dump_records(root / 'aa/2023/papers.json', [row, {'id': '2', 'venue': 'aa', 'year': 2023}])
            dump_records(root / 'aa/2023/ai4s.json', [row])
            for name in ('papers.json', 'ai4s.json'):
                dump_records(root / 'bb/2023' / name, [])
            dump_records(root / '2023/run-status.json', [{'source': 'aa', 'state': 'completed'},
                                                         {'source': 'bb', 'state': 'not_held'}])
            (base / 'm.json').write_text('{"sources": ["bb", "aa"]}')
            argv = ['publish_annual.py', str(root), '--year', '2023', '--manifest', str(base / 'm.json'),
                    '--archive', str(base / 'o.tar.gz'), '--vocabulary-commit', 'abc1234']
            with patch('sys.argv', argv):
                publish_annual.main()
                with self.assertRaises(SystemExit):  # captured_at is fixed once written
                    publish_annual.main()
            snapshot = json.loads((root / '2023/snapshot.json').read_text(encoding='utf-8'))
            self.assertEqual(snapshot['totals'], {'papers': 2, 'with_abstract': 1, 'ai4s': 1})
            self.assertEqual(snapshot['vocabulary_commit'], 'abc1234')
            self.assertEqual(snapshot['vocabulary_sha256'], publish_annual.fingerprint(publish_annual._VOCABULARY)['sha256'])
            self.assertEqual(len(json.loads((root / '2023/papers.json').read_text(encoding='utf-8'))), 2)
            with tarfile.open(base / 'o.tar.gz') as bundle:
                self.assertNotIn('metadata/2023/papers.json', bundle.getnames())
                self.assertEqual(len(bundle.getnames()), 6)


if __name__ == '__main__':
    unittest.main()
