import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import academic
import crossref_proceedings
from journal_meta import crawl_journal
from paper_record import dump_records


def work(i):
    return {'DOI': f'10.1/{i}', 'title': [f'Paper {i}'], 'ISSN': ['1610-3653'],
            'published': {'date-parts': [[2023, 5, 1]]}, 'abstract': 'Text'}


def page(items, cursor, total):
    return {'message': {'items': items, 'next-cursor': cursor, 'total-results': total}}


class CrossrefPagingTests(unittest.TestCase):
    def crawl(self, pages):
        with patch('journal_meta.get_json', side_effect=pages):
            return crawl_journal('example', 2023, None, {}, lambda row: None,
                                 {'issns': ['1610-3653']}, defer_abstracts=True)

    def test_short_page_does_not_end_the_list(self):
        rows = self.crawl([page([work(1)], 'b', 3), page([work(2), work(3)], 'c', 3)])
        self.assertEqual(len(rows), 3)

    def test_empty_page_before_the_total_is_retryable(self):
        with self.assertRaises(RuntimeError) as caught:
            self.crawl([page([work(1)], 'b', 3), page([], None, 3)])
        self.assertTrue(academic._is_retryable_upstream(caught.exception))

    def test_list_that_ends_a_few_records_short_of_the_total_is_complete(self):
        first = [work(i) for i in range(100)]
        rest = [work(i) for i in range(100, 299)]
        rows = self.crawl([page(first, 'b', 300), page(rest, 'c', 300), page([], None, 300)])
        self.assertEqual(len(rows), 299)

    def test_proceedings_short_page_does_not_end_the_list(self):
        with patch('crossref_proceedings.get_json',
                   side_effect=[page([work(1)], 'b', 2), page([work(2)], 'c', 2)]):
            self.assertEqual(sum(map(len, crossref_proceedings._pages({}))), 2)


class MergeTests(unittest.TestCase):
    def test_streamed_annual_file_matches_the_plain_dump(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a, b = [{'id': '1', 'title': '论文'}, {'id': '2', 'keywords': []}], [{'id': '3'}]
            for name, rows in (('aa', a), ('bb', []), ('cc', b)):
                dump_records(root / name / '2023/papers.json', rows)
                dump_records(root / name / '2023/ai4s.json', rows[:1])
            academic.write_merged(root, 2023, None)
            text = (root / '2023/papers.json').read_text(encoding='utf-8')
            self.assertEqual(text, json.dumps(a + b, ensure_ascii=False, indent=2))
            self.assertEqual(len(json.loads((root / '2023/ai4s.json').read_text(encoding='utf-8'))), 2)


if __name__ == '__main__':
    unittest.main()
