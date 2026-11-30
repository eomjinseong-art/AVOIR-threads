# AVOIR Threads 자동 발행

@avoireditor 스레드 계정에 **하루 2번(오전 · 저녁, KST)** 글을 자동으로 올리는 GitHub Actions 봇.

> 워크플로 2개(`Threads 자동 발행`, `Threads 토큰 점검·자동 연장`)는 `.github/workflows/` 에서 동작합니다. 배경은 `ci/workflows/README.md`.

## 동작
| 항목 | 내용 |
|---|---|
| 발행 시간 | 오전 슬롯 07:00–16:59, 저녁 슬롯 19:00–다음날 06:59(KST). 크론 지연·드롭에 대비해 여러 번 깨우고 **슬롯당 1개만** 올림. 새벽 03–07시 실행은 전날 저녁이 비어 있으면 저녁 글로 보정 |
| 글 순서 | ① `content/queue.json` 위에서부터 → ② 큐가 비면 기존 구글시트 `출근룩_200_스레드용`의 '미발행' 행 |
| 기록 | `content/state.json` (글 ID, 발행 시각, 링크). 워크플로가 자동 커밋 → 저장소가 '비활성'으로 꺼지는 것도 방지 |
| 실패 알림 | 라벨 `autopost-alert` GitHub 이슈 **1개만** 생성(이미 열려 있으면 조용히 넘어감). 정상 발행되면 자동으로 닫힘 |
| 토큰 죽음 | `/me` 확인 실패 시 아무것도 올리지 않고 이슈만 남김 → 토큰 교체 후 다음 슬롯에 자동 재개 |
| 토큰 연장 | `Threads 토큰 점검·연장` 워크플로가 매주 월요일 토큰을 60일 연장하고 시크릿을 갱신 (`GH_PAT` 필요) |
| 큐 부족 | 남은 글이 10개 이하가 되면 이슈로 알림 |

## 글 추가/수정
`content/queue.json` 에 항목을 추가하면 끝. 이미 나간 글은 `state.json`에 ID로 기록되므로 순서를 바꾸거나 중간에 끼워 넣어도 됨(ID만 겹치지 않게).
```json
{"id": "B071", "category": "데이트룩", "text": "본문 (500자 이내)", "link": "https://www.avoir24.com"}
```
- `link` 는 선택. 넣으면 링크 미리보기 카드가 붙는다. 링크 글은 10~15개 중 1개 정도로.
- 톤·형식: **따뜻한 언니 스타일리스트가 오늘의 옷을 골라 주는 글** — 자세한 기준은 [`docs/CONTENT_GUIDE.md`](docs/CONTENT_GUIDE.md).

## 시크릿
| 이름 | 용도 |
|---|---|
| `THREADS_ACCESS_TOKEN` | **필수.** @avoireditor 계정 Threads 장기 액세스 토큰(60일, `threads_basic`, `threads_content_publish`) |
| `GH_PAT` | **필수(자동 연장).** Fine-grained PAT, 이 저장소만, **Secrets: Read and write**. 없으면 주간 연장 워크플로가 실패로 끝남 |
| `GOOGLE_SERVICE_ACCOUNT_JSON`, `GOOGLE_SHEET_ID` | 선택. 큐가 비었을 때 기존 구글시트 폴백 |
| `THREADS_USER_ID` | 더 이상 사용 안 함 (토큰으로 `/me` 조회) |

## 토큰 재발급 (만료됐을 때)
1. https://developers.facebook.com/apps → 사용 중인 Threads 앱 → **Use cases → Access the Threads API → Settings/Roles** 에서 @avoireditor 가 Threads 테스터로 등록돼 있는지 확인
2. **Graph API Explorer**(https://developers.facebook.com/tools/explorer) 우측 상단을 `threads.net` 으로 바꾸고 앱 선택 → **Generate Threads Access Token** → @avoireditor 로 로그인·허용 (단기 토큰, 1시간)
3. 장기 토큰으로 교환 (앱 시크릿 필요):
   `https://graph.threads.net/access_token?grant_type=th_exchange_token&client_secret=<앱시크릿>&access_token=<단기토큰>`
   → 응답의 `access_token` (60일)
4. 저장소 **Settings → Secrets and variables → Actions → `THREADS_ACCESS_TOKEN` → Update** 에 붙여넣기
5. Actions → **Threads 자동 발행 → Run workflow (mode = check)** 로 확인. 이후 예약 시간에 자동 재개

## 수동 실행
- `mode=check`: 토큰만 확인(발행 안 함)
- `mode=post`: 슬롯과 상관없이 다음 글 1개 바로 발행 (`dry_run` 켜면 미리보기만)
