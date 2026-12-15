import tempfile
import unittest
from unittest.mock import MagicMock, patch

import academic
import openreview_api
from openreview_api import OpenReviewBlocked, fetch_openreview_accepted


class OpenReviewFallbackTests(unittest.TestCase):
    def test_both_apis_failing_is_blocked_not_an_empty_venue(self):
        expired = RuntimeError("{'name': 'TokenExpiredError', 'status': 401}")
        v2 = MagicMock()
        v2.get_notes.side_effect = expired
        v1 = MagicMock()
        v1.get_notes.side_effect = expired
        with patch('openreview_api.get_openreview_client', return_value=v1):
            with self.assertRaises(OpenReviewBlocked):
                fetch_openreview_accepted('NeurIPS.cc/2023/Conference', client=v2, limit=2)

    def test_expired_token_logs_in_again_with_account(self):
        expired = RuntimeError("{'name': 'TokenExpiredError', 'status': 401}")
        stale, fresh = MagicMock(), MagicMock()
        stale.get_notes.side_effect = expired
        fresh.get_notes.return_value = []
        clients = iter([stale, fresh, fresh])
        with patch('openreview_api.get_openreview_client', side_effect=lambda api='v2': next(clients)), \
                patch('openreview_api._credentials', return_value=('user', 'pass', 'old-token')):
            self.assertEqual(fetch_openreview_accepted('ICLR.cc/2023/Conference', limit=2), [])
        fresh.get_notes.assert_called()

    def test_anonymous_challenge_is_blocked(self):
        v2 = MagicMock()
        v2.get_notes.side_effect = RuntimeError('ChallengeRequiredError')
        with patch('openreview_api.is_logged_in', return_value=False):
            with self.assertRaises(OpenReviewBlocked):
                fetch_openreview_accepted('ICML.cc/2023/Conference', client=v2, limit=2)


class BiennialVenueTests(unittest.TestCase):
    def test_eccv_and_ppsn_are_not_held_in_odd_years(self):
        with tempfile.TemporaryDirectory() as tmp:
            argv = ['academic.py', '-v', 'eccv,ppsn', '-y', '2023', '--metadata-only', '--metadata-dir', tmp]
            with patch('sys.argv', argv), patch('academic.crawl_metadata_venue') as crawl, \
                    patch('academic.write_merged'):
                academic.main()
            crawl.assert_not_called()
            states = {row['source']: row['state'] for row in
                      academic.load_records(academic.Path(tmp) / '2023/run-status.json')}
        self.assertEqual(states, {'eccv': 'not_held', 'ppsn': 'not_held'})


if __name__ == '__main__':
    unittest.main()
