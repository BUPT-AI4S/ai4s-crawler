import unittest
from unittest.mock import patch

import academic
import recomb_meta


class RecombTests(unittest.TestCase):
    def test_2021_uses_the_official_directory_and_preprint_doi(self):
        listing = {'papers': [
            {'author': 'A B, C D', 'title': 'One', 'preprint_doi': '10.1101/1', 'journal_doi': '10.1038/x'},
            {'author': 'E F', 'title': 'Two', 'journal_doi': '10.1016/2'}, {'author': 'G H', 'title': 'Three'}]}
        with patch.object(recomb_meta, 'get_json', return_value=listing), \
                patch.object(recomb_meta, 'fill_abstracts', return_value={'10.1101/1': ('Text', 'openalex.org')}), \
                patch.object(recomb_meta, 'crossref_abstract', return_value=None):
            rows = academic._crawl_one_metadata('recomb', 2021, None, {}, lambda row: None)
        self.assertEqual([row['doi'] for row in rows], ['10.1101/1', '10.1016/2', None])
        self.assertEqual(rows[0]['authors'], ['A B', 'C D'])
        self.assertEqual([row['abstract'] for row in rows], ['Text', None, None])
        self.assertEqual(len({row['id'] for row in rows}), 3)


if __name__ == '__main__':
    unittest.main()
