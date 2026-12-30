import unittest
from stats import update, periods, dashboard


class StatsTests(unittest.TestCase):
    def test_duplicates_private_and_feedback(self):
        e = dict(id="1", type="PushEvent", public=True, created_at="2025-12-31T23:00:00Z",
                 repo={"name": "owner/example"})
        data = update({}, [e, e, dict(e, id="2", public=False),
                           dict(e, id="3", repo={"name": "AdamAitchikhaliPXL/DevStats"})])
        self.assertEqual(data, {"2025-12-31": {"1": "Pushes"}})
        self.assertEqual(periods(data, True)["2026-W01"]["Pushes"], 1)
        self.assertEqual(periods(data, False)["2025-12"]["Pushes"], 1)
        self.assertEqual(update(data.copy(), []), data)

    def test_inventory(self):
        r = dict(full_name="owner/demo", private=False, fork=False, language="Python",
                 stargazers_count=2, forks_count=1, archived=False)
        self.assertEqual(dashboard([r], {}), dashboard([r, dict(r, fork=True),
                         dict(r, private=True), dict(r, full_name="AdamAitchikhaliPXL/DevStats")], {}))
        self.assertIn("| Python | 1 | 100.0% |", dashboard([r], {}))
