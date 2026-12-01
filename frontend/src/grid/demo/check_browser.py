# Purpose: 편집 표 시제품을 머리 없는 Chrome 으로 몰아 편집 · 한글 흉내 · 스크롤을 잰다.
"""편집 표 시제품 머리 없는 브라우저 확인(개발용 — 저장소 관문 밖).

한 프로세스 안에서 서버(그리드 편집본 창구 + 빌드한 시연 쪽)를 띄우고 Chrome 을 몰아 본 뒤
끈다(샌드박스는 명령마다 망이 따로라 띄우기 · 브라우저 · 끄기가 한 명령이어야 한다). 한글은
CDP 의 입력기 흉내(`Input.imeSetComposition` · `Input.insertText`)라 실제 Windows 입력기
확인을 대신하지 않는다.

    PYTHONPATH=<갈래>/src:<pwpy> python check_browser.py \\
        --www <빌드> --data <DB 사본 폴더> --out <결과 폴더>
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

PORT_DEFAULT = 8781


def build_app(www: Path, data: Path) -> Any:
    from starlette.applications import Starlette
    from starlette.middleware import Middleware
    from starlette.routing import Mount
    from starlette.staticfiles import StaticFiles

    from capa_simulation.api import grid_drafts
    from capa_simulation.api.app import ApiHeaders
    from capa_simulation.api.host import use_data_dir
    from capa_simulation.api.identity_gate import RequestIdentityGate

    use_data_dir(data)
    api = ApiHeaders(Starlette(routes=grid_drafts.routes()))
    return Starlette(
        routes=[Mount("/api/v1", app=api), Mount("/", app=StaticFiles(directory=www, html=True))],
        middleware=[Middleware(RequestIdentityGate)],
    )


def serve(app: Any, port: int) -> Any:
    import uvicorn

    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(200):
        if server.started:
            return server
        time.sleep(0.05)
    raise RuntimeError("서버가 서지 않았다")


SCROLL_JS = """
async ({ step, frames }) => {
  const box = document.querySelector('.cg-scroll')
  const deltas = []
  let most = 0
  let last = performance.now()
  let down = true
  for (let k = 0; k < frames; k += 1) {
    await new Promise((resolve) => requestAnimationFrame(resolve))
    const now = performance.now()
    deltas.push(now - last)
    last = now
    most = Math.max(most, document.querySelectorAll('.cg-row').length)
    if (down && box.scrollTop + box.clientHeight >= box.scrollHeight - 2) down = false
    if (!down && box.scrollTop <= 0) down = true
    box.scrollTop += down ? step : -step
  }
  deltas.shift()
  deltas.sort((a, b) => a - b)
  const pick = (q) => deltas[Math.min(deltas.length - 1, Math.floor(q * deltas.length))]
  const sum = deltas.reduce((a, b) => a + b, 0)
  return { frames: deltas.length, avg: sum / deltas.length, p50: pick(0.5), p95: pick(0.95),
    max: deltas[deltas.length - 1],
    over50: deltas.filter((d) => d > 50).length, rowsInDom: most }
}
"""

WAIT_IDLE_JS = """
() => { const d = window.capaGridDemo; if (!d) return false; const s = d.sender.snapshot();
  return s.pending === 0 && s.state === 'idle' }
"""


def run(args: argparse.Namespace) -> dict[str, Any]:
    from playwright.sync_api import sync_playwright

    results: dict[str, Any] = {"checks": {}, "measures": {}}
    checks = results["checks"]
    base = f"http://127.0.0.1:{args.port}"

    def check(name: str, ok: bool, detail: Any = None) -> None:
        checks[name] = {"ok": bool(ok), "detail": detail}

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        context = browser.new_context(viewport={"width": 1400, "height": 900}, locale="ko-KR")
        context.grant_permissions(["clipboard-read", "clipboard-write"], origin=base)
        page = context.new_page()
        errors: list[str] = []
        failed: list[str] = []
        posts: list[str] = []
        page.on(
            "request",
            lambda request: posts.append(request.url) if request.method == "POST" else None,
        )
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on(
            "response",
            lambda response: (
                failed.append(f"{response.status} {response.request.method} {response.url}")
                if response.status >= 400
                else None
            ),
        )

        # ---------------------------------------------------------------- 서버 편집본(UPEH)
        began = time.perf_counter()
        page.goto(f"{base}/?mode=server&table=RQ_UPEH")
        page.wait_for_selector(".cg-row", timeout=60_000)
        results["measures"]["server_open_ms"] = round((time.perf_counter() - began) * 1000)
        grid = page.locator("[role=grid]")
        key_cols = int(page.evaluate("() => window.capaGridDemo.store.keyCount"))
        rows = int(grid.get_attribute("aria-rowcount") or 0) - 1
        draft_id = page.evaluate("() => window.capaGridDemo.draftId")
        tab = page.evaluate("() => sessionStorage.getItem('capa-tab-id')")
        check("server_open", rows > 0 and bool(draft_id), {"rows": rows, "keyCols": key_cols})

        def server_state() -> dict[str, Any]:
            data: dict[str, Any] = page.evaluate(
                """async ([id, tab]) => (await (await fetch('/api/v1/grid-drafts/' + id,
                  { headers: { 'X-Capa-Tab': tab } })).json()).data""",
                [draft_id, tab],
            )
            return data

        def idle() -> None:
            page.wait_for_function(WAIT_IDLE_JS, timeout=20_000)

        def cell(r: int, c: int) -> Any:
            return page.locator(
                f'[role=row][aria-rowindex="{r + 2}"] [role=gridcell][aria-colindex="{c + 1}"]'
            )

        def drafted() -> dict[tuple[int, int], Any]:
            state = server_state()["draft"]
            found = {(r, c): v for r, c, v in state["cells"]}
            found.update({(r, c): ("bad", text, code) for r, c, text, code in state["bad"]})
            return found

        vc0 = key_cols
        # 칸 고르고 글쇠 → Enter
        cell(0, vc0).click()
        page.keyboard.type("123.5")
        page.keyboard.press("Enter")
        idle()
        state = drafted()
        active = page.locator("textarea.cg-input").get_attribute("aria-activedescendant") or ""
        check(
            "type_commit",
            state.get((0, 0)) == 123.5
            and cell(0, vc0).inner_text() == "123.5"
            and active.endswith(f"-r1-c{vc0}"),
            {
                "server": state.get((0, 0)),
                "cell": cell(0, vc0).inner_text(),
                "active": active[-12:],
            },
        )

        # 여러 칸 붙여넣기(엑셀 TSV)
        cell(1, vc0).click()
        clip = "1\t2\r\n3\t4\r\n"
        used = "keyboard"
        try:
            page.evaluate("(text) => navigator.clipboard.writeText(text)", clip)
            page.keyboard.press("Control+V")
            idle()
        except Exception:  # noqa: BLE001 — 클립보드가 막힌 머리 없는 판이면 붙여넣기 사건을 직접 낸다
            used = "event"
        state = drafted()
        if state.get((1, 0)) != 1.0:
            used = "event"
            page.evaluate(
                """(text) => { const dt = new DataTransfer(); dt.setData('text/plain', text);
                const target = document.querySelector('textarea.cg-input')
                target.dispatchEvent(new ClipboardEvent('paste',
                  { clipboardData: dt, bubbles: true, cancelable: true })) }""",
                clip,
            )
            idle()
            state = drafted()
        pasted = [state.get(spot) for spot in ((1, 0), (1, 1), (2, 0), (2, 1))]
        check("paste_block", pasted == [1.0, 2.0, 3.0, 4.0], {"server": pasted, "via": used})

        # 되돌리기 · 다시 실행(서버 이력)
        page.keyboard.press("Control+Z")
        idle()
        undone = [drafted().get(spot) for spot in ((1, 0), (1, 1), (2, 0), (2, 1))]
        shown = cell(1, vc0).inner_text()
        page.keyboard.press("Control+Y")
        idle()
        redone = [drafted().get(spot) for spot in ((1, 0), (1, 1), (2, 0), (2, 1))]
        check(
            "undo_redo",
            undone == [None] * 4 and redone == [1.0, 2.0, 3.0, 4.0] and shown != "1",
            {"undone": undone, "redone": redone, "cellAfterUndo": shown},
        )

        # 한글 조합 흉내 — 칸을 고른 채(편집 전) 조합을 시작한다
        cell(3, vc0).click()
        cdp = context.new_cdp_session(page)
        for text in ["ㅎ", "하", "한", "한ㄱ", "한그", "한글"]:
            cdp.send(
                "Input.imeSetComposition",
                {"text": text, "selectionStart": len(text), "selectionEnd": len(text)},
            )
        editing = "is-editing" in (page.locator("textarea.cg-input").get_attribute("class") or "")
        cdp.send("Input.insertText", {"text": "한글"})
        page.keyboard.press("Enter")
        idle()
        state = drafted()
        active = page.locator("textarea.cg-input").get_attribute("aria-activedescendant") or ""
        check(
            "ime_compose",
            editing
            and state.get((3, 0)) == ("bad", "한글", "num")
            and active.endswith(f"-r4-c{vc0}"),
            {
                "editingDuringComposition": editing,
                "server": state.get((3, 0)),
                "cell": cell(3, vc0).inner_text(),
                "active": active[-12:],
            },
        )

        # 조합 흉내 셋 — Windows 입력기 차례(조합 중 Enter keydown 229 → 확정 compositionend →
        # 뒤따른 Enter)를 CDP 로 흉내: 한 번만 확정 · 한 칸만 옮김 ·
        # 줄바꿈이 다음 칸 편집을 열지 않음
        rev_before = page.evaluate("() => window.capaGridDemo.sender.snapshot().rev")
        cell(7, vc0).click()
        for text in ["ㅎ", "하", "한"]:
            cdp.send(
                "Input.imeSetComposition",
                {"text": text, "selectionStart": len(text), "selectionEnd": len(text)},
            )
        cdp.send(
            "Input.dispatchKeyEvent",
            {
                "type": "rawKeyDown",
                "key": "Process",
                "code": "Enter",
                "windowsVirtualKeyCode": 229,
                "nativeVirtualKeyCode": 229,
            },
        )
        cdp.send("Input.insertText", {"text": "한"})
        page.keyboard.press("Enter")
        idle()
        page.wait_for_timeout(150)
        box = page.locator("textarea.cg-input")
        state = drafted()
        active = box.get_attribute("aria-activedescendant") or ""
        check(
            "ime_enter_while_composing",
            state.get((7, 0)) == ("bad", "한", "num")
            and active.endswith(f"-r8-c{vc0}")
            and "is-editing" not in (box.get_attribute("class") or "")
            and box.input_value() == " "
            and page.evaluate("() => window.capaGridDemo.sender.snapshot().rev") == rev_before + 1,
            {
                "server": state.get((7, 0)),
                "active": active[-12:],
                "editorClass": box.get_attribute("class"),
                "editorValue": box.input_value(),
            },
        )

        # 조합 흉내 둘 — 편집 중 숫자 뒤에 한글을 이어 붙여도 첫 자모가 남는다
        cell(5, vc0).click()
        page.keyboard.type("7")
        for text in ["ㄱ", "가"]:
            cdp.send(
                "Input.imeSetComposition",
                {"text": text, "selectionStart": len(text), "selectionEnd": len(text)},
            )
        cdp.send("Input.insertText", {"text": "가"})
        page.keyboard.press("Enter")
        idle()
        check(
            "ime_after_digit",
            drafted().get((5, 0)) == ("bad", "7가", "num"),
            {"server": drafted().get((5, 0))},
        )

        # 화면 숨김(Activity) 다녀오기 — 칸 편집 중 초점을 옮기지 않고 숨기면(뒤로 가기 길)
        # 숨을 때 확정하고, 보인 뒤에는 고른 칸 · 초점이 남고 Enter 가 칸 값을 지우지 않는다
        cell(9, vc0).click()
        page.keyboard.type("77")
        page.evaluate("() => window.capaGridDemoHide(true)")
        page.wait_for_timeout(150)
        idle()
        hidden_state = drafted().get((9, 0))
        page.evaluate("() => window.capaGridDemoHide(false)")
        page.wait_for_timeout(150)
        box = page.locator("textarea.cg-input")
        shown = page.evaluate(
            """() => { const t = document.querySelector('textarea.cg-input')
              return { editing: t.className.includes('is-editing'), value: t.value,
                focus: document.activeElement === t,
                active: t.getAttribute('aria-activedescendant').slice(-8) } }"""
        )
        page.keyboard.press("Enter")
        page.keyboard.press("Escape")
        idle()
        after_state = drafted().get((9, 0))
        check(
            "activity_hide_while_editing",
            hidden_state == 77.0
            and not shown["editing"]
            and shown["value"] == " "
            and shown["focus"]
            and shown["active"].endswith(f"-r9-c{vc0}")
            and after_state == 77.0
            and cell(9, vc0).inner_text() == "77",
            {"hidden": hidden_state, "shown": shown, "afterEnter": after_state},
        )

        # 적용 — 못 읽은 칸이 있으면 멈추고, 지우면 적용된다(저장은 아님)
        page.get_by_role("button", name="변경사항 적용").click()
        page.wait_for_timeout(300)
        refused = page.locator(".cg-demo-message").inner_text()
        for r in (3, 5, 7):
            cell(r, vc0).click()
            page.keyboard.press("Delete")
        idle()
        page.get_by_role("button", name="변경사항 적용").click()
        page.wait_for_function(
            "() => document.querySelector('.cg-demo-message').textContent.includes('적용했습니다')",
            timeout=20_000,
        )
        applied = server_state()
        check(
            "apply",
            "고칠 칸" in refused
            and applied["shell"]["values"][0][0] == 123.5
            and applied["counts"]["cells"] == 0
            and applied["applied"] == 1,
            {
                "refused": refused,
                "value": applied["shell"]["values"][0][0],
                "applied": applied["applied"],
            },
        )

        # 「변경사항 적용」 은 늘 켜 둔다(UI-INP-07) — 칸 편집기를 연 채 누르면 그 고침까지
        # 서버에 닿은 뒤 적용하고, 고친 칸이 없는 누름은 아무것도 보내지 않는다
        apply_button = page.get_by_role("button", name="변경사항 적용")
        cell(2, vc0).click()
        page.keyboard.type("55")
        enabled_while_editing = apply_button.is_enabled()
        apply_button.click()
        after_editing = server_state()
        for _ in range(100):
            if after_editing["applied"] >= 2:
                break
            page.wait_for_timeout(200)
            after_editing = server_state()
        applies_before = sum(1 for item in posts if item.endswith("/apply"))
        apply_button.click()
        page.wait_for_timeout(400)
        applies_after = sum(1 for item in posts if item.endswith("/apply"))
        check(
            "apply_while_editing",
            enabled_while_editing
            and after_editing["shell"]["values"][2][0] == 55.0
            and after_editing["applied"] == 2
            and applies_after == applies_before,
            {
                "enabledWhileEditing": enabled_while_editing,
                "value": after_editing["shell"]["values"][2][0],
                "applied": after_editing["applied"],
                "noChangeClickSentApply": applies_after - applies_before,
            },
        )
        page.screenshot(path=str(args.out / "grid-server.png"))

        # 읽기 전용 — 글쇠 · 붙여넣기 · 되돌리기가 아무것도 보내지 않는다
        page.get_by_label("읽기 전용").check()
        rev_before = page.evaluate("() => window.capaGridDemo.sender.snapshot().rev")
        cell(6, vc0).click()
        page.keyboard.type("9")
        page.keyboard.press("Enter")
        page.keyboard.press("Control+Z")
        page.wait_for_timeout(200)
        check(
            "read_only",
            page.evaluate("() => window.capaGridDemo.sender.snapshot().rev") == rev_before
            and drafted().get((6, 0)) is None,
            {"rev": rev_before},
        )

        # ---------------------------------------------------------------- 큰 표 그리기(서버 없음)
        for count in (1000, 5000):
            page.goto(f"{base}/?mode=local&rows={count}")
            began = time.perf_counter()
            page.wait_for_selector(".cg-row", timeout=30_000)
            first_ms = round((time.perf_counter() - began) * 1000)
            stats = page.evaluate(SCROLL_JS, {"step": 90, "frames": 240})
            bottom = page.evaluate(
                "() => { const b = document.querySelector('.cg-scroll'); "
                "b.scrollTop = b.scrollHeight; return true }"
            )
            page.wait_for_timeout(100)
            last_row = page.locator(f'[role=row][aria-rowindex="{count + 1}"]').count()
            results["measures"][f"rows_{count}"] = {
                "grid_after_load_ms": first_ms,
                **{k: (round(v, 2) if isinstance(v, float) else v) for k, v in stats.items()},
                "lastRowReachable": bool(last_row and bottom),
            }
            # 느린 PC 흉내(CPU 4배 느림)
            cdp = context.new_cdp_session(page)
            cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
            slow = page.evaluate(SCROLL_JS, {"step": 90, "frames": 120})
            cdp.send("Emulation.setCPUThrottlingRate", {"rate": 1})
            results["measures"][f"rows_{count}_cpu4x"] = {
                k: (round(v, 2) if isinstance(v, float) else v) for k, v in slow.items()
            }
            # 키보드 PageDown 30번
            page.locator(
                "[role=row][aria-rowindex='2'] [role=gridcell]"
            ).first.click() if page.locator(
                "[role=row][aria-rowindex='2']"
            ).count() else page.locator(".cg-row").first.click()
            t0 = time.perf_counter()
            for _ in range(30):
                page.keyboard.press("PageDown")
            page.wait_for_timeout(50)
            results["measures"][f"rows_{count}_pagedown30_ms"] = round(
                (time.perf_counter() - t0) * 1000
            )
        page.screenshot(path=str(args.out / "grid-local-5000.png"))

        # 머리 누름 정렬(지금 egSort 와 같다 — 오름 → 내림 → 풂). 합성 표 첫 값 칸은
        # 100 + (7r mod 50) 이라 오름이면 DEMO-0 · DEMO-50 …, 내림이면 DEMO-7 이 맨 위다.
        page.goto(f"{base}/?mode=local&rows=200")
        page.wait_for_selector(".cg-row", timeout=30_000)
        head = page.locator('[role=columnheader][aria-colindex="4"]')

        def top_keys() -> list[str]:
            return [
                page.locator(
                    f'[role=row][aria-rowindex="{r + 2}"] [role=gridcell][aria-colindex="3"]'
                ).inner_text()
                for r in range(2)
            ]

        head.click()
        ascending = (head.get_attribute("aria-sort"), top_keys())
        head.click()
        descending = (head.get_attribute("aria-sort"), top_keys())
        head.click()
        cleared = (head.get_attribute("aria-sort"), top_keys())
        check(
            "header_sort",
            ascending == ("ascending", ["DEMO-0", "DEMO-50"])
            and descending[0] == "descending"
            and descending[1][0] == "DEMO-7"
            and cleared == (None, ["DEMO-0", "DEMO-1"]),
            {"asc": ascending, "desc": descending, "cleared": cleared},
        )
        m = results["measures"]
        check(
            "scroll_1000",
            m["rows_1000"]["rowsInDom"] < 80
            and m["rows_1000"]["lastRowReachable"]
            and m["rows_1000"]["p95"] < 34,
            m["rows_1000"],
        )
        # 거절 하나(못 읽은 칸이 남은 적용 409)만 뜻한 실패다.
        unexpected = [
            item for item in failed if not (item.startswith("409 POST") and item.endswith("/apply"))
        ]
        check(
            "no_page_errors",
            not errors and not unexpected,
            {"errors": errors[:5], "failedRequests": failed},
        )
        browser.close()
    return results


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--www", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--port", type=int, default=PORT_DEFAULT)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        data = Path(folder)
        for name in ("capa_simulation.duckdb", "equipment_availability.duckdb"):
            if (args.data / name).is_file():
                shutil.copy2(args.data / name, data / name)
        server = serve(build_app(args.www, data), args.port)
        try:
            results = run(args)
        finally:
            server.should_exit = True
            time.sleep(0.3)
    text = json.dumps(results, ensure_ascii=False, indent=1)
    (args.out / "check_browser.json").write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if all(item["ok"] for item in results["checks"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
