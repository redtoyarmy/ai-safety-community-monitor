import unittest
from src.monitor import rank

class OfflineMonitorTests(unittest.TestCase):
    def test_relevant_synthetic_item(self):
        result = rank([{"subreddit":"netsec","title":"Agent containment","body":"","url":"https://example.invalid/1","created_utc":"2026-11-01T00:00:00Z"}])
        self.assertEqual(len(result),1)
        self.assertGreater(result[0]['topic_score'],0)

    def test_ignores_out_of_scope_subreddit(self):
        result = rank([{"subreddit":"not-allowed","title":"Agent containment","body":"","url":"https://example.invalid/2","created_utc":"2026-11-01T00:00:00Z"}])
        self.assertEqual(result,[])

if __name__ == '__main__':
    unittest.main()
