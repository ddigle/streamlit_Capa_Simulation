# Purpose: 텃밭마을 낱말 그물(도박 · 반려 다그침 · 사칭 낱말)과 부호가 되는 표의 앞부분을 지킨다.

"""게임 글의 낱말과 표 차례를 지킨다(③ G9 · G10).

- **낱말**: 게임 문서(`frontend/village/` 아래 모든 모듈 · `village.html` · `village.css`),
  커뮤니티 바깥 화면(`frontend/src/screens/community/` 의 시험 밖 파일), 허브
  (`src/capa_simulation/api/community*.py`)의 글에 도박을 떠올리게 하는 낱말이 없다.
  주석은 보지 않는다 — 화면에 나가는 것은 글자 · 코드 몫이고 주석은 규칙을 적는 자리다
  (`feats/play.js` 의 「내기」 머리 줄처럼 다른 뜻으로 쓰일 수 있다). 「보내기」 · 「꺼내기」
  처럼 흔한 말 안에 든 것은 낱말 앞이 한글이면 보지 않고, 앞이 띄어진 흔한 말은
  `ALLOWED` 에 적는다 — 적은 말은 지금도 쓰여야 한다(목록이 낡지 않게).
- **표 차례**: 가구 · 벽지 · 바닥 · 농장 칸 꾸밈 · 농장 물건 · 차림 자리와 줄 · 작물 ·
  머리 모양은 줄 번호가 저장 · 이웃 글의 부호다. 앞 줄을 바꾸거나 지우거나 사이에 끼우면
  이미 저장된 판이 다른 물건이 되므로, 지금 표가 아래 목록으로 **시작하는지만** 본다 —
  끝에 덧붙인 줄은 걸리지 않는다. 값 · 크기는 제 시험(`test_village_decor.py` 등)이 본다.
- **가축 · 반려(G10)**: 가축 · 강아지 고양이의 종류 · 생김새 · 옷 표도 같은 꼴로 못박는다.
  반려동물은 안 돌봐도 잃는 것이 없으니 게임 글(모듈 · `village.html`)에 배고픔 · 굶김 · 아픔 ·
  이어 하기 · 놓침을 떠올리는 낱말이 없다 — 반려 글은 옷장 · 사람 카드 · 도움말처럼 여럿이
  쓰는 파일에도 서므로 게임 글 전체를 본다. 반려동물 이름에서 거르는 사칭 낱말은 허브의
  아이디 규칙(`community_rules.RESERVED_WORDS`)과 같다. 도박 낱말 그물은 가축 · 반려 파일도 훑는다.

이름 붙은 게임 · 서비스 이름을 막는 그물은 이 파일에 두지 않는다(③ 계획의 시험 표 밖).
"""

from __future__ import annotations

import io
import json
import re
import tokenize
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from js_runner import run_js_json

from capa_simulation.api.community_rules import RESERVED_WORDS

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FRONTEND = PROJECT_ROOT / "frontend"
GAME_DIR = FRONTEND / "village"
PAGE = FRONTEND / "village.html"
STYLE = GAME_DIR / "village.css"
SHELL_DIR = FRONTEND / "src" / "screens" / "community"
HUB_DIR = PROJECT_ROOT / "src" / "capa_simulation" / "api"

# 도박을 떠올리게 하는 낱말 — 글 어디에 붙어 있어도 걸린다(「/」 로 나눔)
GAMBLE_WORDS = tuple(
    (
        "도박/노름/베팅/배팅/판돈/배당/잭팟/슬롯머신/룰렛/카지노/복권/로또/뽑기/가챠/랜덤박스/"
        "랜덤 박스/행운 상자/확률/당첨/대박/올인/꽝/경품/상금/본전/연승/배수"
    ).split("/")
)
# 흔한 말 안에도 드는 낱말 — 앞 글자가 한글이 아닐 때만 본다(「보내기」 · 「꺼내기」 는 안 걸림)
GAMBLE_STEMS = ("내기", "걸기")
# 앞이 띄어진 흔한 말 — 화면에 실제로 쓰는 것만 적는다
ALLOWED = ("말 걸기",)
# 반려동물을 안 돌본 것처럼 다그치는 낱말 — 게임 글 어디에도 안 둔다
PET_NAG = ("배고", "굶", "아프", "연속", "놓쳤")
GAMBLE_EN = re.compile(
    r"\b(?:gambl\w*|casinos?|jackpots?|lotter(?:y|ies)|lotto|roulette|gacha|loot ?box(?:es)?"
    r"|slot ?machines?|bets?|betting|wager\w*|odds)\b",
    re.IGNORECASE,
)

# ---- 주석 걷기 --------------------------------------------------------------------
# 나눗셈이 아니라 정규식 글이 시작되는 자리 — 바로 앞의 뜻 있는 글자가 이것이거나 이 낱말이면
_REGEX_AFTER = frozenset("(,=:[!&|?{};+-*%<>~^")
_REGEX_WORDS = frozenset(
    "return typeof case do else in of new delete void throw instanceof yield await".split()
)
_WORD = re.compile(r"[\w$]+")


def _skip_quoted(src: str, i: int) -> int:
    """`src[i]` 의 따옴표 글이 끝난 바로 뒤 자리 — 줄이 끝나면 거기서 멈춘다."""
    quote, j = src[i], i + 1
    while j < len(src) and src[j] != quote and src[j] != "\n":
        j += 2 if src[j] == "\\" else 1
    return min(j + 1, len(src))


def _skip_template(src: str, i: int) -> tuple[int, bool]:
    """`src[i]` 다음부터 템플릿 글을 읽은 자리와, `${` 에서 멈췄는가."""
    j = i + 1
    while j < len(src) and src[j] != "`":
        if src[j] == "\\":
            j += 2
            continue
        if src.startswith("${", j):
            return j + 2, True
        j += 1
    return min(j + 1, len(src)), False


def _skip_regex(src: str, i: int) -> int | None:
    """`src[i]` 의 `/` 가 한 줄 안에서 닫히는 정규식 글이면 끝난 뒤 자리, 아니면 None."""
    j, in_class = i + 1, False
    while j < len(src) and src[j] != "\n":
        ch = src[j]
        if ch == "\\":
            j += 2
            continue
        if ch == "[":
            in_class = True
        elif ch == "]":
            in_class = False
        elif ch == "/" and not in_class:
            j += 1
            while j < len(src) and src[j].isalpha():
                j += 1
            return j
        j += 1
    return None


def js_text(src: str) -> str:
    """JS · TS 글에서 주석만 걷은 글 — 글자(따옴표 · 템플릿) · 정규식 · 코드는 그대로 둔다."""
    out: list[str] = []
    holes: list[int] = []  # 템플릿 `${` 안에서 연 `{` 의 수 — 0 에서 닫히면 템플릿 글로 돌아간다
    prev, i, n = "", 0, len(src)
    while i < n:
        ch = src[i]
        if src.startswith("//", i):
            end = src.find("\n", i)
            i = n if end < 0 else end
            continue
        if src.startswith("/*", i):
            end = src.find("*/", i + 2)
            end = n if end < 0 else end + 2
            out.append("\n" * src.count("\n", i, end) or " ")
            i = end
            continue
        if ch in "'\"":
            end = _skip_quoted(src, i)
            out.append(src[i:end])
            i, prev = end, "a"
            continue
        if ch == "`" or (ch == "}" and holes and holes[-1] == 0):
            if ch == "}":
                holes.pop()
            end, opened = _skip_template(src, i)
            out.append(src[i:end])
            if opened:
                holes.append(0)
            i, prev = end, ("{" if opened else "a")
            continue
        if ch == "/" and (prev == "" or prev in _REGEX_AFTER or prev in _REGEX_WORDS):
            end_regex = _skip_regex(src, i)
            if end_regex is not None:
                out.append(src[i:end_regex])
                i, prev = end_regex, "a"
                continue
        if ch in "{}" and holes:
            holes[-1] += 1 if ch == "{" else -1
        word = _WORD.match(src, i)
        if word:
            out.append(word.group(0))
            i, prev = word.end(), (word.group(0) if word.group(0) in _REGEX_WORDS else "a")
            continue
        out.append(ch)
        if not ch.isspace():
            prev = ch
        i += 1
    return "".join(out)


def css_text(src: str) -> str:
    return re.sub(r"/\*.*?\*/", " ", src, flags=re.DOTALL)


def html_text(src: str) -> str:
    return re.sub(r"<!--.*?-->", " ", src, flags=re.DOTALL)


def py_text(src: str) -> str:
    """파이썬 글에서 주석만 걷은 글 — 문서 글(docstring)과 글자는 그대로다."""
    tokens = tokenize.generate_tokens(io.StringIO(src).readline)
    return tokenize.untokenize(t for t in tokens if t.type != tokenize.COMMENT)


# ---- 훑는 자리 --------------------------------------------------------------------
_MODULES = frozenset({".js", ".mjs"})


def game_files() -> list[Path]:
    """게임 문서의 모든 모듈 — 하위 폴더까지."""
    return sorted(p for p in GAME_DIR.rglob("*") if p.is_file() and p.suffix in _MODULES)


def shell_files() -> list[Path]:
    """커뮤니티 바깥 화면의 시험 밖 파일(시험 · 시험 도우미는 화면에 안 나간다)."""
    return sorted(
        p
        for p in SHELL_DIR.iterdir()
        if p.suffix in {".ts", ".tsx"} and ".test." not in p.name and p.stem != "fakeSocket"
    )


def hub_files() -> list[Path]:
    return sorted(HUB_DIR.glob("community*.py"))


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def scanned_texts() -> dict[str, str]:
    """낱말 그물이 훑는 글 — 이름(저장소 안 자리) → 주석을 걷은 글."""
    readers: list[tuple[list[Path], Callable[[str], str]]] = [
        (game_files(), js_text),
        ([PAGE], html_text),
        ([STYLE], css_text),
        (shell_files(), js_text),
        (hub_files(), py_text),
    ]
    return {
        path.relative_to(PROJECT_ROOT).as_posix(): read(_read(path))
        for paths, read in readers
        for path in paths
    }


def _line(text: str, start: int) -> int:
    return text.count("\n", 0, start) + 1


def word_hits(texts: dict[str, str], words: tuple[str, ...]) -> Iterator[str]:
    """낱말이 든 자리 — `이름:줄 낱말`."""
    for name, text in texts.items():
        for word in words:
            for found in re.finditer(re.escape(word), text):
                yield f"{name}:{_line(text, found.start())} {word}"


def gamble_hits(texts: dict[str, str]) -> Iterator[str]:
    """도박을 떠올리는 낱말이 든 자리 — `이름:줄 낱말`."""
    yield from word_hits(texts, GAMBLE_WORDS)
    stem = re.compile(r"(?<![가-힣])(?:" + "|".join(GAMBLE_STEMS) + ")")
    for name, text in texts.items():
        for found in GAMBLE_EN.finditer(text):
            yield f"{name}:{_line(text, found.start())} {found.group(0)}"
        for found in stem.finditer(text):
            if not any(text.endswith(ok, 0, found.end()) for ok in ALLOWED):
                yield f"{name}:{_line(text, found.start())} {found.group(0)}"


@pytest.fixture(scope="module")
def texts() -> dict[str, str]:
    return scanned_texts()


# ---- 그물이 제대로 훑는가 ----------------------------------------------------------
def test_comments_are_skipped_and_text_is_kept() -> None:
    """심은 글 — 주석의 낱말은 안 걸리고, 글자 · 템플릿 · 정규식 뒤 글자 속 낱말은 걸린다."""
    planted = "\n".join(
        [
            "// 도박 — 주석",
            "/* 카지노\n 여러 줄 주석 */",
            "const a = '말 걸기', b = \"보내기 · 꺼내기\";",
            "const r = /'/, c = 'x' / 2; // 잭팟",
            "const t = `복권 ${a ? '뽑기' : `룰렛 ${b}`} 끝`;",
            "const u = 'http://a/b'; // 확률",
            "const v = '내기 한 판', w = 'Bet';",
        ]
    )
    text = js_text(planted)
    hits = sorted(hit.split(" ", 1)[1] for hit in gamble_hits({"planted": text}))
    assert hits == ["Bet", "내기", "룰렛", "복권", "뽑기"]
    assert "http://a/b" in text and "말 걸기" in text and "/'/" in text
    assert list(gamble_hits({"py": py_text("x = '보내기'  # 도박\n")})) == []
    assert list(gamble_hits({"py": py_text('"""잭팟"""\n')})) == ["py:1 잭팟"]


def test_the_net_reads_every_place() -> None:
    texts = scanned_texts()
    for must in (
        "frontend/village/game.js",
        "frontend/village/ui.js",
        "frontend/village/feats/shop.js",
        "frontend/village/rules/econ.js",
        "frontend/village.html",
        "frontend/village/village.css",
        "frontend/src/screens/community/texts.ts",
        "src/capa_simulation/api/community_games.py",
    ):
        assert must in texts, must
    assert [name for name, text in texts.items() if not text.strip()] == []
    # 화면 글이 실제로 남는다 — 주석 걷기가 글자를 먹지 않는다
    assert "보내기" in texts["frontend/village.html"]
    assert "말 걸기" in texts["frontend/village/ui.js"]
    # 주석은 걷힌다 — 다른 뜻으로 쓰인 머리 줄
    assert "// ----" in _read(GAME_DIR / "feats" / "play.js")
    assert "// ----" not in texts["frontend/village/feats/play.js"]


def test_no_gambling_words(texts: dict[str, str]) -> None:
    assert list(gamble_hits(texts)) == []


def test_allowed_phrases_are_still_in_use(texts: dict[str, str]) -> None:
    """흔한 말로 비켜 준 것은 지금도 화면 글에 있다 — 안 쓰이면 목록에서 뺀다."""
    assert [ok for ok in ALLOWED if not any(ok in text for text in texts.values())] == []


# ---- 표 id 앞부분 -----------------------------------------------------------------
def _ids(spaced: str) -> list[str]:
    """띄어 적은 id 목록. 이름에 띈칸이 있는 표는 「/」 로 나눈다."""
    return spaced.split("/") if "/" in spaced else spaced.split()


# 지금(③ 바퀴 5 앞) 표의 차례 — 끝에만 덧붙인다. 차림 자리의 줄 0 은 「그대로 · 없음」(id 빈 글)
G9_PREFIX: dict[str, Any] = {
    "furniture": _ids(
        "bed table chair plant shelf rug lamp sofa frame teddy bowl clock bunk nightstand"
        " closet dresser armchair fireplace cabinet gramophone sink cooktop fridge"
        " dining_chair curtain mirror wreath string_lights round_rug runner checker_mat"
        " big_rug moon_lamp paper_lamp candles wall_lamp"
    ),
    "walls": _ids(
        "크림 꽃무늬/민트 줄무늬/나무 판자/하늘 물방울/분홍 잔꽃/연두 세로줄/붉은 벽돌/밤하늘 별"
    ),
    "floors": _ids(
        "밝은 나무/체크 타일/짙은 나무/분홍 카펫/하얀 나무/하늘 타일/빗살 나무/초록 카펫"
    ),
    "farm_tiles": _ids("dirt stone deck bloom_pink bloom_yellow bloom_violet fence wall hedge"),
    "farm_items": _ids(
        "scarecrow birdhouse lantern haybale planter woodpile garden_chair parasol well swing"
        " windmill signpost farm_lamp farm_bush"
    ),
    "lx": _ids("eye hair hairc top bottom shoes hat item head suit"),
    "wear": {
        "eye": ["", *_ids("eye_round eye_shine eye_smile")],
        "hair": ["", *_ids("hair_bob hair_twin hair_curl")],
        "hairc": ["", *_ids("hairc_silver hairc_rose hairc_sky hairc_violet")],
        "top": ["", *_ids("top_stripe top_hood top_apron")],
        "bottom": ["", *_ids("bottom_short bottom_skirt")],
        "shoes": ["", *_ids("shoes_red shoes_white shoes_black shoes_yellow")],
        "hat": ["", *_ids("hat_ribbon hat_flower hat_straw hat_wool hat_chef hat_crown")],
        "item": ["", *_ids("item_blush item_glasses item_scarf item_shades")],
        "head": ["", *_ids("head_bear head_cat head_dog head_rabbit head_chick head_frog")]
        + _ids("head_panda head_fox"),
        "suit": ["", *_ids("suit_bear suit_rabbit suit_cat suit_penguin suit_sheep suit_dino")],
    },
    "crops": _ids("무 딸기 해바라기"),
    "hairs": _ids("짧은 머리/긴 머리/올림 머리/챙 모자"),
}

_TABLES = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
(async () => {
  const R = {};
  for (const [k, url] of Object.entries(input.urls)) R[k] = await import(url);
  const { house: H, decor: D, look: L, farm: F } = R;
  return {
    furniture: H.FURN_ALL.map((f) => f.id), walls: H.WALLS_ALL.map((w) => w.n),
    floors: H.FLOORS_ALL.map((w) => w.n), farm_tiles: D.FTILE.map((f) => f.id),
    farm_items: D.FDECO.map((f) => f.id), lx: [...L.LX],
    wear: Object.fromEntries(Object.keys(L.WEAR).map((s) => [s, L.WEAR[s].map((r) => r.id)])),
    crops: F.CROPS.map((c) => c.n), hairs: [...L.HAIRS],
  };
})().then(
  (out) => process.stdout.write(JSON.stringify(out)),
  (e) => { process.stderr.write(String((e && e.stack) || e)); process.exit(1); },
);
"""
_RULES = {"house": "house.js", "decor": "decor.js", "look": "look.js", "farm": "farm.js"}


@pytest.fixture(scope="module")
def tables() -> dict[str, Any]:
    urls = {name: (GAME_DIR / "rules" / file).as_uri() for name, file in _RULES.items()}
    got: dict[str, Any] = run_js_json(
        _TABLES, what="village tables", stdin=json.dumps({"urls": urls})
    )
    return got


def shifted(tables: dict[str, Any], pinned: dict[str, Any]) -> list[str]:
    """앞부분이 달라진 표 이름(자리마다 줄이 있는 표는 `<표>.<자리>`). 끝에 덧붙인 줄은 본다."""
    out: list[str] = []
    for name, want in pinned.items():
        have = tables[name]
        if isinstance(want, dict):
            out += [
                f"{name}.{slot}"
                for slot, rows in want.items()
                if have.get(slot, [])[: len(rows)] != rows
            ]
        elif have[: len(want)] != want:
            out.append(name)
    return out


def test_g9_tables_only_grow_at_the_end(tables: dict[str, Any]) -> None:
    assert shifted(tables, G9_PREFIX) == []
    # 자리 이름이 곧 차림 글의 자리다 — 표의 자리 차례도 LX 와 같다
    assert list(tables["wear"]) == tables["lx"]


def test_ids_stay_unique(tables: dict[str, Any]) -> None:
    """같은 id 가 둘이면 저장(산 것 · 창고)이 어느 줄인지 모른다. 가구 · 농장 물건은 창고가 같다."""
    for name in ("furniture", "farm_tiles", "farm_items"):
        assert len(set(tables[name])) == len(tables[name]), name
    assert not set(tables["furniture"]) & set(tables["farm_items"])
    worn = [row for rows in tables["wear"].values() for row in rows if row]
    assert len(set(worn)) == len(worn)


def test_a_moved_row_is_caught() -> None:
    """심은 표 — 끝에 덧붙이면 그대로, 앞을 바꾸거나 사이에 끼우면 걸린다."""
    pinned = {"farm_tiles": ["dirt", "stone"], "wear": {"hat": ["", "hat_ribbon"]}}
    grown = {"farm_tiles": ["dirt", "stone", "moss"], "wear": {"hat": ["", "hat_ribbon", "x"]}}
    swapped = {"farm_tiles": ["stone", "dirt"], "wear": {"hat": ["", "x", "hat_ribbon"]}}
    assert shifted(grown, pinned) == []
    assert shifted(swapped, pinned) == ["farm_tiles", "wear.hat"]


# ---- G10 — 가축 · 반려 ------------------------------------------------------------
G10_PREFIX: dict[str, Any] = {
    "herd": _ids("hen sheep cow"),
    "pet_kinds": _ids("개 고양이"),
    "pet_look": {
        "fur": _ids("크림 황토 갈색 밤색 회색 까망 하양 주황"),
        "pat": _ids("민무늬/양말/등 안장/얼룩/줄무늬/밝은 배/귀 · 발 · 꼬리/얼굴 반쪽"),
        "patc": _ids("크림 황토 갈색 밤색 회색 까망 하양 주황"),
        "ear": _ids("선 귀/처진 귀/접힌 귀/큰 귀"),
        "tail": _ids("말린 꼬리/긴 꼬리/짧은 꼬리/복슬 꼬리"),
        "eye": _ids("까만 눈/노란 눈/초록 눈/파란 눈/밤색 눈/웃는 눈"),
        "face": _ids("보통 얼굴/도톰한 볼/발그레한 볼/다른 색 주둥이"),
    },
    "pet_wear": [
        [wear, slot]
        for slot, row in enumerate(
            [
                "pet_h_ribbon pet_h_straw pet_h_wool pet_h_crown",
                "pet_n_bell pet_n_bandana pet_n_bow pet_n_scarf",
                "pet_c_stripe pet_c_knit pet_c_rain pet_c_cape",
            ]
        )
        for wear in _ids(row)
    ],
}

_ANIMALS = r"""
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
(async () => {
  const K = await import(input.urls.herd), P = await import(input.urls.pet);
  return {
    herd: K.KINDS.map((k) => k.id), pet_kinds: [...P.PKINDS],
    pet_look: Object.fromEntries(Object.entries(P.PLOOK).map(([k, v]) => [k, [...v]])),
    pet_wear: P.PWEAR.map((w) => [w.id, w.slot]), reserved: [...P.RESERVED],
  };
})().then(
  (out) => process.stdout.write(JSON.stringify(out)),
  (e) => { process.stderr.write(String((e && e.stack) || e)); process.exit(1); },
);
"""


@pytest.fixture(scope="module")
def animals() -> dict[str, Any]:
    urls = {name: (GAME_DIR / "rules" / f"{name}.js").as_uri() for name in ("herd", "pet")}
    got: dict[str, Any] = run_js_json(
        _ANIMALS, what="village animal tables", stdin=json.dumps({"urls": urls})
    )
    return got


def test_g10_tables_only_grow_at_the_end(animals: dict[str, Any]) -> None:
    assert shifted(animals, G10_PREFIX) == []
    # 생김새 자리의 차례가 곧 글자 자리다 — 자리도 끝에만 는다
    look = list(animals["pet_look"])
    assert look[: len(G10_PREFIX["pet_look"])] == list(G10_PREFIX["pet_look"])
    for name in ("herd", "pet_kinds"):
        assert len(set(animals[name])) == len(animals[name]), name
    worn = [wear for wear, _slot in animals["pet_wear"]]
    assert len(set(worn)) == len(worn)


def test_pet_names_refuse_the_hub_words(animals: dict[str, Any]) -> None:
    """반려동물 이름이 거르는 사칭 낱말이 허브 아이디 규칙과 같다(test_village_pet 과 같은 줄)."""
    assert tuple(animals["reserved"]) == RESERVED_WORDS


def game_texts(texts: dict[str, str]) -> dict[str, str]:
    """게임 글 — 게임 문서의 모듈과 문서."""
    names = {p.relative_to(PROJECT_ROOT).as_posix() for p in [*game_files(), PAGE]}
    return {name: text for name, text in texts.items() if name in names}


def test_no_pet_nagging_words(texts: dict[str, str]) -> None:
    game = game_texts(texts)
    assert "frontend/village/feats/pet.js" in game and "frontend/village.html" in game
    assert list(word_hits(game, PET_NAG)) == []


def test_the_gamble_net_reads_the_animal_files(texts: dict[str, str]) -> None:
    for name in ("rules/herd.js", "rules/pet.js", "feats/ranch.js", "feats/pet.js", "art/pets.js"):
        assert f"frontend/village/{name}" in texts, name
