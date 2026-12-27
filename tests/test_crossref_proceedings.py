import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import crossref_proceedings as cp
from thecvf import THECVF_VENUES


def item(doi, title, abstract=None, container='Proc X', kind='proceedings-article', issue=None):
    return {'DOI': doi, 'title': [title], 'type': kind, 'container-title': [container], 'issue': issue,
            'author': [{'given': 'Ada', 'family': 'Lovelace'}, {'name': 'Team Z'}],
            'published': {'date-parts': [[2026, 3, 5]]}, 'page': '1-9', 'abstract': abstract}


class CrossrefProceedingsTests(unittest.TestCase):
    def test_records_match_dblp_shape_and_fill_abstracts(self):
        items = [item('10.1/A', 'Protein <i>design</i> with diffusion', '<jats:p>Abstract: We design.</jats:p>'),
                 item('10.1/B', 'Graph retrieval'),
                 item('10.1/B', 'Graph retrieval'),
                 item('10.1/C', 'Front matter', kind='other')]
        seen = []
        with patch.object(cp, 'spec_for', return_value={'container_titles': ['Proc X']}), \
                patch.object(cp, '_container_items', return_value=items), \
                patch.object(cp, 'fill_abstracts', return_value={'10.1/b': ('Retrieval text.', 'openalex.org')}) as fill, \
                patch('conference_meta.publisher_abstract', return_value=None):
            rows = cp.crawl_crossref_proceedings('cikm', 2026, None, {}, seen.append)
        self.assertEqual([r['id'] for r in rows], ['10.1/a', '10.1/b'])
        self.assertEqual(fill.call_args.args[0], ['10.1/b'])
        first, second = rows
        self.assertEqual(first['title'], 'Protein design with diffusion')
        self.assertEqual(first['abstract'], 'We design.')
        self.assertEqual(first['authors'], ['Ada Lovelace', 'Team Z'])
        self.assertEqual(first['published'], '2026-03-05')
        self.assertEqual(first['source'], 'crossref.org')
        self.assertEqual(first['ccf_rank'], 'B')
        self.assertEqual(second['source'], 'crossref.org+openalex.org')
        self.assertEqual({r['screening_status'] for r in rows}, {'ready'})
        self.assertEqual(len(seen), 2)

    def test_unregistered_or_empty_edition_is_an_error(self):
        with patch.object(cp, 'spec_for', return_value=None):
            with self.assertRaises(ValueError):
                cp.crawl_crossref_proceedings('cikm', 2030, None, {}, lambda row: None)
        with patch.object(cp, 'spec_for', return_value={'container_titles': ['Proc X']}), \
                patch.object(cp, '_container_items', return_value=[]):
            with self.assertRaises(RuntimeError):
                cp.crawl_crossref_proceedings('cikm', 2026, None, {}, lambda row: None)

    def test_issue_filter(self):
        pages = [[item('10.1/a', 'A', issue='ISSTA'), item('10.1/b', 'B', issue='FSE')]]
        with patch.object(cp, '_pages', return_value=iter(pages)):
            self.assertEqual([i['DOI'] for i in cp._issue_items('2994-970X', ['ISSTA'], 2026)], ['10.1/a'])

    def test_registry_parses(self):
        specs = cp.load_specs()
        self.assertIn('2026', specs['cikm'])
        for venue in specs:
            self.assertTrue(venue in cp.CONFERENCES or venue in THECVF_VENUES, venue)


if __name__ == '__main__':
    unittest.main()
