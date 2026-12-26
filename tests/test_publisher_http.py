import unittest
from unittest.mock import patch

import conference_meta


class PublisherHttpTests(unittest.TestCase):
    def test_http_link_is_fetched_over_https(self):
        with patch.object(conference_meta, 'request_get', side_effect=ValueError) as fetch:
            with self.assertRaises(ValueError):
                conference_meta.publisher_abstract('http://proceedings.mlr.press/v139/a21a.html')
        self.assertEqual(fetch.call_args.args[0], 'https://proceedings.mlr.press/v139/a21a.html')
        with patch.object(conference_meta, 'request_get') as fetch:
            self.assertIsNone(conference_meta.publisher_abstract('http://example.com/a.html'))
        fetch.assert_not_called()


if __name__ == '__main__':
    unittest.main()
