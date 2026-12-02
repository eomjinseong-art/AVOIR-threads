"""Append AVOIR Threads queue items with Gemini when remaining posts fall below 3 weeks.

Never print API keys or generated secrets. Ban personal names from output.
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUEUE = ROOT / "content" / "queue.json"
STATE = ROOT / "content" / "state.json"
KST = timezone(timedelta(hours=9))
POSTS_PER_DAY = 2
WEEKS = 3
THRESHOLD = POSTS_PER_DAY * 7 * WEEKS  # 42
BATCH_DAYS = 14
BANNED = ("진성", "로빈", "엄진성", "엄소연")
CATEGORIES = ["데이트룩", "주말나들이", "모녀코디", "나를위한옷", "계절", "선물·기념일", "하객룩", "질문형", "출근룩"]
OFFICE = "출근룩"
OFFICE_MAX = 0.10
MODEL = os.environ.get("GEMINI_MODEL") or "gemini-2.5-flash"
API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def _mask(v: str) -> None:
    if v and os.environ.get("GITHUB_ACTIONS"):
        print("::add-mask::" + v.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A"))


def load_queue() -> list[dict]:
    return json.loads(QUEUE.read_text(encoding="utf-8"))


def posted_ids() -> set[str]:
    if not STATE.exists():
        return set()
    posted = json.loads(STATE.read_text(encoding="utf-8")).get("posted") or {}
    return set(posted.keys() if isinstance(posted, dict) else posted)


def remaining_count(queue: list[dict] | None = None) -> int:
    q = queue if queue is not None else load_queue()
    return sum(1 for x in q if x.get("id") not in posted_ids())


def next_id(queue: list[dict]) -> str:
    nums = []
    for x in queue:
        m = re.match(r"B(\d+)$", str(x.get("id") or ""))
        if m:
            nums.append(int(m.group(1)))
    return f"B{(max(nums) if nums else 0) + 1:03d}"


def _contains_banned(text: str) -> bool:
    return any(b and b in (text or "") for b in BANNED)


def _norm(text: str) -> str:
    return re.sub(r"\s+", "", (text or "")).strip()


def gemini_json(prompt: str, key: str) -> dict | list:
    _mask(key)
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.9, "responseMimeType": "application/json"},
    }).encode()
    req = urllib.request.Request(
        API.format(model=MODEL) + "?key=" + urllib.parse.quote(key),
        data=body,
        method="POST",
        headers={"Content-Type": "application/json", "User-Agent": "avoir-queue-refill"},
    )
    # Do not log the full URL (contains key). Rebuild without key for errors.
    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            payload = json.loads(resp.read().decode() or "null")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Gemini HTTP {e.code}") from None
    parts = (((payload or {}).get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
    text = "".join(p.get("text") or "" for p in parts if isinstance(p, dict))
    if not text.strip():
        raise RuntimeError("Gemini returned empty text")
    return json.loads(text)


def build_prompt(n: int, existing: list[dict], cats: list[str]) -> str:
    samples = existing[-6:]
    sample_txt = "\n\n".join(
        f"[{s.get('category')}]\n{s.get('text')}" for s in samples
    )
    first_lines = [ (s.get("text") or "").splitlines()[0] for s in existing[-40:] ]
    return f"""너는 한국어 패션 에디터다. Threads에 올릴 짧은 글을 {n}개 새로 쓴다.
말투: 따뜻한 스타일리스트 언니. 반말. 훈계하지 않는다.
각 글은 4~8개 짧은 연(한 줄 한 숨), 전체 170~230자. 끝에 가벼운 질문 한 줄.
옷/색/소재를 구체적으로 쓰고, 실명·유명인·브랜드 강요는 하지 않는다.
아브아르(AVOIR)를 직접 광고하지 않는다. 개인 실명 금지.

카테고리는 다음 중에서만, 골고루: {', '.join(cats)}
출근룩은 전체의 10%를 넘지 않게 (이번 {n}개 중 최대 {max(0, int(n * 0.10))}개).
모녀코디는 적당히 섞는다.

이미 있는 첫 줄과 겹치지 말 것:
{chr(10).join(first_lines)}

기존 톤 예시:
{sample_txt}

출력은 JSON 하나만: {{"items":[{{"category":"...","text":"..."}}]}} 항목 정확히 {n}개.
"""


def validate_item(item: dict, seen: set[str], office_used: int, total_target: int) -> str | None:
    cat = (item.get("category") or "").strip()
    text = (item.get("text") or "").strip()
    if cat not in CATEGORIES:
        return "bad category"
    if not (140 <= len(text) <= 280):
        return "length"
    if _contains_banned(text):
        return "banned"
    if "http://" in text or "https://" in text:
        return "url"
    key = _norm(text)
    if key in seen or len(key) < 20:
        return "dup"
    if cat == OFFICE and (office_used + 1) / max(total_target, 1) > OFFICE_MAX + 0.02:
        return "office cap"
    return None


def append_items(items: list[dict], queue: list[dict]) -> list[dict]:
    seen = {_norm(x.get("text") or "") for x in queue}
    office_all = sum(1 for x in queue if x.get("category") == OFFICE)
    added = []
    nid = next_id(queue)
    n = int(nid[1:])
    for item in items:
        # office cap against overall queue after add
        tentative_office = office_all + sum(1 for a in added if a["category"] == OFFICE)
        tentative_total = len(queue) + len(added) + 1
        err = validate_item(item, seen, tentative_office, tentative_total)
        if err:
            print(f"skip item ({err})")
            continue
        rec = {"id": f"B{n:03d}", "category": item["category"].strip(), "text": item["text"].strip()}
        queue.append(rec)
        added.append(rec)
        seen.add(_norm(rec["text"]))
        n += 1
        if rec["category"] == OFFICE:
            office_all += 1
    return added


def main() -> int:
    force = os.environ.get("FORCE", "").lower() in {"1", "true", "yes"}
    try:
        count = int(os.environ.get("COUNT") or "0")
    except ValueError:
        count = 0
    queue = load_queue()
    left = remaining_count(queue)
    days = left / POSTS_PER_DAY
    print(f"queue remaining={left} ({days:.1f} days at {POSTS_PER_DAY}/day), threshold={THRESHOLD}")
    if not force and left >= THRESHOLD:
        print("above threshold; no generation")
        return 0
    if count <= 0:
        count = POSTS_PER_DAY * BATCH_DAYS
    key = (os.environ.get("GEMINI_API_KEY") or "").strip()
    _mask(key)
    if not key:
        print("::error::GEMINI_API_KEY is missing")
        return 1
    # generate in chunks of 8
    want = count
    added_all = []
    while want > 0:
        n = min(8, want)
        prompt = build_prompt(n, queue + added_all, CATEGORIES)
        try:
            data = gemini_json(prompt, key)
        except Exception as e:
            print(f"::error::Gemini failed: {type(e).__name__}")
            break
        items = data.get("items") if isinstance(data, dict) else data
        if not isinstance(items, list):
            print("::error::Gemini JSON missing items")
            break
        added = append_items(items, queue)
        added_all.extend(added)
        want -= n
        if not added:
            print("::warning::a batch produced no valid items")
            break
    if not added_all:
        print("::error::no items added")
        return 1
    QUEUE.write_text(json.dumps(queue, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"added {len(added_all)} items, last id {added_all[-1]['id']}, remaining now {remaining_count(queue)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
