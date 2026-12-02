"""current_slot 단위 테스트. API 호출 없음."""
from __future__ import annotations

import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from post_to_threads import current_slot, slot_of_timestamp  # noqa: E402

KST = timezone(timedelta(hours=9))


def at(day: str, hour: int, minute: int = 0) -> datetime:
    y, m, d = (int(x) for x in day.split("-"))
    return datetime(y, m, d, hour, minute, tzinfo=KST)


class CurrentSlotTests(unittest.TestCase):
    def test_morning_window(self):
        self.assertEqual(current_slot(at("2026-11-30", 7, 0)), "2026-11-30-am")
        self.assertEqual(current_slot(at("2026-11-30", 12, 0)), "2026-11-30-am")
        self.assertEqual(current_slot(at("2026-11-30", 16, 59)), "2026-11-30-am")

    def test_gap_before_evening(self):
        self.assertIsNone(current_slot(at("2026-11-30", 17, 0)))
        self.assertIsNone(current_slot(at("2026-11-30", 18, 59)))

    def test_evening_same_calendar_day(self):
        self.assertEqual(current_slot(at("2026-11-30", 19, 0)), "2026-11-30-pm")
        self.assertEqual(current_slot(at("2026-11-30", 23, 17)), "2026-11-30-pm")

    def test_after_midnight_is_previous_evening(self):
        self.assertEqual(current_slot(at("2026-11-30", 0, 17)), "2026-11-29-pm")
        self.assertEqual(current_slot(at("2026-11-30", 2, 59)), "2026-11-29-pm")

    def test_delayed_evening_in_03_to_07_gap_is_previous_evening(self):
        """크론이 밀려 03–07시에 도착해도 전날 저녁 슬롯으로 보정."""
        self.assertEqual(current_slot(at("2026-11-30", 3, 0)), "2026-11-29-pm")
        self.assertEqual(current_slot(at("2026-11-30", 4, 33)), "2026-11-29-pm")
        self.assertEqual(current_slot(at("2026-11-30", 6, 18)), "2026-11-29-pm")
        self.assertEqual(current_slot(at("2026-11-30", 6, 59)), "2026-11-29-pm")

    def test_07_starts_today_morning_not_yesterday_evening(self):
        self.assertEqual(current_slot(at("2026-11-30", 7, 0)), "2026-11-30-am")

    def test_slot_of_timestamp_follows_same_rules(self):
        # 2026-11-29 21:18 UTC = 2026-11-30 06:18 KST → 전날 저녁 보정
        self.assertEqual(slot_of_timestamp("2026-11-29T21:18:45+00:00"), "2026-11-29-pm")
        # 2026-11-29 03:17 UTC = 2026-11-29 12:17 KST → 오전
        self.assertEqual(slot_of_timestamp("2026-11-29T03:17:31+00:00"), "2026-11-29-am")


if __name__ == "__main__":
    unittest.main()
