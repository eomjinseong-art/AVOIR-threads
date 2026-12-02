"""token_health unit tests. No live API calls."""
from __future__ import annotations

import datetime as dt
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import token_health as th  # noqa: E402

KST = th.KST


class AvoirTokenHealthTests(unittest.TestCase):
    def test_ok_far_expiry(self):
        now = dt.datetime(2026, 12, 2, 10, 0, tzinfo=KST)
        exp = int(dt.datetime(2027, 1, 29, 19, 33, tzinfo=KST).timestamp())
        with patch.object(th, "_http_json", return_value=(200, {"data": {"is_valid": True, "expires_at": exp}})):
            self.assertIsNone(th.check_threads("tok", now))

    def test_warns_under_14_days(self):
        now = dt.datetime(2026, 12, 2, 10, 0, tzinfo=KST)
        exp = int(dt.datetime(2026, 12, 15, 9, 38, tzinfo=KST).timestamp())
        with patch.object(th, "_http_json", return_value=(200, {"data": {"is_valid": True, "expires_at": exp}})):
            msg = th.check_threads("tok", now)
        self.assertIsNotNone(msg)
        self.assertIn("2026-12-15 09:38", msg)

    def test_invalid(self):
        now = dt.datetime(2026, 12, 2, 10, 0, tzinfo=KST)
        with patch.object(th, "_http_json", return_value=(200, {"data": {"is_valid": False}})):
            self.assertIn("not valid", th.check_threads("tok", now))


if __name__ == "__main__":
    unittest.main()
