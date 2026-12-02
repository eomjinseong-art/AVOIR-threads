import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import generate_queue as g  # noqa: E402


def long_text(seed="저녁 산책이에요. 코트 깃을 올려 주세요. "):
    t = (seed * 12).strip()
    return t[:200]


class GenerateQueueTests(unittest.TestCase):
    def test_next_id(self):
        self.assertEqual(g.next_id([{"id": "B137"}]), "B138")

    def test_validate_ok(self):
        item = {"category": "데이트룩", "text": long_text() + "오늘 뭐 입을까요?"}
        item["text"] = item["text"][:220]
        self.assertIsNone(g.validate_item(item, set(), 0, 10))

    def test_validate_office_cap(self):
        item = {"category": "출근룩", "text": long_text("출근길 머플러를 둘렀어요. ")}
        self.assertEqual(g.validate_item(item, set(), 2, 10), "office cap")

    def test_banned(self):
        item = {"category": "질문형", "text": long_text("진성 이름이 들어가면 안 돼요. ")}
        self.assertEqual(g.validate_item(item, set(), 0, 10), "banned")


if __name__ == "__main__":
    unittest.main()
