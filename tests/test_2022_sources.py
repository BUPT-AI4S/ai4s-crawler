import unittest
from unittest.mock import patch

import academic
import eccv_meta
from openreview_api import _looks_rejected

LISTING = '''<dl>
<dt class="ptitle"><br><a href=papers/eccv_2022/papers_ECCV/html/19_ECCV_2022_paper.php>Focus in the Wild</a></dt>
<dd>Ann Won, Bo Jeon*</dd>
<dd>[<a href='papers/eccv_2022/papers_ECCV/papers/1.pdf'>pdf</a>]
<div>[<a href="https://link.springer.com/chapter/10.1007/978-3-031-19769-7_1">DOI</a>]</div></dd>
<dt class="ptitle"><a href=papers/eccv_2020/papers_ECCV/html/7_ECCV_2020_paper.php>Older</a></dt><dd>C D</dd></dl>'''


class Sources2022Tests(unittest.TestCase):
    def test_submitted_papers_are_not_accepted(self):
        for text in ('Submitted to ICLR 2023', 'ICLR 2022 Submitted', 'NeurIPS 2022 Submitted'):
            self.assertTrue(_looks_rejected(text))
        for text in ('ICLR 2022 Poster', 'ICLR 2023 notable top 25%', 'NeurIPS 2022 Accept'):
            self.assertFalse(_looks_rejected(text))

    def test_ecva_listing_and_abstract(self):
        page = '<div id="abstract">\n"An abstract."</div>'
        with patch.object(eccv_meta, 'get_text', side_effect=[LISTING, page]):
            rows = eccv_meta.crawl_eccv(2022, None, {}, lambda row: None)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['authors'], ['Ann Won', 'Bo Jeon'])
        self.assertEqual(rows[0]['doi'], '10.1007/978-3-031-19769-7_1')
        self.assertEqual(rows[0]['abstract'], 'An abstract.')

    def test_empty_openreview_edition_falls_back_to_dblp(self):
        main = {'id': 'x', 'booktitle': 'ICML'}
        with patch.object(academic, 'fetch_openreview_records', return_value=[]), \
                patch.object(academic, 'crawl_conference',
                             return_value=[main, {'id': 'w', 'booktitle': 'COVID-19 Workshop'}]) as dblp:
            self.assertEqual(academic._crawl_one_metadata('icml', 2022, None, {}, lambda row: None), [main])
        dblp.assert_called_once()


if __name__ == '__main__':
    unittest.main()
