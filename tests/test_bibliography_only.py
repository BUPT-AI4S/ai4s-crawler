import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import aaai_meta
import academic
import abstract_sources
import anthology_meta
import crossref_proceedings
import nature_meta
import openreview_api
from journal_meta import crawl_journal

FAST = patch.dict(os.environ, {'ACADEMIC_BIBLIOGRAPHY_ONLY': '1'})


def work(i, **extra):
    return {'DOI': f'10.1/{i}', 'title': [f'Paper {i}'], 'ISSN': ['2662-1347'],
            'published': {'date-parts': [[2019, 5, 1]]}, **extra}


def page(items, total, cursor=None):
    return {'message': {'items': items, 'next-cursor': cursor, 'total-results': total}}


class BibliographyOnlyTests(unittest.TestCase):
    @FAST
    def test_journals_ask_for_large_compact_pages(self):
        with patch('journal_meta.get_json', return_value=page([work(1)], 1)) as fetch:
            rows = crawl_journal('example', 2019, None, {}, lambda row: None, {'issns': ['2662-1347']},
                                 defer_abstracts=True)
        params = fetch.call_args.kwargs['params']
        self.assertEqual((params['rows'], 'select' in params, len(rows)), (1000, True, 1))

    @FAST
    def test_nature_needs_no_page_from_nature_com(self):
        with patch.object(nature_meta, 'get_json', return_value=page([work(1)], 1)) as fetch, \
                patch.object(nature_meta, 'get_text') as text, patch.object(nature_meta, 'resolve_issn') as resolve:
            rows = nature_meta.crawl_nature('natcancer', 2019, None, {}, lambda row: None)
        text.assert_not_called(); resolve.assert_not_called()
        self.assertEqual((len(rows), rows[0]['screening_status']), (1, 'needs_abstract'))
        self.assertIn('2662-1347', fetch.call_args.args[0])

    @FAST
    def test_no_abstract_lookup_by_doi(self):
        self.assertEqual(abstract_sources.fill_abstracts(['10.1/x'], None), {})

    def test_run_queues_abstracts_for_later_and_a_second_run_fills_them(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def crawl(venue, year, limit, dest, **options):
                folder = dest / venue / str(year); folder.mkdir(parents=True)
                for name in ('papers.json', 'ai4s.json'):
                    (folder / name).write_text('[]')
                return [{'id': '1', 'abstract': None}] if venue == 'iclr' else [{'id': '2', 'abstract': 'x'}]
            argv = ['academic.py', '-v', 'iclr,cvpr', '-y', '2019', '--metadata-only', '--metadata-dir', tmp]
            with patch.dict(os.environ), patch('academic.crawl_metadata_venue', side_effect=crawl) as crawler, \
                    patch('journal_abstract_backfill.complete_abstracts') as fill:
                with patch('sys.argv', argv + ['--bibliography-only']):
                    academic.main()
                fill.assert_not_called()
                states = {r['source']: r['state'] for r in json.loads((root / '2019/run-status.json').read_text())}
                self.assertEqual(states, {'iclr': 'abstract_queued', 'cvpr': 'completed'})
                with patch('sys.argv', argv + ['--skip-completed']):
                    academic.main()
                self.assertEqual(crawler.call_count, 2)
                self.assertIn('iclr', fill.call_args.args[2])


class OldEditionTests(unittest.TestCase):
    def test_iclr_decisions_of_2018_and_2019(self):
        def note(name, kind, field, value):
            return SimpleNamespace(id=name, content={'title': name, 'abstract': 'T'}, details={'directReplies': [
                {'invitation': f'ICLR.cc/x/{kind}', 'content': {field: value}},
                {'invitation': 'ICLR.cc/x/Official_Review', 'content': {'decision': 'Accept'}}]})
        notes = [note('A', 'Meta_Review', 'recommendation', 'Accept (Oral)'),
                 note('B', 'Acceptance_Decision', 'decision', 'Invite to Workshop Track'),
                 note('C', 'Acceptance_Decision', 'decision', 'Accept (Poster)')]
        client = SimpleNamespace(get_all_notes=lambda content=None, invitation=None, details=None:
                                 [] if content else notes)
        with patch.object(openreview_api, 'get_openreview_client', return_value=client):
            papers = openreview_api.fetch_openreview_accepted('ICLR.cc/2019/Conference')
        self.assertEqual([(p.title, p.presentation) for p in papers], [('A', 'oral'), ('C', 'poster')])

    def test_aaai_sections(self):
        self.assertTrue(all(aaai_meta._keep_set(s) for s in ('AAAI:ML', 'AAAI:AISI', 'AAAI:STCOGS')))
        self.assertFalse(any(aaai_meta._keep_set(s) for s in ('AAAI:SA', 'AAAI:EAAIFP', 'AAAI:IAAI-DEP', 'AAAI:DTA')))

    def test_legacy_anthology_paper_links(self):
        html = '<a href="/P18-2000/">front</a><a href="/P18-2001/">a</a><a href="/P18-2001.pdf">pdf</a>'
        self.assertEqual(anthology_meta._paper_urls(html, 'https://aclanthology.org/volumes/P18-2/'),
                         ['https://aclanthology.org/P18-2001/'])

    def test_dblp_details_split_when_the_query_is_too_long(self):
        import requests
        import conference_meta
        response = requests.Response(); response.status_code = 414
        empty = {'results': {'bindings': []}}
        with patch.object(conference_meta, 'get_json',
                          side_effect=[requests.HTTPError(response=response), empty, empty]):
            rows = conference_meta._details([{'pub': {'value': f'https://dblp.org/rec/{i}'}} for i in range(2)])
        self.assertEqual(len(rows), 2)

    def test_ismb_2019_pages(self):
        items = [work(1, issue='14', page='i4-i12'), work(2, issue='14', page='2325-2330')]
        with patch.object(crossref_proceedings, '_pages', return_value=[items]):
            kept = crossref_proceedings._issue_items('1367-4811', ['14'], 2019, 'i')
        self.assertEqual([item['DOI'] for item in kept], ['10.1/1'])


if __name__ == '__main__':
    unittest.main()
