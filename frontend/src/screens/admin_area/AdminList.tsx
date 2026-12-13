// Purpose: Admin 왼쪽 목록(보드 답 D4-A) — 무리 머리 + 줄(판정이 있는 줄은 둘째 줄에 판정 낱말 + 점) · 발에 「이 등급으로 보기」 와 목록 접기.
// 줄은 세로 탭(role="tab")이다 — 고른 줄 하나가 오른쪽 면 전체를 쓰고(index.tsx), 알림 「그 화면으로」 의 안쪽 탭 길(state/goto.ts
// settleStep — 단추 글 끝이 탭 이름)이 같은 이름으로 그 줄을 누른다. 그래서 판정 줄은 DOM 에서 이름 앞에 두고 서식으로 아래에 그린다
// (글 끝이 이름). 점은 색만으로 뜻을 나르지 않는다(UI-ACC-03 — 곁에 판정 낱말). 접힘은 이 브라우저에만 기억한다(UI-LAY-09).
import { useId, useLayoutEffect, useRef, type ReactNode, type RefObject } from 'react'
import { SCREEN_BOTTOM_PAD } from '../../ui/fitHeight.ts'
import { Icon } from '../../ui/Icon.tsx'

export type Tone = 'ok' | 'wait' | 'bad'
export type ListItem = { id: string; label: string; verdict?: string | undefined; tone?: Tone | undefined }
export type ListGroup = { label: string; items: ListItem[] }

export const FOLD_STORE = 'capa-admin-list-folded'
const FOLD_LABEL = '목록 접기'
const UNFOLD_LABEL = '목록 펴기'

export function readFolded(): boolean {
  try {
    return window.localStorage.getItem(FOLD_STORE) === '1'
  } catch {
    return false
  }
}

export function writeFolded(folded: boolean): void {
  try {
    window.localStorage.setItem(FOLD_STORE, folded ? '1' : '0')
  } catch {
    // 막힌 저장소 — 이 문서 동안만 남는다.
  }
}

/** 줄 단추와 판 칸을 잇는 id(같은 이름은 한 화면에 하나). */
export function tabId(id: string): string {
  return `admin-tab-${id}`
}

export function panelId(id: string): string {
  return `admin-panel-${id}`
}

/** 가장 가까운 굴림 칸(화면 칸 — overflow-y auto · scroll). */
function scrollHost(node: HTMLElement): HTMLElement | null {
  for (let at = node.parentElement; at && at !== document.body; at = at.parentElement) {
    if (/(auto|scroll)/.test(getComputedStyle(at).overflowY)) return at
  }
  return null
}

/** 목록 높이의 위 몫(`--adm-list-offset` — admin.css `.adm-list` 높이 = 창 높이 − 이 몫). 창 높이에서 화면 칸(굴림 칸)의 안쪽 높이(위아래
 *  여백을 뺀 것)를 빼 목록 아래 끝이 화면 칸 아래 여백 위에 서게 한다 — 머리 띠 · 탭 줄이 두 줄이 되는 때처럼 위 높이가 바뀌면 화면 칸
 *  크기가 바뀌어 다시 잰다. 맞춘 편집 표가 보여 화면 칸이 아래 여백을 걷은 동안(data-fit — ui/fitHeight)도 명목 아래 여백
 *  (SCREEN_BOTTOM_PAD)을 빼 목록 아래 끝은 어느 줄에서나 같은 자리다(줄을 옮겨도 뛰지 않고 발 단추가 창 끝에 붙지 않는다). 잰 값이
 *  없으면(재지 못한 칸) admin.css 의 143px(1280 · 1440 × 900 잰 값). 안쪽 높이는 내림해 반 픽셀 넘침(헛 굴림)이 생기지 않게 한다. */
function useListOffset(ref: RefObject<HTMLElement | null>, folded: boolean): void {
  useLayoutEffect(() => {
    const list = ref.current
    const host = list ? scrollHost(list) : null
    if (!list || !host || folded) return undefined
    const measure = () => {
      const style = getComputedStyle(host)
      const bottom = host.dataset['fit'] === undefined ? parseFloat(style.paddingBottom) : SCREEN_BOTTOM_PAD
      const inner = Math.floor(host.getBoundingClientRect().height - parseFloat(style.paddingTop) - bottom)
      if (inner > 0) list.style.setProperty('--adm-list-offset', `${window.innerHeight - inner}px`)
    }
    measure()
    const observer = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(measure)
    observer?.observe(host)
    window.addEventListener('resize', measure)
    return () => {
      observer?.disconnect()
      window.removeEventListener('resize', measure)
    }
  }, [ref, folded])
}

function Row(props: { item: ListItem; active: boolean; onPick: (id: string) => void }) {
  const { item } = props
  return (
    <button
      type="button"
      role="tab"
      id={tabId(item.id)}
      className="adm-list-item"
      aria-selected={props.active}
      aria-controls={panelId(item.id)}
      aria-label={item.verdict ? `${item.label} · ${item.verdict}` : undefined}
      data-key={`admin_list_${item.id}`}
      onClick={() => props.onPick(item.id)}
    >
      {item.verdict ? (
        <span className="adm-list-verdict">
          <span className="adm-dot" data-tone={item.tone ?? 'wait'} aria-hidden="true" />
          <span>{item.verdict}</span>
        </span>
      ) : null}
      <span className="adm-list-name">{item.label}</span>
    </button>
  )
}

export function AdminList(props: {
  groups: ListGroup[]
  active: string
  onPick: (id: string) => void
  folded: boolean
  onFold: (folded: boolean) => void
  /** 발 왼쪽 칸 — 「이 등급으로 보기」(서는 사람만). */
  foot?: ReactNode
}) {
  const base = useId()
  const groups = props.groups.filter((group) => group.items.length > 0)
  const folded = props.folded
  const nav = useRef<HTMLElement>(null)
  useListOffset(nav, folded)
  return (
    <nav ref={nav} className="adm-list" data-folded={folded || undefined} aria-label="Admin Area 목록" data-key="admin_area_list">
      {/* 줄은 모두 Tab 으로 닿는다(새 단축키를 두지 않음 — 앱 단축키 등록표 밖). 접어도 줄은 숨긴 채 남는다 — 알림 「그 화면으로」 의
          안쪽 탭 길(state/goto.ts settleStep)이 그 줄 단추를 눌러 면을 고른다. */}
      <div className="adm-list-scroll" hidden={folded}>
        {groups.map((group, index) => (
          <section key={group.label} className="adm-list-group" data-key={`admin_list_group_${index}`}>
            <h2 className="adm-list-head" id={`${base}-${index}`}>
              {group.label}
            </h2>
            <div role="tablist" aria-orientation="vertical" aria-labelledby={`${base}-${index}`}>
              {group.items.map((item) => (
                <Row key={item.id} item={item} active={item.id === props.active} onPick={props.onPick} />
              ))}
            </div>
          </section>
        ))}
      </div>
      <div className="adm-list-foot">
        {folded ? null : <span className="adm-list-foot-tools">{props.foot}</span>}
        <button
          type="button"
          className="adm-list-fold"
          aria-label={folded ? UNFOLD_LABEL : FOLD_LABEL}
          title={folded ? UNFOLD_LABEL : FOLD_LABEL}
          onClick={() => props.onFold(!folded)}
        >
          <Icon name={folded ? 'chevron_right' : 'chevron_left'} />
        </button>
      </div>
    </nav>
  )
}
