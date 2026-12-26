import unittest
from types import SimpleNamespace
from unittest.mock import patch

import openreview_api
from conference_meta import parse_publisher_abstract


def submission(name, decision):
    replies = [{'invitation': f'ICLR.cc/2020/Conference/{name}/-/Official_Review', 'content': {}},
               {'invitation': f'ICLR.cc/2020/Conference/{name}/-/Decision', 'content': {'decision': decision}}]
    return SimpleNamespace(id=name, content={'title': name, 'abstract': 'Text'}, details={'directReplies': replies})


class Client:
    def __init__(self, listed, submissions=()):
        self.listed, self.submissions = listed, submissions

    def get_all_notes(self, content=None, invitation=None, details=None):
        return self.listed if content else self.submissions


IMPORTED = SimpleNamespace(id='x', invitation='ML_Reproducibility_Challenge/2020/-/Accepted_Papers',
                           content={'title': 'Imported', 'venueid': 'ICLR.cc/2020/Conference'})


class Sources2020Tests(unittest.TestCase):
    def fetch(self, venue_id, submissions=()):
        with patch.object(openreview_api, 'get_openreview_client', return_value=Client([IMPORTED], submissions)):
            return openreview_api.fetch_openreview_accepted(venue_id)

    def test_iclr_2020_uses_decisions_not_the_imported_list(self):
        papers = self.fetch('ICLR.cc/2020/Conference', [
            submission('A', 'Accept (Talk)'), submission('B', 'Accept (Poster)'), submission('C', 'Reject')])
        self.assertEqual([(p.title, p.presentation) for p in papers], [('A', 'oral'), ('B', 'poster')])

    def test_other_venues_drop_the_imported_list(self):
        self.assertEqual(self.fetch('NeurIPS.cc/2020/Conference'), [])

    def test_neurips_proceedings_abstract(self):
        html = '<h2 class="section-label">Abstract</h2><p class="paper-abstract"><p>Graph networks.</p></p>'
        self.assertEqual(parse_publisher_abstract(html), 'Graph networks.')


if __name__ == '__main__':
    unittest.main()
