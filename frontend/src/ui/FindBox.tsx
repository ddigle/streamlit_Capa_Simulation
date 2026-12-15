// Purpose: 표 찾기 상자 — 지금 glide 찾기(gdg-search-bar)처럼 표 오른쪽 위에 뜬 상자(입력 · ↑ ↓ × · 아랫줄 결과 글), 읽기 표(DataTable) · 로컬 편집 표(LocalBar) · Space 층 표(FloorTable)가 함께 쓴다.
// 잰 값(두 앱 Static Capa 경고 표 · Admin Proc Rename, w12-tables-ui gprobe2): 상자는 표 둘레 안쪽 위 · 오른쪽 7px(표 상자에서 8px), 폭 80% · 최대 19rem ·
// 최소 6rem, 안쪽 7px 8px, 바탕 앱 바탕 · 테두리 1px(밝게 바탕과 같은 색 · 어둡게 테두리 색) · 둥글기 8px · 그림자(밝게 0 4px 16px 검정 16% · 어둡게
// 없음 — 칸 판과 같은 꼴). 입력 칸은 앱 바탕 · 테두리 없음 · 안쪽 1px 2px · 글 sm, 단추 셋은 글자색 80% · 아이콘 1rem(glide 그림 그대로),
// 아랫줄은 글 twoSm · 위 0.25rem — 글을 치기 전에는 안내 글, 친 뒤에는 결과 글(「n results」 — 지금 glide 와 같은 글).
import type { KeyboardEvent as ReactKeyboardEvent, RefObject } from 'react'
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

/** 표 오른쪽 위에 뜬 찾기 상자 — 부르는 쪽 그릇(위치 기준 — 읽기 표는 찾기 자리 띠 · 로컬 편집 표는 .cg-root)이 표 상자와 같은 왼쪽 위를 가져야 한다. */
export function FindBox({ query, count, onQuery, onStep, onClose, onKeyDown, inputRef, dataKey }: FindBoxProps) {
  const none = !count
  return (
    // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role
    <div className="capa-find" role="search" data-key={dataKey}>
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
