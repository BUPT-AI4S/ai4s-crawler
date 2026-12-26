import unittest
from unittest.mock import patch

import aaai_meta

ARCHIVE = '''<ul><li><div class="obj_issue_summary">
<a class="cover" href="https://ojs.aaai.org/index.php/AAAI/issue/view/386"><img src="x.jpg"></a>
<h2><a class="title" href="https://ojs.aaai.org/index.php/AAAI/issue/view/386">AAAI-21 Technical Tracks 2</a>
<div class="series">Vol. 35 No. 2</div></h2>
<div class="description">AAAI 2021, IAAI and EAAI proceedings</div></div></li>
<li><div class="obj_issue_summary"><h2><a class="title" href="https://ojs.aaai.org/index.php/AAAI/issue/view/402">
IAAI-21, EAAI-21, AAAI-21 Student Papers and Demonstrations</a></h2></div></li></ul>'''


class AAAITests(unittest.TestCase):
    def test_issue_label_is_its_title_not_the_description(self):
        with patch.object(aaai_meta, 'get_text', return_value=ARCHIVE):
            issues = [i for i in aaai_meta._issue_links(2021) if aaai_meta._keep_label(i['label'])]
        self.assertEqual([i['url'].rsplit('/', 1)[-1] for i in issues], ['386'])

    def test_student_issue_is_skipped(self):
        self.assertFalse(aaai_meta._keep_label('Vol. 34 No. 10: Issue 10: AAAI-20 Student Tracks'))
        self.assertTrue(aaai_meta._keep_label('Vol. 34 No. 07: AAAI-20 Technical Tracks 7'))

    def test_oai_window_covers_records_restamped_later(self):
        with patch.object(aaai_meta, 'get_text', return_value='<OAI-PMH/>') as fetch:
            list(aaai_meta._iter_oai(2021))
        params = fetch.call_args.kwargs['params']
        self.assertEqual((params['from'], params['until']), ('2021-01-01', '2023-12-31'))


if __name__ == '__main__':
    unittest.main()
