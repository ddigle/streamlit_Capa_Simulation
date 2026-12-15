# 사외 개발 환경 — 데스크탑 WSL(Ubuntu x86_64) + tmux

사외 개발·운영은 데스크탑 WSL 의 tmux 안 Claude **한 곳**에서 한다. 2026-10-12 에 서피스(Windows ARM64)에서 옮기기로 했고
10-13 에 준비를 끝냈다. 같은 날 사용자 결정으로 서피스와 병행 개발하지 않는다 — 서피스에서 Claude CLI 로 개발하던 환경은 지운다(지우기 전에 볼 것은 7장).
이 문서는 **사외 WSL 에서 이 저장소를 받거나 그 위에서 일하는 사람·에이전트**가 읽는다. 사내(WebIDE·사내 PC)와는 상관없다 —
사내는 그대로 Windows 이고 `docs/internal_update_runbook.md` 를 따른다. 그래서 `CLAUDE.md`·`AGENTS.md` 의 PowerShell 명령은 Windows
꼴로 남고(사내, 그리고 아직 WSL 판이 없는 `AGENTS.md` 14장 병행 절차), 사외(WSL)는 이 문서의 bash 명령을 쓴다. 데스크탑 쪽 일반 안내(접속 구조·샌드박스·tmux)는 사용자의
`PC_Setting/WSL_DEV_GUIDE.md` 에 있다.

**앱 코드에는 OS 분기가 없다.** 데이터 경로는 `settings.PROJECT_ROOT` 하나에서 나오고, 앱 코드는 런타임에 밖으로 묻지 않으며(글꼴은
`static/fonts/` 에서 앱이 보낸다, 사용 통계는 `.streamlit/config.toml` 에서 꺼져 있다 — Streamlit 자신의 시작 배너 질의는 3장),
CI(`.github/workflows/ci.yml`)가 `ubuntu-latest` · Python 3.10.11 · `uv sync --frozen` 으로 4관문을 늘 돌린다(시험은 8 조각, 같은 설치로 `windows-latest`
에서 pytest 만 도는 둘째 작업이 빨가면 판도 빨갛다 — `AGENTS.md` 2장). WSL 에서 걸리는 것은
아래의 환경 준비·샌드박스 사정과 Windows 에서만 되는 도구 몇 개뿐이다.

## 1. 한 번만 하는 준비 — 사용자, WSL 일반 셸(Claude 밖 tmux 창)

| 차례 | 명령 | 까닭 |
|---|---|---|
| 0 | `date` · `locale` | KST 이고 UTF-8 이어야 한다. 앱의 「오늘」과 DB 의 `current_timestamp` 가 OS 시각이다(아니면 `sudo timedatectl set-timezone Asia/Seoul`) |
| 1 | `rm -r ~/projects/streamlit_project/.claude` | 빈 임시 폴더가 있어 clone 이 「not an empty directory」로 실패한다 |
| 2 | `git clone https://github.com/ddigle/streamlit_Capa_Simulation.git ~/projects/streamlit_project` | 공개 저장소라 받는 데는 인증이 없다(푸시는 4장). Windows 작업 트리를 복사하지 않는다 — 줄바꿈이 CRLF 다 |
| 3 | `curl -LsSf https://astral.sh/uv/install.sh \| sh` 뒤 새 셸 | `astral.sh` 는 Claude 샌드박스 허용 도메인 밖이다 |
| 4 | `cd ~/projects/streamlit_project` → `uv python install 3.10.11` | 시스템 Python 은 3.14 뿐이다. 사내·CI 와 같은 3.10.11 을 쓴다. uv 는 홈 아래(`~/.local`·`~/.cache`)에 쓰므로 Claude 밖에서 한다 |
| 5 | `uv sync --frozen --python 3.10.11` → `.venv/bin/python -V` | 락 그대로 `.venv` 를 만든다(CI 와 같은 명령). 3.10.11 이 찍혀야 한다 |
| 6 | (선택) `echo 'export STREAMLIT_SERVER_HEADLESS=true' >> ~/.bashrc` | WSLg 가 `DISPLAY` 를 두어 Streamlit 의 headless 기본값이 꺼진다 — 그러면 첫 실행이 이메일 입력을 기다리며 멈춘다. 3장의 실행 줄은 `--server.headless true` 를 늘 붙인다 |

`.venv` 는 서피스에서 옮기지 않는다(OS·CPU 가 달라 쓸 수 없다). 로컬 데이터는 git 밖이라 서피스의 10-12 사본을 따로 옮겼다 —
`data/capa_simulation.duckdb`·`data/equipment_availability.duckdb`·`data/input/Core_Data.csv`·`data/input/RQ_DISPLAY_ORDER.csv`.
서피스를 지우면 이 WSL 사본이 하나뿐이다(그 뒤 서피스 앱에서 저장한 것은 7장). **합성 표본이고 실제 운영 데이터가
아니다**(`CLAUDE.md` 「로컬 데이터는 합성 표본이다」). `Core_Data.csv` 는 cp949 라 `grep`·`head`·Claude 의 Read 로 보면 한글이
깨진다 — 코드는 `config/data_contract.json` 의 인코딩으로 읽으니 다시 저장하지 않는다. 이 파일이 없으면
`scripts/generate_sample_core_data.py` 도 돌지 않는다(그 파일을 입력으로 받는다).

## 2. 명령 — Claude 안(샌드박스)에서도 같다

```bash
.venv/bin/python -m ruff format --check .
.venv/bin/python -m ruff check .
.venv/bin/python -m mypy
.venv/bin/python -m pytest
```

같은 네 줄의 PowerShell 판(`.\.venv\Scripts\python.exe -m …`)은 Windows 꼴이다(`docs/rules/02-runtime-and-verification.md` 「명령과 보조 스크립트」) — 사내가 배포 확인 때 치는 꼴은
런북 4-3 의 `uv run --no-sync python -m …` 이다.

- 실제 `aws` 왕복 시험(`tests/test_object_storage_real_aws.py`)은 `CAPA_TEST_AWS_BIN` 이 있을 때만 돈다 — 저장소 의존성에 넣지 않고 저장소 밖에 깐다.
  사용자가 tmux 에서 `uv venv --python 3.10.11 ~/projects/Deploy/worklog/tools/awscli-1.46.3` 뒤 `uv pip install --python ~/projects/Deploy/worklog/tools/awscli-1.46.3/bin/python awscli==1.46.3` 하고, 관문 앞에 `export CAPA_TEST_AWS_BIN=~/projects/Deploy/worklog/tools/awscli-1.46.3/bin/aws`.
- `.venv/bin/python` 을 쓴다. `python` 맨 명령은 WSL 에 없다(`python3` 는 3.14). uv 는 홈의 캐시(`~/.cache/uv`)에 쓰는데 샌드박스가
  막는다 — 캐시를 돌리지 않으면 `uv run` 은 물론 점검만 하는 `uv sync --check` 도 Read-only file system 으로 실패한다. 락과 `.venv` 가
  맞는지 볼 때는 `UV_CACHE_DIR=$TMPDIR/uvcache uv sync --frozen --check --offline --python 3.10.11` — 「Would make no changes」면
  맞다. 의존성을 바꿔 `uv sync`·`uv lock` 이 필요하면 사용자가 Claude 밖에서 친다. 락이 바뀐 뒤 맞추지 않으면 pytest 가 깔린 pandas · numpy 판으로
  알린다(`tests/test_requirements_export.py` — 사내 `bigdataquery` 가 받는 두 패키지다) — `uv sync --frozen --python 3.10.11` 로 맞춘다.
- **pytest 는 한 번에 다 돌려도 된다** — WSL 상한이 32GB 다. 10-13 샌드박스 첫 실행은 3147 통과 · 11 건너뜀 · 1 xfail, 11분 37초였다.
  건너뛴 11 은 Windows 전용 9(`tests/test_check_deploy_screens.py` 의 `skipif(sys.platform != "win32")`, 6장), 후보 브랜치 전용 1
  (`test_migration_parity`), uv 캐시 1(`test_requirements_export` — 위의 캐시 탓이고 `UV_CACHE_DIR=$TMPDIR/uvcache` 를 붙여 돌리면
  통과한다)이다. 리눅스에서만 도는 것은 `test_linux_containment_failure_stops_the_start`(`PR_SET_PDEATHSIG` 실패 경로, popen 가짜)
  하나다 — `/proc` 를 읽는 `_proc_commands` 는 어떤 테스트도 실제로 부르지 않는다. node 가 있으면(WSL 에는 있다) 입장 화면 장면
  테스트도 돈다.
- 테스트의 80여 파일이 `tmp_path` 로 임시 폴더에 쓴다. 샌드박스는 `/tmp` 자체를 막지만 `TMPDIR` 을 `/tmp/claude-<uid>`(이 PC 는
  `/tmp/claude-1000`)로 두므로 `tempfile`·`tmp_path` 는 그대로 돈다. **`TMPDIR` 이 비면 파이썬 `tempfile` 은 실패하지 않고 현재
  폴더 — 저장소 루트 — 로 내려간다**(`env -u TMPDIR .venv/bin/python -c 'import tempfile; print(tempfile.gettempdir())'` 가 저장소
  루트를 찍는다). 오류로는 드러나지 않으니 저장소 루트에 낯선 임시 파일이 쌓이면 `echo $TMPDIR` 로 보고, 비었으면 저장소 밖
  자리(샌드박스가 두던 `/tmp/claude-<uid>`)로 `export TMPDIR=…` 한다. 무시 목록인 `data/temp/` 아래는 그 자리도 막힐 때의 마지막 수단이다.
- 샌드박스는 세션마다 저장소 루트에 0바이트 읽기 전용 자리 파일 11개(`.bash_profile` `.bashrc` `.gitconfig` `.gitmodules` `.idea`
  `.mcp.json` `.profile` `.ripgreprc` `.vscode` `.zprofile` `.zshrc`)를 실제 디스크에 만든다. `.gitignore` 에 걸리지 않아(`.idea/`·
  `.vscode/` 는 디렉터리 규칙이다) 10-13 에 사용자가 `.git/info/exclude` 에 `/` 로 고정한 11줄을 넣었다(주석 「Claude Code 샌드박스
  자리표」). `.claude/` 아래에도 같은 꼴이 생기지만 `.gitignore` 의 `.claude/` 가 덮는다. 그래도 `git add -A`·`git add .` 는 쓰지 않고
  파일을 이름으로 올린다.
- `origin` 은 SSH(`git@github.com:ddigle/streamlit_Capa_Simulation.git`)다. 샌드박스가 `~/.ssh` 를 막아 샌드박스 안에서는 `git fetch`·
  `pull`·`ls-remote origin` 이 「Host key verification failed」로 실패한다 — `pull` 은 사용자가 Claude 밖 tmux 창에서 친다. 공개
  저장소라 원격을 보기만 할 때는 `git ls-remote https://github.com/ddigle/streamlit_Capa_Simulation.git` 가 된다.
- 샌드박스는 PID·네트워크 이름공간이 갈린다. 사용자가 tmux 에 띄운 앱(8501)은 `ps` 에 안 보이고 포트로도 닿지 않는다 — 떠 있는지는
  샌드박스에서 알 수 없다. DuckDB 잠금은 그래도 걸린다: 샌드박스 둘 사이에 시험하면 `duckdb.IOException … Conflicting lock is held
  in PID 0` 으로 막히고 잡은 PID 만 0 으로 찍힌다(10-13 확인).
- 샌드박스 셸은 프록시 중계(`socat` 둘)를 **명령과 같은 셸의 배경 작업**으로 띄워 둔다(`jobs -l` 이 둘을 보인다). 그래서 명령 안에서
  조각 여럿을 `( … ) &` 로 띄우고 맨 `wait` 로 기다리면 조각이 다 끝나도 돌아오지 않는다 — 끝나지 않는 중계까지 기다린다. 띄운 번호만
  기다리거나(`pids+=($!)` 뒤 `wait "${pids[@]}"`) 띄우고 기다리는 줄을 스크립트 파일로 따로 돌린다(그 셸에는 중계가 없다). 시험이 남긴
  자식 프로세스 탓이 아니다 — 전체 시험 8 조각을 시험마다 자손 프로세스 · 비데몬 스레드를 재며 돌려 남은 것이 없었다(2026-11-13). 사내
  PowerShell 의 `Wait-Process` 는 넘긴 프로세스만 기다려 이 일이 없다.

## 3. 앱 띄우기와 보기

앱 서버는 **사용자가 Claude 밖 tmux 창**(`Ctrl+b` → `c`)에서 띄운다. Claude 의 Bash 는 샌드박스 안이라 네트워크 이름공간이 갈려
거기서 띄운 서버에는 브라우저가 닿지 않는다(2장). Claude 가 화면을 확인할 때는 `streamlit.testing.v1.AppTest` 를 쓴다.

```bash
cd ~/projects/streamlit_project
.venv/bin/python -m streamlit run app.py --server.headless true --server.port 8501 --browser.serverAddress localhost
```

- `--browser.serverAddress localhost` 는 Streamlit 이 밖에 묻지 않게 한다. headless 이고 `server.address`·`browser.serverAddress` 를
  따로 주지 않으면 Streamlit 은 시작 배너의 External URL 을 찍으려 `checkip.amazonaws.com`(http, 안 되면 https)에 1초 제한으로 묻는다
  (`streamlit/web/bootstrap.py` 의 `_print_url` → `net_util.get_external_ip`). 이 플래그를 주면 묻지 않고 배너에 `URL: http://localhost:8501`
  한 줄만 찍힌다(10-13 확인). 기본값이 이미 `localhost` 라 그 밖의 동작은 그대로다. `.streamlit/config.toml` 에는 넣지 않는다 — 그
  파일은 사내로도 가서 사내 배너의 Network URL 줄이 사라진다. 사내 화면 확인 스크립트(`scripts/check_deploy_screens.py` 의
  `app_command`)는 `--server.address` 를 주므로 원래 묻지 않는다.
- 서피스에서 보려면 서피스 PowerShell 에 `ssh -N -L 8501:localhost:8501 desk` 를 열어 둔 채 `http://localhost:8501`.
  서피스 8501 앱이 아직 떠 있으면(7장 정리 전) 로컬 포트가 겹쳐 실패한다 — 그때는 `-L 8601:localhost:8501` 로 열고 `http://localhost:8601`.
- **포트는 늘 적는다.** 8501–8519 는 예약이고 에이전트의 시험 앱은 8700–8799 다(`docs/rules/14-parallel-development.md` 14-1). 포트를 빼면 Streamlit 이
  찬 포트를 피해 다음 번호로 조용히 옮겨 뜬다.

## 4. 푸시 — 사용자, 처음 한 번

샌드박스는 `~/.ssh`·`~/.config/gh` 를 막는다. `git push` 는 Claude 가 확인을 받은 뒤 샌드박스 밖에서 돌리지만, 그러려면 WSL 에
GitHub 인증이 있어야 한다. WSL 일반 셸에서 둘 중 하나.

- SSH 키: `ssh-keygen -t ed25519` → `cat ~/.ssh/id_ed25519.pub` 를 GitHub → Settings → SSH keys 에 붙인다 →
  `git remote set-url origin git@github.com:ddigle/streamlit_Capa_Simulation.git`.
- gh: `sudo apt install gh` → `gh auth login`.

## 5. 사내 배포 — WSL 에서 빌드해 서피스로 넘기고 메일은 사용자가 보낸다

2026-10-13 사용자 결정. ZIP 빌드·확인·태그·나누기·서피스 전달까지 WSL Claude 가 하고, 메일 발송만 사람 손에 남는다 — Claude Code 의
Chrome 연동은 WSL 을 지원하지 않아(공식 문서) WSL Claude 는 메일을 보낼 수 없다. **서피스 Claude 세션은 배포에 쓰지 않는다** —
서피스 Claude in Chrome 으로 Outlook 웹 메일을 보내던 절차는 예비로만 남는다. 메일 규격(보낸 사람·받는 사람·제목 = 붙인 파일 이름
`<STAMP>.zip` · 조각이면 `<STAMP>.zip.001` …·본문 한 줄 — 조각이면 그 아래에 빌더가 쓴 본문 파일 `<STAMP>.zip.mail.txt`(사내 합치기 두 줄과
ZIP 전체 sha256)를 통째로 붙인다)은 지난 배포 메일과 같고, **주소와 첨부 한도는 이 공개 저장소에 적지 않는다** — WSL Claude 가 보고 끝에 적는다(에이전트 메모리).
10-13 에 `bfe9a10` 을 WSL 에서 다시 빌드(뒤 태그를 지운 복제)해 직전 배포 상태 흉내 저장소에 적용하니 적용기 출력이
`변경 추가 13 · 수정 143` · 해시 602/602 로 서피스에서 잰 런북 값과 같았다.

**두 자리.**

- **ZIP 은 `~/projects/Deploy/` 에 만든다** — 저장소 밖, 사내 리뷰를 받는 `~/projects/Review/` 옆. 저장소 안 `data/output/` 은 무시
  목록이지만 저장소를 다시 받으면 함께 사라지고 앱 산출물과 섞인다. 보낸 ZIP 은 여기 쌓아 둔다. 샌드박스는 저장소와 `$TMPDIR` 밖에
  쓰지 못하므로 사용자 설정 `sandbox.filesystem.allowWrite` 에 이 폴더가 있어야 한다(10-13 에 폴더를 만들고 허용을 넣었다 — 실행 중인 세션에 바로 먹었다) — 없으면 빌더가
  `Read-only file system` 으로 멈춘다. 그때는 우회하지 않고 사용자에게 알린다.
- **서피스 받는 자리는 `C:\Dev\update_publishing`** 이다(10-13 서피스 세션이 세팅·시험). WSL `~/.ssh/config` 의 `Host surface` 가 배포
  전용 키로 붙고, 서피스 sshd 는 키 로그인·Tailscale 대역만 받으며 이 키로는 그 폴더에 갇힌 sftp 만 된다(셸·포워딩 없음 — 도착·`whoami`
  거부·`cd ..` 거부까지 시험). 그래서 `scp <보낼 파일> surface:` 가 그 폴더에 바로 놓는다. `~/.ssh` 와 Tailscale 주소를 쓰므로 **샌드박스
  밖에서만** 돈다 — 배포마다 승인 한 번.

차례 — 사용자가 배포하라고 할 때.

1. **런북 7장 값 채우기 → 4관문 → 커밋 → `main` 푸시** (WSL Claude)
   1. 이번에 실을 변경과 자리표(`<STAMP>`·`{APPLY_FACTS}`)가 든 런북 7장 초안을 먼저 커밋한다 — 송장의 변경 목록은 직전 태그에서
      HEAD 까지의 git diff 라 커밋하지 않은 수정은 세지 않는다.
   2. stamp(`YYYYMMDDHHMM`, KST — `date +%Y%m%d%H%M`)를 정해 `<STAMP>` 를 채운다.
   3. 흉내 저장소로 수치를 잰다. 자리는 `$TMPDIR` 아래이고(샌드박스 쓰기 범위, 세션끼리 공용이라 이름에 stamp 를 붙인다), 사내처럼
      적용 기록을 둔다.

      ```bash
      P=<직전 stamp>; M=$TMPDIR/mock-<STAMP>
      git clone -q --no-hardlinks . $M && git -C $M checkout -q -B mock deploy/$P && mkdir -p $M/.deploy
      printf '{"stamp": "%s", "commit": "%s"}\n' $P $(git rev-parse deploy/$P) > $M/.deploy/applied.json
      git -C $M add .deploy/applied.json && git -C $M commit -qm "deploy: $P ($(git rev-parse --short=7 deploy/$P))"
      ```

      적용 기록(`.deploy/applied.json` — 사내 전용 자리라 어느 태그에도 없어 폴더부터 만든다)을 커밋해 두면 적용기의 「건너뛴 배포」
      검사가 사내처럼 돈다. 제목을 사내 적용기 꼴(`deploy: …`)로 두면 런북 1-6 의 `--grep='^deploy: '` 도 이 커밋을 찾아, 사내 `temp:` 커밋을 흉내 낼 때 1-6 출력까지 사내처럼 선다. 런북의 `{APPLY_FACTS}` 를 잠깐 다른 표식으로 바꿔 저장소 루트에서
      `.venv/bin/python scripts/build_deploy_package.py --out $TMPDIR/trial --stamp <STAMP> --no-tag` →
      `.venv/bin/python $M/scripts/apply_deploy_package.py $TMPDIR/trial/<STAMP>.zip`(흉내 저장소에는 `.venv` 가 없고 `uv run` 은
      샌드박스에서 막힌다). 시험 빌드는 커밋·푸시 전이라 빌더가 「시험 빌드(--no-tag)라 멈추지 않습니다」 와 수정·앞선 커밋을 찍는다 —
      정상이다. 시험 ZIP 을 만든 뒤 표식은 `{APPLY_FACTS}` 로 되돌린다 — 빌더는 이 둘만 보므로 다른 표식이 남으면 막지 못한다.
   4. 런북 수치는 적용기 출력 그대로 옮긴다 — `변경` 줄·`지움`·대조 블록의 개수·`대조 N/N 해시 일치`. mypy 파일 수는 4관문 끝줄에서.
      런북 7장이 `deploy:` 커밋 파일 수를 물으면(줄끝 확인) 흉내 저장소에서 `git show --stat --format= HEAD` 끝줄로 잰다.
      흉내 저장소를 `git diff` 로 세면 송장과 기준이 달라진다(적용 기록이 없으면 `A .deploy/applied.json` 이 하나 더 나온다).
   5. 런북을 채우고 4관문 → `.venv/bin/python scripts/check_deploy_screens.py --list` 가 런북 7장 A 표와 같은 줄인지 → 커밋 →
      확인을 받아 `git push origin main`(샌드박스 밖 — 4장). 빌더도 7장 압축본 기대 `A n = 기록 n + 미기록 0 + 안함 0` 의 n 과
      스크립트 항목 수를 견주어 다르면 시험 빌드부터 멈춘다(키 차례는 `--list` 로 사람이 본다).
2. **깨끗한 트리에서 빌드 → 확인 → 태그 푸시** (WSL Claude)

   ```bash
   .venv/bin/python scripts/build_deploy_package.py --out ~/projects/Deploy --stamp <STAMP>
   ```

   빌더는 먼저 「추적 파일에 커밋하지 않은 수정이 없다」·「HEAD 가 `origin/main` 과 같다」를 보고 어기면 ZIP 도 태그도 만들지 않고
   멈춘다 — 목록은 `git ls-files` 에서 오고 내용은 작업 트리에서 읽어, 어기면 송장의 커밋과 ZIP 내용이 어긋난다. `origin/main` 은
   샌드박스가 fetch 하지 못해 마지막 푸시·pull 때 값이다. 같은 stamp 의 태그 `deploy/<STAMP>` 가 이미 있어도 ZIP 을 쓰기 전에
   `… 태그가 이미 있습니다` 로 멈춘다 — 그 ZIP 을 다시 보낼 때는 다시 만들지 않고, 고쳐 다시 만들 때는 `git tag -d` 뒤에 만든다.
   출력에 `태그 deploy/<STAMP>` 와 `직전 <직전 stamp> 대비` 가 찍혔는지 본다 — `남기지 못했습니다` 가 보이면 멈추고 그 이유를
   고친 뒤 다시 만든다(직전 배포는 이번 stamp 보다 앞선 태그 가운데 마지막이다). 추적하지 않는 파일이 `알림` 으로 찍히면
   실을 것이 빠졌는지 본다(ZIP 에 실리지 않는다). 그다음 셋을 본다.

   1. ZIP 자체 — `Z=~/projects/Deploy/<STAMP>.zip; .venv/bin/python -m zipfile -t $Z; sha256sum $Z; stat -c %s $Z`. 첫 명령은 깨진 항목이
      있어도 종료 코드 0 으로 「Done testing」을 찍으므로 **그 한 줄만** 나와야 한다(`corrupted` 줄이 없어야 한다). sha256 과 크기는
      보고·발송 기록에 적는다.
   2. 직전 배포와 목록 비교 — 이름으로 견준다. `>` 는 이번에 더한 것, `<` 는 지운 것이고, 런북 7장 「이 ZIP 이 싣는 것」·송장의 추가·삭제와
      맞아야 한다.

      ```bash
      diff <(git ls-tree -r --name-only deploy/<직전 stamp>) <(.venv/bin/python -c "import sys,zipfile; print('\n'.join(sorted(n for n in zipfile.ZipFile(sys.argv[1]).namelist() if n != 'DEPLOY_MANIFEST.json')))" $Z)
      ```

      그다음 위 1단계 3) 과 같은 꼴로 **새** 흉내 저장소(`M=$TMPDIR/final-<STAMP>`)를 만들어 최종 ZIP 을 적용한다. 적용기의 `변경` 줄·
      `지움`·대조 블록의 개수·`대조 N/N 해시 일치` 가 런북 값과 같아야 한다(적용기는 이름을 몇 개까지만 찍으므로 이름은 위 diff 로 본다).
   3. ZIP 내용 = 푸시한 커밋 — 그 흉내 저장소에서 `git -C $M diff --stat <HEAD 커밋> -- . ':(exclude).deploy' 2>&1` 이 아무것도 찍지
      않아야 한다(`<HEAD 커밋>` 은 저장소 루트의 `git rev-parse HEAD`). git 은 줄끝을 맞춘 뒤 견주므로 줄끝만 다르면 diff 가 아니라
      `CRLF will be replaced` 경고로만 나온다 — 그래서 `2>&1` 로 함께 본다.

   어긋나면 태그를 올리기 전이므로 `git tag -d deploy/<STAMP>` → 고쳐 커밋·푸시 → 다시 빌드한다. 맞으면 확인을 받아
   `git push origin deploy/<STAMP>`(샌드박스 밖). `--tags` 는 쓰지 않는다 — 남은 시험 태그가 함께 올라간다.
3. **배포 커밋의 CI 결론을 본다 — 서피스로 넘기기 전에** (WSL Claude, 샌드박스 안 — 2026-11-12 사용자 답 「빌드 뒤 · 서피스 전달 전」)

   1단계에서 `main` 에 푸시한 배포 커밋의 GitHub Actions 판(`verify`)을 인증 없는 공개 API 로 읽는다 — 결론은 읽히고 로그는
   관리자 권한이라 세션이 읽지 못한다. 판은 약 23분 걸려 2단계 빌드 · 확인을 하는 동안 대개 끝난다. **그사이 `main` 에 다른 커밋을
   올리지 않는다** — `ci.yml` 의 `concurrency`(`cancel-in-progress`)가 같은 브랜치의 앞 판을 취소해 배포 커밋의 결론이 사라진다(태그
   푸시는 판을 띄우지 않는다).

   ```bash
   R=$(git remote get-url origin | sed -E 's#^.*github\.com[:/]##; s#\.git$##'); S=$(git rev-parse HEAD)
   curl -s "https://api.github.com/repos/$R/actions/runs?head_sha=$S&event=push" | .venv/bin/python -c "import json,sys; [print(r['id'], r['status'], r['conclusion']) for r in json.load(sys.stdin)['workflow_runs']]"
   curl -s "https://api.github.com/repos/$R/actions/runs/<id>/jobs?per_page=100" | .venv/bin/python -c "import json,sys; [print(j['id'], j['name'], j['status'], j['conclusion']) for j in json.load(sys.stdin)['jobs']]"
   ```

   첫 줄이 찍은 판 `id` 를 둘째 줄 `<id>` 에 넣는다. **판이 아니라 작업마다 본다** — 어느 조각이 빨간지는 작업 줄에만 있다. `status` 가
   `completed` 가 아니면(`queued` · `in_progress`) 기다렸다 다시 읽는다. `cancelled` 는 판정이 없다 — 그사이 `main` 에 올린 것이
   있는지 보고 사용자에게 알린다. 모든 작업이 `success` 면 다음 단계로 간다. `failure` 인 작업(`verify (k)` · `verify-result` ·
   `windows-pytest (k)`)이 있으면 **서피스로 넘기기 전에** 사용자에게 작업 이름을 알린다 — 실패한 시험 이름 · 까닭 첫 줄은
   그 작업의 공개 주석에 있다(`https://api.github.com/repos/$R/check-runs/<작업 id>/annotations` — 작업 id 는 둘째 줄이 맨 앞에 찍는 수). 넘길지는 사용자가 정한다.
4. **나눠서 서피스로 넘긴다** (WSL Claude — 나누기는 샌드박스 안, scp 는 밖에서 승인 한 번)

   큰 ZIP 은 같은 ZIP 을 바이트째 나눈 조각으로 한 통에 하나씩 보낸다(2026-12-02 배포 점검 보드 D1 — 결정 기록 「운영·배포」).
   ZIP 내용 · 송장 · 태그 · 사내 적용기는 그대로이고, 사내는 조각을 한 줄로 이어 해시를 맞댄 뒤 지금처럼 적용한다(런북 2-1).
   **나눌지 · 몇 조각인지는 빌더가 크기로 정한다** — 사람이 메일 한도와 견주어 가르지 않고 아래 첫 줄을 늘 친다(메일 한도 수 자체는
   주소와 같은 자리 — 에이전트 메모리 — 에 두고 저장소에 적지 않는다). 첫 줄이 `나눔 없음` 을 찍으면 조각 · 본문 파일이 없으니
   아래 `<STAMP>.zip.*` 를 `<STAMP>.zip` 으로 읽는다.

   ```bash
   .venv/bin/python scripts/build_deploy_package.py --split ~/projects/Deploy/<STAMP>.zip
   scp ~/projects/Deploy/<STAMP>.zip.* surface: && sftp -b - surface <<< 'ls -l <STAMP>.zip.*'
   ```

   첫 줄은 2단계에서 확인한 그 ZIP 을 읽기만 한다(다시 만들지 않는다 — 태그가 이미 있고, 다시 만들면 송장 `built_at` 이 바뀌어 바이트가
   달라진다). 곁에 `<STAMP>.zip.001` · `<STAMP>.zip.002` … 를 쓰고 다시 읽어 이은 해시가 ZIP 과 같은지 본 뒤 ZIP · 조각마다 크기와 sha256,
   사내에서 칠 두 줄(`사내` 로 시작하는 줄 — `cmd /c copy /y /b …` · `(Get-FileHash …).Hash`)을 찍는다. 같은 자리에 모든 통 공통 메일
   본문 파일 `<STAMP>.zip.mail.txt`(그 두 줄 · 끝 줄 ZIP sha256 — CRLF 라 서피스 메모장에서 그대로 열린다)도 쓰고 `본문` 줄에 경로를
   찍는다 — 둘째 줄의 `<STAMP>.zip.*` 가 조각과 함께 넘긴다. 조각 수는 조각마다 지난 배포에서 한 통으로
   보낸 조각 크기(빌더 `MAX_PIECE_BYTES`) 이하가 되는 가장 적은 수이고, ZIP 이 그 이하면 나누지 않고 `나눔 없음` 만 찍는다(그때는
   `<STAMP>.zip` 한 통). `--parts N` 이 그 수를 덮는다. 같은 ZIP 의 지난 조각이나 본문 파일이 남아 있으면 나누지 않는 판이어도 쓰기 전에
   멈춘다(옛 `.003` 이 새 두 조각 곁에 남으면 사내가 셋을 잇고, 옛 본문 파일은 옛 조각 수의 줄을 싣는다. 나누지 않는 판이면 둘째 줄
   `scp` 가 옛 조각 · 본문 파일을 함께 넘긴다) — 지운 뒤 다시 친다. `ls -l` 에 본문 파일이 있고 조각 크기가 첫 줄이 찍은 조각 크기와 같은지 본다(한
   통이면 위 2단계 1) 의 `stat` 값과). 서피스 OpenSSH 가 양자 내성 키 교환을 몰라 접속마다 `** WARNING: connection is not using a post-quantum key exchange algorithm.`
   석 줄이 찍힌다 — 실패가 아니다. 그다음 보고 끝에 ZIP 이름·크기·sha256 과 메일 규격(보낸 사람·받는 사람·제목 `<STAMP>.zip`·본문
   한 줄)을 적어 넘긴다. 조각이면 조각 이름 · 크기와 본문 파일 이름을 더하고 제목은 붙인 조각 이름이며, 본문은 모든 통이 한 줄 아래에
   서피스 받는 자리의 `<STAMP>.zip.mail.txt` 를 통째로 붙인 것이다(5) — 합치기 줄은 조각 둘이면 80자 안팎(넷이면 120자 안팎)이라
   터미널 화면에서 복사하면 줄바꿈에 끊길 수 있어, 보고에는 그 줄을 붙일 본문으로 옮겨 적지 않고 파일 이름을 적는다. 사용자가 사내 PC 에서 메일을 받아 그 두 줄을
   손으로 치지 않고 복사해 붙인다. **처음 조각으로 보내는 배포는 사내 트리의 런북이 직전 판이라 합치기를 모른다**(합치기를 적은 런북은 합칠
   ZIP 안에 있다) — 그 배포는 사용자가 사내 에이전트에게 ZIP 경로를 알리기 전에 사내 PC 에서 아래 차례로 먼저 합친다. 보고 끝에도 이 차례를
   그대로 붙인다.

   1. 조각 메일의 조각을 모두 한 폴더에 내려받는다(같은 이름이 남아 있으면 브라우저가 이름에 ` (1)` 을 붙이므로 옛 조각은 먼저 지운다).
   2. 탐색기로 그 폴더를 열어 주소 칸에 `powershell` 을 치면 그 폴더에서 PowerShell 창이 열린다.
   3. 메일 본문의 두 줄(`cmd /c copy /y /b …` · `(Get-FileHash …).Hash`)을 그대로 복사해 그 창에 붙인다 — 손으로 치지 않는다.
   4. 붙인 둘째 줄(`Get-FileHash`)이 찍은 64자를 본문 끝 줄(ZIP sha256)과 맞댄다 — 대소문자는 가리지 않는다. 다르면 조각을 지우고
      다시 내려받아 2 부터 다시 하고, 그래도 다르면 적용하지 않고 WSL Claude 에게 알린다.
   5. 같으면 그 폴더의 `<STAMP>.zip` 경로를 사내 에이전트에게 알린다 — 그다음은 지금처럼 런북 2-1 의 ZIP 경로부터다.

   그다음 배포부터는 런북 2-1 이 같은 본문 두 줄을 가리킨다.
5. **사용자** — 서피스 Chrome 의 Outlook 웹 작성창(`outlook.live.com/mail/0/deeplink/compose`)에서 보낸 사람을
   outlook.com 별칭으로 고르고 `C:\Dev\update_publishing\<STAMP>.zip.001` 을 붙여 보낸 뒤, 조각마다 새 작성창에서 같은 꼴로
   `.002` · `.003` … 을 붙여 한 통씩 더 보낸다 — 제목은 붙인 조각 이름, 본문은 모든 통이 4 가 적어 넘긴 한 줄을 쓰고 그 아래에 같은
   자리의 `<STAMP>.zip.mail.txt` 를
   메모장에서 열어 통째로 복사해 붙인다(합치기 두 줄 · ZIP sha256 — 터미널 화면에서 복사하지 않는다. 나누지 않은 배포는
   `<STAMP>.zip` 한 통에 본문 한 줄). 첫 발송에서 조각 메일이 사내에 닿지 않으면(막힘 · 되돌아옴) 사용자가 WSL Claude 에게 알리고 다른
   길을 정한다. 서피스 Outlook 앱에는 보낼 별칭이 뜨지 않는다.
6. **WSL Claude** — 사용자가 「보냈다」고 하면 HANDOFF 에 발송(시각·stamp·커밋·크기·조각 수)을 적고 `docs/TODO.md` 의 「다음 배포」
   항목을 닫아(지워) 커밋한다 — 실은 것의 기록은 그 커밋 메시지와 런북 7장이다. 이 기록 커밋은 다음 푸시 때 함께
   올린다(확인 뒤).

**첫 WSL 빌드의 줄끝.** 서피스에서 만든 ZIP 은 디스크의 CRLF 를 그대로 실었다(`202610081500` 은 63개 — git 이력의 `docs/TODO.md` 그 배포
기록(커밋 `367ca01`), `202610120655` 는 57개 — 10-13 서피스 받는 자리에서 받아 와 태그 블롭과 견준 수). 블롭은 LF 이고 서피스 작업 트리만 CRLF 였다. WSL 작업 트리는 `.gitattributes` 의
`* text=auto eol=lf` 대로 LF 라(`*.ps1` 만 CRLF) 첫 WSL ZIP 은 그 파일들을 내용은 같고 줄끝만 LF 로 싣는다. 10-13 에 흉내 저장소로
쟀다 — `bfe9a10` 의 WSL 빌드를 `202610081500` 상태 흉내 저장소에 적용하되, 사내 작업 트리를 흉내 내 텍스트 파일 584개(상한)를
CRLF 로 바꾸고 `git add` 로 인덱스를 새로 고쳐(사내 적용기가 서피스 ZIP 을 풀고 커밋한 뒤와 같은 상태) 두어도 적용기의 `변경`·`지움`·「사내에 없는 파일」·`대조 N/N` 이 LF 대조군과 같았고(추가 13 · 수정 143 · 지움 없음 ·
13 · 602/602), `core.autocrlf true` 여도 같았다. 송장의 `changes` 는 사외 블롭끼리, 지움·대조 블록은 경로 목록끼리 견주고 해시는
ZIP 바이트를 쓴 뒤 재기 때문이다. **그래서 런북 7장 기대값은 고치지 않는다.** 달라지는 경우는 하나다 — 사내 인덱스에 CRLF 가
든 블롭이 있으면(`git ls-files --eol` 의 `i/crlf`·`i/mixed`) 그 파일들이 줄끝만 바뀐 채 `deploy:` 커밋에 함께 실린다(같은 실험에서
그 584개와 `scripts/new_worktree.ps1` 까지 585개를 CRLF 블롭으로 커밋해 두니 커밋 파일이 157 → 598). `.gitattributes` 가 첫 커밋부터
있어 처음 `git add` 때 모두 LF 로 들어갔을 것이라 사내는 0 이어야 하지만 — 명시 `text` 경로는 다시 add 하면 정규화되고 `text=auto`
경로(`.sql` 등)는 인덱스에 CRLF 가 있으면 그대로 남는다 — 사외에서 볼 수 없으니, **첫 WSL ZIP 의 7장에 한 번** 적용 전
`(git ls-files --eol | Select-String 'i/(crlf|mixed)').Count`(기대 0)와 적용 뒤 `deploy:` 커밋 파일 수(`git show --stat --format= HEAD`
끝줄, 기대 = 흉내 저장소에서 같은 명령으로 잰 수)를 결과 꼴에 넣고, 「줄끝만 바뀐 파일이 커밋에 끼면 결함이 아니다 — 수만
적는다」를 런북 3장(적용 뒤 읽는 법) 꼴의 한 줄로 그 7장에 단다.

**되돌림 판 — 마이그레이션을 실은 판을 거둘 때**(2026-11-24 사용자 결정 — 정식판 마감 2번 B 권장안 · 묶음 물음 Q3 (가), 처음 쓸 판은
정식판 1.0). 앞 배포 ZIP 을 그대로 다시 보내는 길은 없다 — 사내 적용기가 앞 stamp 를 멈추고, 운영 서버(C-DEP)는 받은 데이터 판이 코드보다
새로우면 앱을 띄우지 않는다(런북 4-2 — 앞 ZIP 을 그대로 다시 적용하는 길은 없고, 마이그레이션을 실은 판을 거둘 길은 「되돌림 판」 하나다). 거둘 판(아래 「새 판」)을 물리는 길은 **직전 배포 트리에 새 stamp 를
붙인 ZIP(되돌림 판)** 과 **새 판 CI/CD 앞에 지켜 둔 정본 세대로의 `rollback`** 을 함께 쓰는 것 하나다. 이 절차는 코드로 따라간 뒤
2026-11-25 에 저장소 밖에서 한 번 연습했다(흉내 저장소 · 가짜 S3 · 합성 표본 — 아래 「연습」). 끝까지 되돌린 날은 아직 없다.

**물러서는 차례 — 되돌림 판은 마지막이다.** 새 판이 잘못되면 위에서부터 고른다.

1. **끄는 스위치** — 그 판이 둔 끄개를 C-DEP 환경변수 표에 넣고 CI/CD(1.0 이면 실린 것만 — `CAPA_BDQ_CUSTOM_SOURCE` · `CAPA_EDITOR_SCOPES`).
   데이터를 잃지 않고 분 단위다.
2. **고쳐 나아가기** — 고친 새 판(1.0.x) ZIP. 데이터를 잃지 않는다. 새 판이 처음 실은 마이그레이션의 SQL 글은 고치지 않는다(아래 「정본 개발 에이전트」 차례 3).
3. **되돌림 판** — 새 stamp 되돌림 ZIP + 지킨 세대 `rollback`. 지킴 기한(기본 30일 — `docs/objectstore_setup.md` 7장 「세대 지킴」) 안에서만
   된다. **되돌리면 새 판 CI/CD 뒤 C-DEP 에 저장한 것은 모두 사라진다** — 두 DB 에 쓴 시나리오 · 리비전 · 공식 지정 · 자동 갱신이 낸 공식버전 ·
   설비 · Space · 부대공정 판과 새 판이 새로 받는 표 모두다. 그래서 새 판의 7장이 이것을 미리 알리고(7-7), 부대공정 첫 판 같은 큰 쓰기는 새
   판 확인이 끝난 뒤 차례로 둔다.

**막는 곳마다 — 왜 이 길만 서나.**

| 막는 곳 | 근거 | 되돌림에서 |
|---|---|---|
| 옛 stamp | `scripts/apply_deploy_package.py` — 적용 기록 이하 stamp 는 「이미 적용했습니다」 · 「… 과거입니다」 로 멈춘다. 송장의 `previous_commit` 이 사내 적용 기록과 달라도 `알림` 뿐이다 | 새 stamp 면 지난다. 직전 ZIP 을 그대로 다시 보내는 길만 막힌다 |
| ZIP 이 트리를 정한다 | 같은 파일 `plan_removals` · `PRESERVED_PREFIXES` — ZIP 에 없는 추적 파일은 지우고 `review/` · `.deploy/` · `.claude/` · `modules/` · 무시 목록의 운영 데이터는 남긴다 | 새 판에만 있는 파일이 지워져 사내 트리가 직전 판으로 돌아간다. 모듈 · 리뷰는 남는다 |
| 빌더 | `scripts/build_deploy_package.py` — 커밋하지 않은 수정 없음 · HEAD = `origin/main` · 7장 stamp 선언 = `--stamp` · 7장 `A n` = `check_deploy_screens.py` 항목 수 · 같은 stamp 태그 없음 | 되돌림 커밋을 `main` 에 올리고 새 stamp 로 빌드하면 지난다. 직전 배포는 새 판 태그라 송장의 변경 목록은 새 판 → 되돌림이다 |
| 앱 판 < 데이터 판 | `object_sync_engine.py` 받기 판정(`schema_newer` — 진단 「DB 판이 코드보다 새로움」, 임시 화면 「앱 판이 데이터보다 오래됐습니다」) · `scripts/container_start.py` `BOOT_HUMAN_BACKOFF_SECONDS`(300초마다 다시 봄) | 막는 곳이 아니라 옛 코드가 새 판 데이터를 고치는 길을 막는 안전 장치다. `rollback` 으로 지킨 세대를 HEAD 로 내면 다음 시도(늦어도 300초)에 받는다 |
| 마이그레이션 체크섬 | AGENTS 「SQL 마이그레이션」 · `tests/test_migration_checksums.py` — 적용된 번호의 글이 바뀌면 시작하지 못한다 | 되돌릴 때는 물지 않는다(옛 코드는 새 번호를 모르고 위 판 대조가 먼저 막는다). **다시 나아갈 때** 문다 — 새 판의 1-3 백업 · 6-3 사본 · 개발 DB 에 그 번호가 이미 걸렸으니 1.0.x 는 그 글을 고치지 않고 다음 번호로 고친다 |
| 포인터 꼴 | `services/object_storage_manifest.py` `pointer_from_json` — 스키마 2 · 정해진 origin 이 아니면 거절 | 새 판이 포인터 꼴을 바꾸지 않아야 옛 도구의 `generations` · `rollback` 과 옛 pod 의 받기가 같은 버킷을 읽는다. 지킴 표지도 포인터 밖이다 |
| 모듈 | `module_api.py` · `module_runtime.py` · `scripts/check_module.py` · `scripts/module_check_rules.py` | 새 판이 이 넷을 고치지 않았으면(직전 태그와 diff 로 본다) 모듈 코드 · `data/modules/` · 버킷 `modules/` 는 되돌림과 상관없다 |
| 감사 기록 | `audit/events.py` `label_of`(모르는 사건은 원래 이름) · `components/audit_log_view.py`(모르는 상세 키는 그대로) | 옛 코드는 새 판 사건을 원래 이름으로 보인다. 막지 않는다. `audit/` 는 세대 밖이다 |
| 사내 PC 옛 코드 × 새 DB | 알림 `GL-02`(시뮬레이션) · `GL-06`(설비) — DB 판이 코드보다 새로움 | 사내 PC `data\` 에는 새 판 마이그레이션이 걸려 있어 옛 코드가 경고를 내고, 새 판이 바꾼 칸 계약에 걸리는 저장은 멈출 수 있다. 정본이 아니니 새 판 적용 직전의 1-3 백업으로 놓는다(아래 「되돌림 판 7장」) |
| 의존성 | `pyproject.toml` · `uv.lock` | 새 판이 바꾸지 않았으면 되돌림에 4-1 · 이미지 차이가 없다. 바꿨으면 되돌림 7장에 4-1 을 싣는다 |

**되감지 않는 것**(세대 밖 — 되돌린 뒤에도 새 판 때 그대로다): 접속 명단 · 등급(`access/`), 감사(`audit/`), 자동 로그인 계정(`secrets/`),
모듈(`modules/`), S3 Drive 부대공정 파일(`extra_process/`), 텃밭마을 저장(`community/`), C-DEP 환경변수 표. 새 판이 더한 환경변수(1.0 이면 실린 것만 — `CAPA_BDQ_CUSTOM_TABLE` ·
`CAPA_BDQ_LOGIN_LIGHT` 와 끄개 `CAPA_BDQ_CUSTOM_SOURCE` · `CAPA_EDITOR_SCOPES`)는 옛 코드가 읽지 않으니 지우지 않고 둔다. **다만 다시 나아갈 때
넣어 둔 끄개가 남아 있으면 1.0.x 도 꺼진 채 뜬다** — 그래서 1.0.x 7장 맨 앞 줄은 「넣어 둔 끄개를 걷고 CI/CD」 다(1.0 이 첫 CI/CD 부터 넣은
`CAPA_BDQ_LOGIN_LIGHT` 는 빼고 — 걷는 때는 그 판 런북이 따로 정한다). 부대공정 첫 판을 새 판 뒤에
넣었으면 되돌린 DB 에는 그 판이 없고 S3 Drive 파일만 남는다.

**새 판의 7장이 미리 실을 것** — 되돌릴 날에는 이 셋이 이미 있어야 한다. CI/CD 앞 `keep --head` 한 줄과 압축본 `지킴` 줄(그 끝 줄을 그대로 —
seq · 두 멤버 번호 · 두 판 · 기한, `docs/objectstore_setup.md` 7장 「세대 지킴」), 압축본 `데이터변화` 의 `백업 <폴더>`(새 판 적용 직전 1-3
백업 — 시켜야 적힌다), 7-7 의 되돌림 알림(지킴이 선 뒤 30일 안에는 되돌릴 수 있지만 되돌리면 새 판 뒤 저장이 사라진다).

**먼저 가른다 — 새 판 뒤 올라간 저장이 있었나.** 지킨 세대의 seq · 멤버 번호는 새 판 리뷰 압축본의 `지킴` 줄에서 읽는다 — 되돌림 ZIP 을
적용한 사내 PC 의 옛 도구는 지킴을 모르고 그 `generations` 에는 지킴 표시가 없다. 그 리뷰가 `지킴펜스 ng; 다시 …` 였으면 `다시` 뒤의 다시
지킨 `keep --seq` 끝 줄을 쓴다(CI/CD 뒤 대조가 어긋나 펜스 seq 를 다시 지킨 것 — CI/CD 직전의 마지막 데이터다. 런북 6-4 「세대 되돌리기」 ·
`docs/objectstore_setup.md` 7장과 같다). 첫 지킴 줄과 맞대면 새 판 뒤 저장이 없어도 저장있음으로 가고, 첫 지킴 seq 로 되돌려 지킨 뒤 ·
CI/CD 앞에 낀 저장을 잃는다 — 이 문서에서 「`지킴` 줄」 은 모두 이 줄이다. 옛 도구 `generations --limit 200` 의 HEAD 줄 두 멤버 번호
(`시뮬레이션 s · 가용설비 e` — 옛 도구가 찍는 꼴)가 `지킴` 줄의 `멤버 S<s> E<e>` 와 같으면 새 판 뒤 올라간 저장이 없다(시작 펜스만 쌓였다) — 데이터는 되돌리지 않고
코드만 되돌린다. 마이그레이션만으로는 세대가 오르지 않는다 — 올릴 것 표시(`sync_state.mark_dirty`)는 두 저장소의 쓰기 트랜잭션에서만 서고
마이그레이션 실행기는 부르지 않는다. 연습에서 봤다 — 새 판 코드가 두 DB 에 마이그레이션을 걸고 `app.py` 한 회차로 HOME 까지 그려도
변경 표지 · `status` 판정이 그대로였다(본 범위는 그것뿐이다 — 설비 화면 · 다른 화면 · 동기화 일꾼 · 자동 갱신 예약은 돌리지 않았고, 자동
갱신이 공식버전을 내면 그것은 저장이라 저장있음 갈래로 간다). 새 판 마이그레이션은 그 pod 의 로컬 파일에만 걸렸다가 CI/CD 로
사라진다. 다르면 지킨 세대로 `rollback` 한다(아래 「되돌림 판 7장」 차례 3).

**정본 개발 에이전트(WSL Claude) — 되돌림 판 만들기.**

1. `main` 에 되돌림 커밋 하나를 만든다. 트리는 직전 배포 태그(새 판 바로 앞 판)와 같게 한다 — `git read-tree -u --reset deploy/<직전 stamp>` 는
   인덱스와 작업 트리를 그 태그로 맞추고 새 판에만 있는 추적 파일도 지운다(추적하지 않는 파일은 그대로). 그 위에 셋만 얹는다.
   - **런북 7장 — 직전 판 7장을 통째로 되돌림 7장(아래 「되돌림 판 7장」)으로 갈아 쓴다.** stamp 선언 · 7-0 차례만 고쳐서는 서지 않는다 —
     직전 판 트리의 문서 시험이 그 7장 글(화면 확인 A 표 · B 항목 · 「옛 자리 → 새 자리」 표 · 7-8 문단 · Opus 구간 표지 등)을 붙든다. 또 선언만
     바꾸면 그 판 stamp 가 일곱 곳 더 남는다 — 리뷰 파일 이름 둘 · 카드 「배포 <stamp>」 둘 · 7-0 「먼저」 · 0 줄 · 8-1 「적용 배포」. 빌더
     (`--no-tag`)도 문서 시험도 그것을 잡지 못해 사내 에이전트가 앞 판 리뷰 이름을 다시 쓰는 길이 열린다. 견본과 끼우는 스크립트는 저장소 밖
     작업 기록 `~/projects/Deploy/worklog/next-1124/revert-runbook-draft.md` 다 — read-tree 바로 뒤에 한 번 돌리면 A 표만 직전 판에서 옮기고
     stamp 둘 · 지킴 줄 · 까닭을 채운다. 견본 자리표(겹꺾쇠)가 하나라도 남으면 쓰지 않고 멈추지만, 수 자리표 `{APPLY_FACTS}` 열 곳은
     일부러 남긴다 — 위 차례 1 의 3) · 4) 처럼 흉내 저장소와 관문 끝줄로 채우고, 남으면 빌더가 멈춘다(끼운 트리로 문서 시험 · 빌더 관문 ·
     흉내 적용까지 본 꼴은 연습 R3). 견본은 R3 마지막 검증 뒤에도 설명 글을 고쳤다 — 고친 판(sha256 은 TODO 3장 2026-11-25 「되돌림 판 연습」
     줄)의 스크립트가 R3 마지막 끼움 커밋과 같은 런북 · TODO 를 바이트까지 다시 내는 것을 같은 날 대 봤다. 그 파일이 없거나 sha256 이 다르면
     견본을 그대로 믿지 말고, 쓴 7장으로 R3 의 세 확인(문서 시험 · 빌더 관문 · 흉내 적용)을 다시 돌린다. 압축본 기대 `A n` 의 n 은 직전 판
     `check_deploy_screens.py` 항목 수다(트리가 직전 판이라 빌더가 그 수와 견준다).
   - 런북 4-2 — 「이관 뒤(6-4) 운영 서버」 문단 바로 뒤에 되돌림 한 줄(7장이 아니라 4-2 자리다). 직전 판 4-2 「되돌림」 은 설비 DB
     하나만 적었으니 두 DB 로 적는다.
   - `docs/TODO.md` 3장 「운영·배포」 결정 한 줄 — 무엇을 왜 거뒀나.

   그 밖에는 직전 판 그대로다 — TODO · AGENTS · HANDOFF 를 새 판 꼴로 남기지 않는다. 문서를 읽는 시험이 많아 옛 코드와 옛 문서가 함께여야
   관문이 직전 판처럼 선다. 이 소절도 되돌림 커밋에서 빠진다 — 그사이에는 새 판 태그에서 읽고, 다시 나아갈 때 `git revert` 로 돌아온다.

   **되돌림 ZIP 을 적용하면 사내 트리의 런북 · 이 문서도 직전 판으로 돌아간다** — 새 판이 적은 되돌림 글(런북 4-2 「되돌림 판」 · 6-4
   「세대 지킴」 · 「세대 되돌리기」 머리 한 줄 · 7-6 · 이 소절)은 그날 사내 트리에 없다. 직전 판 6-4 「세대 되돌리기」 는 지킴을 모른다.
   그래서 그날 쓸 차례 — 지킨 seq · 멤버 맞대기, `--limit` 늘리기, 저장있음 · 저장없음 가름, 세대 되돌리기, 아래 차례 4 의 화면 글 ·
   차례 3 의 경고 줄 — 는 되돌림 7장이 스스로 들고 간다. 「6-4 「세대 지킴」 끝 줄의 seq」 처럼 새 판 글을 가리키는 말은 되돌림 7장에
   쓰지 않는다.
2. 그다음은 위 차례 1 ~ 6 그대로다(흉내 저장소 수치 · 4관문 · 확인 뒤 `main` 푸시 · 새 stamp 빌드 · 태그 푸시 · CI 결론 · 서피스 · 메일은
   사용자). 다른 것은 셋이다 — 흉내 저장소는 새 판 태그와 그 적용 기록으로 뜨고(1단계 3) 의 `P` 가 새 판 stamp), 빌더의 `직전 … 대비` 는 새 판
   stamp 이며, 런북 4-3 pytest 기대 수는 직전 판 7장의 값일 것이다(트리가 같다 — 연습은 되돌림 트리 전체 pytest 를 돌리지 않았으니
   그날 전체 관문으로 잰다).
3. 다시 나아갈 때(1.0.x)는 `git revert <되돌림 커밋>` 위에 고침과 결정 줄을 얹는다. 새 판이 처음 실은 마이그레이션의 SQL 글은 고치지 않는다
   (위 「마이그레이션 체크섬」 — 고침은 다음 번호). 그 판 7장 맨 앞 줄은 「넣어 둔 끄개를 걷고 CI/CD」 다(`CAPA_BDQ_LOGIN_LIGHT` 는
   빼고 — 그 판 런북이 따로 정한다).

**되돌림 판 7장** — C-DEP 와 별도 PowerShell 창의 줄은 사용자가 치고 사내 에이전트는 줄만 건넨다(런북 0장). 차례 하나라도 틀리면 저장을 잃으니
이 차례로 적는다.

1. 사내 PC 에 되돌림 ZIP 을 적용한다(런북 2장 그대로 — 새 stamp 라 멈추지 않는다) → 사내 PC `data\` 를 새 판 앞 백업으로 놓는다(아래 끝
   문단 — 4-2 사내 PC 앱 한 번 **앞**) → 4-2 → 4-3 관문 → 사내 `main` 에 푸시(사용자). CI/CD 는 아직이다.
2. 사용자가 C-DEP 사용자들에게 저장을 멈춰 달라고 알린다 — 새 판 pod 에 남은 미반영 변경은 4 의 CI/CD 로 사라진다.
3. 별도 PowerShell 창(되돌림 트리의 옛 도구 — `generations` · `rollback` 은 옛 판에도 있다): `generations --limit 200` 에서 `지킴` 줄의 seq 가
   목록에 있고 그 줄의 멤버 번호가 같은지 본다(`지킴펜스 ng` 였으면 다시 지킨 `keep --seq` 끝 줄의 seq · 멤버 — 위 「먼저 가른다」). 지킨 seq 는 새 판 앞 세대라 목록 맨 끝 쪽이고(새 판 뒤 7일 안의 세대는 저장 · 시작 펜스마다 모두
   남아 200 을 넘을 수 있다), 옛 도구는 `--limit` 밖의 지킨 줄을 따로 찍지 않는다 — 끝에 `… n개 더 있습니다(--limit 로 늘립니다).` 가 찍히면
   `--limit` 을 200 + n 으로 늘려 그 줄이 없어질 때까지 다시 친다. 목록 전부를 보고도 없을 때만 멈추고 정본 개발 에이전트에게 알린다(기한이
   지났거나 사람이 지웠다). `rollback` 도 그 seq 의 포인터 · 두 멤버 스냅샷이 없으면 새 HEAD 를 내지 않고 `[중단]` 으로 멈춘다.
   HEAD 줄 멤버가 `지킴` 줄과 같으면 올라간 저장이 없으니 `rollback` 없이 4 로 간다. 다르면 `rollback --to <지킨 seq> --yes`. 새 판 pod 의
   일꾼은 HEAD 가 움직인 것을 보고 멈춘다(`SY-03` — 코드 읽기이고 연습 밖이다. 견본은 「설 수 있다」 로 적었다).
   런북 6-4 「세대 되돌리기」 펜스는 맨 `generations`(30줄)로 시작해 `--limit` 을 늘리라고 하는데 같은 뜻이다 — 지킨 seq 는 30줄 밖일
   때가 많아 처음부터 200 으로 치고, 되돌림 7장도 이 꼴로 쓴다. 옛 도구는 명령마다(`--help` 포함) 결과 줄 앞에 표준 오류로 Streamlit
   「No runtime found, using MemoryCacheStorageManager」 를 수십 줄 찍는다(1.0 이 끈 줄이고 되돌린 트리의 옛 도구는 다시 찍는다) —
   결과와 상관없고, 옮기는 것은 끝의 `전송용 요약:` 한 줄이다.
4. 곧바로 CI/CD — 새 pod 가 되돌린 HEAD 를 받는다(판이 같아 `schema_newer` 없음) → 시작 펜스 → 앱. CI/CD 를 3 보다 먼저 눌렀어도 pod 는
   「앱 판이 데이터보다 오래됐습니다」 에 머물다가 3 뒤 다음 시도(늦어도 300초 — `scripts/container_start.py` `BOOT_HUMAN_BACKOFF_SECONDS`)에
   받는다 — 망가지지 않는다. 그 화면은 다음 확인 시각을 띄우지 않고(`scripts/container_stage.py` `_human_view` — `schema_newer` 는 다시
   확인 표시가 없다), 까닭 글 「개발자가 최신 판으로 다시 배포해야 열립니다.」 와 접힌 진단 「앞 판으로 되돌릴 수 없음 — 최신 배포를
   다시 CI/CD(런북 4-2)」 는 되돌림 날에는 따르지 않는다 — 3 의 `rollback` 뒤 5분까지 기다린다. 3 에서 `rollback` 을 건너뛰었는데
   그 화면에 머물면 그사이 저장이 올라간 것이다 — 3 의 `rollback` 을 친다.
5. 앱을 열어 HOME 이 새 판 앞 리뷰 때와 같은지, 사이드바 카드 첫 줄이 옛 꼴 `… · 배포 <되돌림 stamp>` 인지 본다(카드 글은 직전 판 코드가
   쓴다). 그다음 6-4 「사본 받기」 → 7-8 — 기대는 직전 판 꼴이고 두 마이그레이션 번호는 직전 판 코드 번호다.

사내 PC 는 코드가 위 1 이고, `data\` 는 새 판 리뷰 `데이터변화` 줄 끝 `백업 <폴더>` 의 **두 DB** 로 놓는다 — 지우지 않고 옮긴다(4-2 의 백업
복원 꼴. 직전 판 4-2 「되돌림」 은 설비 DB 하나만 적었다). 놓는 때는 적용 뒤 · 4-2 사내 PC 앱 한 번 **앞**이다 — 그래야 그 앱이 `GL-02` ·
`GL-06` 없이 뜬다(되돌림 7장 7-0 첫 차례에 둔다 — 흉내 저장소에는 운영 DB 가 없어 연습하지 않았다). WebIDE 는 보류라 같은 줄이다.

**연습** — 통합 머리(지킴 코드가 든 새 판 후보)가 선 뒤 저장소 밖에서 푸시 없이 한 번 한다. 코드 쪽은 흉내 저장소(위 1단계 3) 꼴)에 직전 판 →
새 판 후보(`--no-tag`)를 적용하고 직전 ZIP 재적용이 「… 과거입니다」 로 멈추는지(대조군) 본 뒤, 일회용 클론의 되돌림 커밋을 더 늦은 시험 stamp
로 빌드해 적용한다 — 멈춤 없음 · `지움` 이 새 판에만 있는 파일 · `modules/` · `review/` 남음. 데이터 쪽은 가짜 S3(`scripts/s3_mock_store.py`)와
`aws` 로 직전 판 `init` → 새 판 `keep --head` → 새 판 저장 → `prune --keep-last 1 --keep-days 0 --yes`(지킨 세대와 HEAD 만 남는지) → 직전 판
`boot-pull`(`schema_newer`) → 직전 판 도구 `rollback` → 직전 판 `boot-pull`(받기)이다.

2026-11-25 에 정식판 1.0 후보로 한 번 했다(시험 stamp · 합성 표본 · 가짜 S3). 코드 쪽은 적용 · 빌드가 명령마다 1 ~ 2초였다 — 앞 ZIP 다시
적용은 「… 과거입니다」 로 멈췄고, 되돌림 ZIP 은 멈춤 없이 새 판이 더한 파일만 지웠으며 모듈 · 리뷰 파일을 남겼다. 데이터 쪽은 명령마다
1 ~ 5초였다 — 직전 판 `boot-pull` 은 `rollback` 앞에서 `schema_newer` 한 줄로 멈추고 뒤에서 받았다(받은 세대 = `rollback` 세대 + 1).
마이그레이션만 건 새 판은 세대를 올리지 않았다. 직전 판 트리의 문서 시험이 7장 글을 붙들어 되돌림 7장은 직전 판 7장을 통째로 갈아
쓴다 — 견본과 끼우는 스크립트는 저장소 밖 작업 기록에 둔다. 저장없음 갈래 · 실제 S3 · 운영 서버 · 되돌림 트리 전체 pytest 는 연습하지
않았다. 새 판 일꾼의 멈춤(`SY-03`), 새 판 CI/CD 뒤 시작 펜스 대조(`지킴펜스` — 새 판 `boot-pull` 이 없었다), 실제 날의 빌더 관문(HEAD =
`origin/main` · 태그 남기기 · 같은 stamp 태그 멈춤 — 세 빌드 모두 `--no-tag` 였다), Windows PowerShell 창도 연습 밖이다. 기록은 저장소 밖 `~/projects/Deploy/worklog/next-1124/rehearsal-revert.md` 다.

다시 할 때 — 연습에서 문서에 없어 손으로 맞춘 셋이다.

- 두 트리(직전 판 · 새 판의 `git archive` 사본)는 DB 자리가 `PROJECT_ROOT/data` 로 굳어 있다(환경변수 손잡이 없음). 그래서 두 트리의
  `data` 를 지우고 `data` 폴더 자체를 한 자리를 가리키는 심볼릭 링크로 묶는다 — 사이드카 · 게시 상태가 DB 곁이라 DB 파일만 링크하면
  트리마다 갈라진다. 새 pod 흉내(직전 판 `boot-pull`)는 빈 폴더를 가리켜 돌린다 — 그래야 「받은 DB 0 · 부트 기록 없음」 도 본다.
- 가짜 S3 의 `--env-out` 파일은 주소 · 버킷 · 지역과 키 두 칸(`CAPA_S3_ACCESS_KEY` · `CAPA_S3_SECRET_KEY`)만 준다 — 앱의 접속 명단과 컨테이너
  시작 스크립트가 쓰는 키다(시작 스크립트는 그 둘로 aws 프로필 파일을 써 `boot-pull` 에 준다 — `container_start.py` `SYNC_REQUIRED_ENVIRONMENT`).
  셸에서 부르는 동기화 도구(`sync_object_storage.py`)는 aws 프로필로만 키를 받으므로 `CAPA_S3_PROFILE` 과
  임시 `HOME` 의 `.aws/credentials` · `config`(가짜 키)를 손으로 써야 돈다(`tests/test_object_storage_real_aws.py` 꼴). 진짜 `~/.aws` 는 쓰지 않는다.
- `prune` 은 `--keep-last 1 --keep-days 0 --yes` 라야 대조군이 선다 — 기본(5 · 7)이면 몇 분짜리 연습에서는 아무것도 지우지 않는다.
  남는 것은 지킨 세대와 HEAD 다.

## 6. Windows 에서만 되는 것 — WSL 에서는 하지 않는다

서피스 개발 환경을 지우면(7장) 아래의 Excel 경로와 Windows 전용 테스트는 사외에서 돌릴 곳이 없다 — 남는 자리는 사내 Windows 다.

| 무엇 | 까닭 | WSL 에서는 |
|---|---|---|
| `scripts/validate_duckdb_persistence.py` | `io/excel_reader.py` 가 xlwings 로 Excel 을 띄우고 `templates/structure_template.xlsb`(git 밖, WSL 에 없다)를 읽는다 | 사외에는 돌릴 곳이 없다. xlwings 는 의존성에 남는다 — 리눅스에도 깔리고 import 도 되며 사내가 쓴다 |
| `scripts/bootstrap_initial_duckdb_scenario.py` | 같은 원천 코드의 시나리오가 이미 있으면 그 활성 리비전을 공식버전으로 지정만 하거나, `--replace-existing` 이면 표시순서를 그 리비전에서 읽는다(:131-138). **새 원천 코드로 처음 적재할 때만** `load_reference_tables(args.workbook…)` 로 xlsb 를 Excel 로 읽는다(:139-140) | 새 원천 코드의 첫 적재는 사외에 돌릴 곳이 없다(`templates/` 도 Excel 도 없다). 같은 원천 코드가 이미 있을 때의 두 경로는 Excel 을 부르지 않는다 |
| Windows 전용 테스트 9개 — `tests/test_check_deploy_screens.py` 의 `skipif(sys.platform != "win32")` | Job Object·CTRL_BREAK·NTFS 대체 데이터 스트림·공유 위반·DB 자리의 폴더·대소문자를 가리지 않는 파일 시스템을 본다 | 4관문에서 건너뛴다(2장). 사내 Windows 의 4관문(런북 4-3)에서만 돈다 |
| `scripts/check_deploy_screens.py` 실행 | 깔린 Chrome 과 Playwright 가 있어야 한다(사내 런북 7장 도구) | `--list` 만 된다 |
| 화면 E2E(agent-browser·Claude in Chrome)·배포 메일 | 브라우저가 없다 | AppTest 로 확인하고, 실제 화면은 사용자가 포트 전달로 본다. 배포 메일은 사용자가 보낸다(5장) |
| `scripts/new_worktree.ps1`(병행 개발 작업 폴더) | PowerShell 전용이고, 기본 자리(저장소 옆 `../capa-<이름>`)가 샌드박스 쓰기 범위 밖이다 | 쓰지 않는다 — 병행 작업 폴더는 저장소 밖 폴더에 만든 일반 클론이다(`docs/rules/14-parallel-development.md` 14-1) |

## 7. 서피스 개발 환경을 지우기 전에 — 사용자가 챙길 것

1장 머리의 결정대로 서피스 개발 환경을 지우면 아래 가운데 WSL·GitHub 에 없는 것은 사라진다.
`[x]` 는 10-13 에 옮겨 끝난 것이다. **서피스에서 지우지 않는 것** — 배포 받는 자리(sshd·`C:\Dev\update_publishing`·배포 전용 키
등록)와 메일을 보내는 Outlook 은 5장의 배포 길이라 남긴다. 접속 단말(Tailscale → SSH → tmux)도 그대로다.

- [x] **서피스 8501 앱의 DB** — WSL 의 두 DB 는 10-12 서피스 사본이다. 그 뒤 서피스 앱에서 저장한 시나리오·리비전·공식버전·설비는
  WSL 에 없다. 10-13 사용자 결정 — 합성 표본이라 끌지 않고 버린다 — 같은 날 사용자가 서피스에서 지웠다(WSL 에서는 서피스의 그 자리에 닿지 않는다).
- [ ] `templates/structure_template.xlsb`(Excel, git 밖) — 옮기지 않았다. 사외에서는 쓸 곳이 없어진다(6장).
- [ ] `data/temp/` 백업 DB, `data/output/` 옛 ZIP, `data/input/backup/`, 옛 배포 ZIP 출력 자리 `C:\Dev\Streamlit_Project_Dummyfile` —
  옮기지 않았다. 이제 ZIP 은 WSL `~/projects/Deploy/` 에 만든다(5장). 지난 배포 ZIP 의 내용은 태그에서 다시 만들 수
  있지만(그 태그와 뒤 태그를 지운 복제에서 `--no-tag`) 송장 시각과 줄끝이 달라 보낸 파일과 바이트는 같지 않다 — 보낸 그 파일은
  보낸 메일함의 첨부다. 남기려면 서피스에서 `C:\Dev\update_publishing` 에 넣어 두고 WSL 에서 `scp surface:<STAMP>.zip
  ~/projects/Deploy/`(샌드박스 밖)로 받는다. 10-13 에 `202610120655.zip`(3,651,419 바이트)을 이렇게 받아 두었다 — 송장 커밋
  `bfe9a10`, 이름 602개가 태그와 같고 545개는 바이트까지, 57개는 줄끝만 다르며 내용이 다른 파일은 없다.
- [ ] 옛 후보 브랜치 `cand/*`(서피스에 일곱 — 기능은 고친 꼴로 `main` 에 들어갔다) 가운데 푸시 안 된 것. GitHub 에 있는 것은 둘이다 —
  `cand/설비CSV내보내기/claude`(`f3d2698`, `main` 에 다 들어 있다)·`cand/설비UI개편/claude`(`25af5c5`, `main` 에 없는 커밋 17).
- [ ] 서피스 Claude 의 이 프로젝트 메모리 가운데 WSL 로 옮긴 묶음 뒤에 생기거나 바뀐 것 — WSL 메모리에 없으면 옮긴다.
- [x] 지난 사내 리뷰 13개와 버그 보고 2개 — 서피스 `C:\Dev\Review` → WSL `~/projects/Review/`(파일명 `<stamp>_review.md`, 저장소 밖).
  새 리뷰도 여기에 둔다.
- [x] stash `bigdataquery user_name`(사내 값 확인 뒤 반영하려던 BigDataQuery 사용자 이름 시험분) — 패치로
  `~/projects/stash/bigdataquery_user_name.patch`(저장소 밖). 서피스 stash 는 지울 때 함께 사라진다.
