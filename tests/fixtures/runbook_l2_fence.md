<!-- 런북 7장 지문 대조(L2) 견본 — 마지막으로 펜스를 실은 판(`deploy/202612110030` 런북 — 그 판도 차례 밖)의 7-0 차례 14 줄과 7-46 ③ 절을 글자 그대로 옮겼다. 7장이 지문 대조를 부르지 않는 판에서 tests/test_fp_tools.py · tests/test_runbook_no_internal_db_reads.py 가 이 펜스를 지금 코드와 맞대고, 다음에 부르는 판의 7장이 이 꼴을 옮긴다(런북 6-2 「새 화면 판 · 지문 도구」). -->

| 14 | **지문 대조 L2** — **이번 판은 하지 않는다(2026-12-10 사용자 결정 — 최대 단축)** — 압축본 `지문 안함 최대단축` · `7장요청` 은 이 차례 `안함`(까닭 `최대단축`). 나머지 글은 다음 판 몫이다 (7-46 ③ — 2026-11-30 React 전환 결정 6 「같은 수는 지문을 다시 떠서 기계로 견준다」 — 사내 실 DB 사본으로는 사용자가 별도 창에서 · 결정 1 바꾸는 날 위험을 같은 수 대조와 운영 아닌 자리의 미리 써 보기로 줄임). 차례 13 뒤 같은 사본으로 사용자가 별도 PowerShell 창에서 지금 화면 지문(`fp_screens.py`) · 새 화면 지문(`fp_api.py` — 사본의 사본) · 견줌(`fp_compare.py --strict --declared` — 저장소 선언 `docs/react/fp_declared.json`)을 친다. **값은 싣지 않는다**(`--keep-values` · `--show-values` 를 쓰지 않는다) | 30~60분(사내 데이터에 따라) | 사본에만 · 사본의 사본 | 사용자(별도 창) · 에이전트가 머리 한 줄 · 종료 코드 셋 · 덩이 id 와 대괄호 꼴 낱말만 옮김 | 압축본 `지문 종료 0; 뜨기 <s>/<a>; <견줌 머리 한 줄 그대로>`(`뜨기 0/0` · `견준 덩이 n · 두 쪽 모두 n · … · 실패 0 · 경고 0 · 정보 n · 선언 n · …` 이 기대 — 선언 n 은 `◇` 줄 수라 기대 수가 없고 정보 n 은 빨강 아닌 알림 줄 수다, 7-46 ③) / `지문 종료 1; 뜨기 <s>/<a>; <머리 한 줄>; 실패 덩이 <id>[<꼴>] …`(`✗` · `!` 줄의 덩이 id 와 대괄호 꼴 낱말만 — `:` 뒤 글 · `◇` 줄은 옮기지 않는다) / `지문 종료 1; 뜨기 <s>/<a>; 멈춤 <예외 종류 이름>`(머리 줄 없이 Traceback 이면 그 끝 줄 예외 종류 이름만 — 경로 · 메시지 뺌) / `지문 종료 2; 뜨기 <s>/<a>; <멈춤 줄 첫 「:」 앞 앞머리 — 경로 뺌>`(python · usage 줄이면 `시작 못함`) / `지문 na <까닭>` |

③ **지문 대조 — L2** — **이번 판 차례 밖(하지 않는다 — 위 머리).** (7-0 차례 14 · 2026-11-30 React 전환 결정 6). 같은 사본으로 지금 화면과 새 화면의 수를 떠 견준다. **값은 싣지 않는다** — `--keep-values` · `--show-values` 를 쓰지 않는다(합성 표본 판 전용).
**자동 갱신 환경변수가 없는 창에서**, 앱을 쓰지 않는 시간에 사용자가 별도 PowerShell 창(저장소 뿌리 — ② 뒤면 `Set-Location` 으로 뿌리에 돌아온 창 · `$e2e` 가 든 창)에서 아래 펜스를 차례로 친다. 새 서버 쪽은 사본의 사본(`$w\n`)을 연다 — 지금 화면 쪽 사본이 바뀌지 않게.

```powershell
Remove-Item "$HOME\fp-now.json", "$HOME\fp-new.json" -ErrorAction Ignore
$w = "$HOME\fp_work"; $d = "$e2e\data"
uv run --no-sync python scripts/fp_screens.py --sim "$d\capa_simulation.duckdb" --eq "$d\equipment_availability.duckdb" --work "$w\s" --out $HOME\fp-now.json --tabs
$s = $LASTEXITCODE
$env:CAPA_WEB_DATA_DIR = "$w\n"; $env:CAPA_MODULES_ROOT = "off"; New-Item -ItemType Directory -Force "$w\n" | Out-Null; Copy-Item "$d\*.duckdb" "$w\n\"
uv run --no-sync python scripts/fp_api.py --app capa_simulation.api.host:create_host_from_env --sim "$d\capa_simulation.duckdb" --eq "$d\equipment_availability.duckdb" --out $HOME\fp-new.json
$a = $LASTEXITCODE
Remove-Item Env:CAPA_WEB_DATA_DIR; Remove-Item Env:CAPA_MODULES_ROOT -ErrorAction Ignore
uv run --no-sync python scripts/fp_compare.py $HOME\fp-now.json $HOME\fp-new.json --json $HOME\fp-diff.json --strict --declared docs/react/fp_declared.json
"지문 종료 $LASTEXITCODE; 뜨기 $s/$a"
```

- 두 뜨기는 「오늘」 을 같은 날로 얼린다(두 도구 기본 `--today` 가 같다). `CAPA_WEB_DATA_DIR` · `CAPA_MODULES_ROOT=off` 는 새 화면 쪽 줄에서만 잠깐 세운다 — 모듈 끔은 지금 화면 쪽(`fp_screens` — 시험 바탕이 모듈을 끈다)과 머리 `modules` 를 맞춘다(사내 저장소에 `modules/` 가 있어도). **운영 C-DEP 표에는 넣지 않는다**(시험 입구 · 지문 도구 몫이다).
- 사용자가 견줌 줄이 찍은 머리 한 줄(`견준 덩이 n · 두 쪽 모두 n · … · 실패 n · 경고 n · 정보 n · 선언 n · 엄격(경고도 실패)` — 값 없이 수만)과 끝 줄(`지문 종료 n; 뜨기 s/a` — 견줌 · 지금 화면 뜨기 · 새 화면 뜨기의 종료 코드)을 알려 준다. 종료 0 = 선언 밖 어긋남 없음(실패 0 · 경고 0). `정보 n` 은 빨강이 아니다(견주지 않은 덩이 · 끝자리만 다른 같은 덩이 따위를 알리는 줄 수).
  **뜨기가 `0/0` 이 아니면** 그 뜨기가 멈췄거나 일부만 떴다 — 견줌 줄은 그대로 옮기고 가르는 것은 정본 개발 에이전트다(뜨기가 찍은 글은 옮기지 않는다). 첫 줄이 앞 판 json 을 지워, 쓰기 전에 멈춘 뜨기는 견줌 2(`멈춤 — 오른쪽 지문 목록을 읽지 못했다` 따위)로 드러난다.
  `선언 n` 은 `◇ … — 선언` 줄 수다(한 덩이가 그림 값 · 그림 꼴 두 줄일 수 있다) — 새 판이 일부러 바꾼 덩이(저장소 `docs/react/fp_declared.json`)가 선언한 꼴 · 좁힘(그림은 trace 수 · 그대로여야 할 trace · 밀린 trace 수와 그 값 — customdata · 막대 색 · 풍선 꼴, 항목은 빠진 · 새 항목(DB 상태로 갈리면 후보 가운데 하나 — HOME GAP 토글 잠김 등)과 남은 항목 차례, 회차)대로만 다른 줄이라 기대 수가 없다. 좁힘을 벗어나면 선언 덩이라도 `✗` · `!` 줄로 남는다. 그림 선언은 축 · 주석 글을 보지 않는다(GAP 시트 라벨 칸은 덩이 통째 — 알고 받는 예외).
  1 이면 `✗` · `!` 줄의 덩이 id 와 그 뒤 대괄호 꼴 낱말(`[figure]` · `[items:only]` 따위 — 정해진 낱말이라 값이 아니다)만 옮긴다 — **`:` 뒤 글 · `◇` 줄은 옮기지 않는다**(행 칸에 공정 · 제품 이름이 들 수 있다).
  1 인데 `견준 덩이` 머리 줄이 없거나 Traceback 이 찍혔으면 Traceback 끝 줄의 예외 종류 이름만 옮긴다(`지문 종료 1; 뜨기 <s>/<a>; 멈춤 <예외 종류 이름>` — 경로 · 메시지는 옮기지 않는다, ② 와 같다).
  2 는 못 읽음 · 못 띄움 · 못 씀이다 — 멈춤 줄의 첫 `:` 앞 앞머리만 옮긴다(`멈춤 — 왼쪽 지문 목록을 읽지 못했다` · `멈춤 — 보고 json 을 쓰지 못했다` 따위 — 경로는 옮기지 않는다, ② 와 같다). python 이 파일을 못 연 줄 · `usage:` 줄이면 `시작 못함`. 에이전트는 결과 json 을 열지 않는다(권한 템플릿이 `$HOME\fp-*.json` · `$HOME\fp_work` 읽기를 막는다 — 6-2).
- 끝나면 사용자가 `$w` 와 `$HOME\fp-*.json` · `$HOME\screens-web.md` 를 지운다(실데이터 사본 · 결과). 이 차례가 그 사본의 마지막 일이면 사본 폴더도 6-3 끝대로 지운다.
- 압축본 `지문 종료 <0|1>; 뜨기 <s>/<a>; <머리 한 줄 그대로>[; 실패 덩이 <id>[<꼴>] …]` / `지문 종료 1; 뜨기 <s>/<a>; 멈춤 <예외 종류 이름>` / `지문 종료 2; 뜨기 <s>/<a>; <멈춤 앞머리|시작 못함>`(제안).
