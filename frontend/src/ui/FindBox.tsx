// Purpose: 표 찾기 상자 — 지금 glide 찾기(gdg-search-bar)처럼 표 오른쪽 위에 뜬 상자(입력 · ↑ ↓ × · 아랫줄 결과 글), 읽기 표(DataTable) · 로컬 편집 표(LocalBar) · Space 층 표(FloorTable)가 함께 쓴다. 지금 결과 칸을 덮게 되면 비킨다.
// 잰 값(두 앱 Static Capa 경고 표 · Admin Proc Rename, w12-tables-ui gprobe2): 상자는 표 둘레 안쪽 위 · 오른쪽 7px(표 상자에서 8px), 폭 80% · 최대 19rem ·
// 최소 6rem, 안쪽 7px 8px, 바탕 앱 바탕 · 테두리 1px(밝게 바탕과 같은 색 · 어둡게 테두리 색) · 둥글기 8px · 그림자(밝게 0 4px 16px 검정 16% · 어둡게
// 없음 — 칸 판과 같은 꼴). 입력 칸은 앱 바탕 · 테두리 없음 · 안쪽 1px 2px · 글 sm, 단추 셋은 글자색 80% · 아이콘 1rem(glide 그림 그대로),
// 아랫줄은 글 twoSm · 위 0.25rem — 글을 치기 전에는 안내 글, 친 뒤에는 결과 글(「n results」 — 지금 glide 와 같은 글).
import { useLayoutEffect, useRef, type KeyboardEvent as ReactKeyboardEvent, type RefObject } from 'react'
import { resultLabel } from './table.ts'

export const FIND_TEXT = {
  input: '찾기',
  prompt: '검색어를 입력하세요',
  prev: '앞 찾은 칸',
  next: '다음 찾은 칸',
  close: '찾기 닫기',
} as const

/** glide 찾기 상자 단추 그림(Streamlit 번들 kc · Ac · jc 그대로 — 512 판, 굵기 48 · 48 · 32). */
function FindIcon(props: { d: string; width: number }) {
  return (
    <svg className="capa-find-icon" viewBox="0 0 512 512" aria-hidden="true" focusable="false">
      <path fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" strokeWidth={props.width} d={props.d} />
    </svg>
  )
}

export interface FindBoxProps {
  query: string
  /** 맞은 칸 수 — 찾을 글이 없으면 null(안내 글). */
  count: number | null
  onQuery: (text: string) => void
  onStep: (dir: 1 | -1) => void
  onClose: () => void
  onKeyDown: (event: ReactKeyboardEvent<HTMLInputElement>) => void
  inputRef?: RefObject<HTMLInputElement | null>
  dataKey?: string
}

/** 지금 결과 칸 — 읽기 표 · Space 층 표는 칸 표지, 로컬 편집 표는 칸 클래스. */
const NOW_CELL = 'td[data-current], .cg-cell.is-match-now'
/** 줄 아래로 비킨 상자와 지금 결과 칸 사이(표 위끝과 상자 사이와 같은 8px). */
const DROP_GAP_PX = 8

/** 상자가 지금 결과 칸을 덮으면 비킨다 — 오른쪽 위(쉬는 자리) ↔ 왼쪽 위, 둘 다 덮으면(좁은 표 · 넓은 칸) 그 줄 바로 아래. 덮지 않으면 선 쪽에 그대로 둔다 —
 *  결과를 걸을 때마다 좌우로 뛰지 않는다. 자리는 겉(screens.css data-place)이 잡고, 아래는 transform 이라 붙는 자리 top(DataTable findCover 가 읽는 값)은 그대로다. */
function stepAside(box: HTMLElement) {
  const cell = (box.closest('.capa-find-rail') ?? box).parentElement?.querySelector(NOW_CELL)
  if (!cell) {
    // 결과가 없거나 글을 지웠다 — 줄 아래로 내려간 상자는 기댈 줄이 없으니 쉬는 자리로 올린다.
    if (box.dataset.place === 'below') delete box.dataset.place
    return
  }
  const at = cell.getBoundingClientRect()
  const clearAt = (side: 'right' | 'left') => {
    if (side === 'left') box.dataset.place = side
    else delete box.dataset.place
    const now = box.getBoundingClientRect()
    return !(at.top < now.bottom && at.bottom > now.top && at.left < now.right && at.right > now.left)
  }
  const left = box.dataset.place === 'left'
  if (clearAt(left ? 'left' : 'right') || clearAt(left ? 'right' : 'left') || clearAt('right')) return
  box.style.setProperty('--capa-find-drop', `${at.bottom - box.getBoundingClientRect().top + DROP_GAP_PX}px`)
  box.dataset.place = 'below'
}

/** 표 오른쪽 위에 뜬 찾기 상자 — 부르는 쪽 그릇(위치 기준 — 읽기 표는 찾기 자리 띠 · 로컬 편집 표는 .cg-root)이 표 상자와 같은 왼쪽 위를 가져야 한다. */
export function FindBox({ query, count, onQuery, onStep, onClose, onKeyDown, inputRef, dataKey }: FindBoxProps) {
  const none = !count
  const box = useRef<HTMLDivElement>(null)
  // 그릴 때마다 — 찾을 글 · 지금 결과 · 표가 굴러 다시 그린 줄이 바뀌면 상자가 덮는 칸도 바뀐다.
  useLayoutEffect(() => {
    if (box.current) stepAside(box.current)
  })
  return (
    // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role
    <div ref={box} className="capa-find" role="search" data-key={dataKey}>
      <div className="capa-find-inner">
        <input
          ref={inputRef}
          className="capa-find-input"
          type="text"
          aria-label={FIND_TEXT.input}
          value={query}
          // 찾기 상자는 열자마자 글을 받는다(지금 glide 찾기와 같다).
          // oxlint-disable-next-line jsx-a11y/no-autofocus
          autoFocus
          autoComplete="off"
          spellCheck={false}
          onChange={(event) => onQuery(event.target.value)}
          onKeyDown={onKeyDown}
        />
        <button type="button" className="capa-find-button" aria-label={FIND_TEXT.prev} disabled={none} onClick={() => onStep(-1)}>
          <FindIcon d="M112 244l144-144 144 144M256 120v292" width={48} />
        </button>
        <button type="button" className="capa-find-button" aria-label={FIND_TEXT.next} disabled={none} onClick={() => onStep(1)}>
          <FindIcon d="M112 268l144 144 144-144M256 392V100" width={48} />
        </button>
        <button type="button" className="capa-find-button" aria-label={FIND_TEXT.close} onClick={onClose}>
          <FindIcon d="M368 368L144 144M368 144L144 368" width={32} />
        </button>
      </div>
      <div className="capa-find-status">
        <output>{count === null ? FIND_TEXT.prompt : resultLabel(count)}</output>
      </div>
    </div>
  )
}
