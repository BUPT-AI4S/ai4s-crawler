import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import fast_abstracts as fa

LONG = 'This abstract is long enough to be kept. ' * 8


class FastAbstractTests(unittest.TestCase):
    def test_openaire_batch_matches_by_doi(self):
        data = {'results': [{'pids': [{'scheme': 'arXiv', 'value': '1'}, {'scheme': 'doi', 'value': '10.1/A'}],
                             'descriptions': ['short', LONG]}, {'pids': [{'scheme': 'doi', 'value': '10.1/z'}],
                                                                'descriptions': [LONG]}]}
        with patch.object(fa, 'get_json', return_value=data) as fetch:
            self.assertEqual(list(fa.openaire_batch(['10.1/a', '10.1/b'])), ['10.1/a'])
        self.assertEqual(fetch.call_args.kwargs['params']['pid'], '10.1/a,10.1/b')

    def test_worker_resumes_and_its_hits_are_imported(self):
        import abstract_worker as worker
        with tempfile.TemporaryDirectory() as tmp:
            source, target = Path(tmp) / 'dois.txt', Path(tmp) / 'out.jsonl'
            source.write_text('10.1/a\n10.1/b\n10.1/c\nEND\n')
            target.write_text('{"doi": "10.1/c"}\n')
            with patch.object(worker, 'lookup', return_value={'10.1/a': LONG}) as lookup:
                worker.main(str(source), str(target))
            lookup.assert_called_once_with(['10.1/a', '10.1/b'])
            cache = Path(tmp) / 'cache.sqlite3'
            with target.open(encoding='utf-8') as stream:
                self.assertEqual(fa.import_hits(cache, stream), 1)
            self.assertEqual(list(fa.cached_abstracts(cache, ['10.1/a', '10.1/b'])), ['10.1/a'])

    def test_many_sources_are_written_by_several_processes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); names = [f's{i}' for i in range(9)]
            for name in names:
                fa.dump_records(root / name / '2020/papers.json', [
                    {'id': name, 'doi': f'10.1/{name}', 'venue': name, 'year': 2020, 'title': 'Paper'}])
            fa.apply(root, 2020, {f'10.1/{name}': ('text', 'openaire.eu') for name in names},
                     {name: {f'10.1/{name}'} for name in names})
            self.assertEqual({fa.load_records(root / name / '2020/papers.json')[0]['abstract'] for name in names}, {'text'})
            self.assertTrue(all((root / name / '2020/ai4s.json').exists() for name in names))

    def test_failing_service_leaves_papers_to_the_others(self):
        pool = fa.Pool(['a', 'b', 'c'])
        def broken(batch):
            raise RuntimeError('503')
        with patch.object(fa.time, 'sleep'):
            fa.ask(pool, 'bad', ['a', 'b', 'c'], 2, broken, retries=2)
        fa.ask(pool, 'good', ['a', 'b', 'c'], 2, lambda batch: {doi: doi * 3 for doi in batch})
        self.assertEqual(pool.hits, {'good': 3})
        self.assertEqual(pool.take('late', ['a', 'b', 'c'], 5), [])

    def test_year_is_filled_and_states_are_settled(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def row(i, **extra):
                return {'id': f'10.1/{i}', 'doi': f'10.1/{i}', 'venue': 'aa', 'year': 2020, 'title': f'Paper {i}', **extra}
            fa.dump_records(root / 'aa/2020/papers.json', [row(1), row(2), row(3, abstract='kept'), row(4)])
            fa.dump_records(root / 'aa/2020/ai4s.json', [])
            fa.dump_records(root / '2020/run-status.json', [{'source': 'aa', 'state': 'abstract_queued'},
                                                            {'source': 'bb', 'state': 'retryable'}])
            with patch.object(fa, '_parallel_openalex', side_effect=lambda dois, on_batch: on_batch({'10.1/1': 'one'})), \
                    patch.object(fa, 'openaire_batch', return_value={'10.1/2': 'two'}), \
                    patch.object(fa, 'europe_pmc_batch', return_value={}), \
                    patch.object(fa, 'semantic_scholar_batch', return_value={}):
                fa.run(root, 2020, ['aa', 'bb'], {'aa': 'Paper Journal'}, 2)
            rows = json.loads((root / 'aa/2020/papers.json').read_text(encoding='utf-8'))
            self.assertEqual([r.get('abstract') for r in rows], ['one', 'two', 'kept', None])
            self.assertEqual(rows[1]['source'], 'metadata+openaire.eu')
            self.assertEqual({r['source']: r['state'] for r in fa.load_records(root / '2020/run-status.json')},
                             {'aa': 'completed', 'bb': 'retryable'})
            self.assertEqual(fa.cached_abstracts(root / 'journal-abstract-cache.sqlite3', ['10.1/2']),
                             {'10.1/2': ('two', 'openaire.eu')})


if __name__ == '__main__':
    unittest.main()
