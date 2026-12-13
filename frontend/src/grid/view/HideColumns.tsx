// Purpose: 범용 편집 그리드 열 숨김 — 작업 줄 글 단추 「열 n개 숨김」 과 그 판(분류 칸 · 달 칸 체크 목록), 숨긴 칸 이름을 이 브라우저에 표마다 기억하는 훅(grid-21 toolbar-lang (가)).
// 단추 · 판은 화면의 작업 줄(생산 계획 GridTab · 기준 정보 작업 줄)에 서고, 편집 표(EditGrid hiddenCols)와 같은 기억을 함께 읽는다(같은 열쇠면 한
// 저장소 — 한쪽을 바꾸면 다른 쪽이 따라 그린다). 기억 열쇠는 칸 폭 장부와 같은 꼴(core/width hiddenStoreKey — 다른 브라우저는 모두 보임). 판 줄 ·
// 「모두 고르기」 는 읽기 표 칸 판과 같은 줄(ui/DataTable PickRow). 첫 칸(늘 고정인 첫 열쇠 칸)은 켜진 채 잠기고 까닭 풍선(grid-23). 글은 서버 껍데기 글 표(grid_drafts HIDE_TEXTS — 결정 4).
import { useCallback, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import { FIRST_PINNED_LOCKED, PickRow, usePickMenu } from '../../ui/DataTable.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { usePopoverDismiss } from '../../ui/modal.ts'
import { hiddenStoreKey, readHidden, writeHidden } from '../core/width.ts'
import type { GridStore, GridTexts } from '../model/store.ts'
import { tbFill, tbNumber, tbText } from './GridToolbar.tsx'

function storage() {
  try {
    return window.localStorage
  } catch {
    return null
  }
}

// 열쇠마다 지금 숨긴 이름(메모리) · 듣는 이 — 저장소를 못 써도 그 회차 안에서는 작업 줄 · 표가 같은 값을 본다.
const memory = new Map<string, readonly string[]>()
const listeners = new Map<string, Set<() => void>>()
const NONE: readonly string[] = []

function snapshot(key: string): readonly string[] {
  if (!memory.has(key)) memory.set(key, readHidden(storage(), key))
  return memory.get(key) ?? NONE
}

function save(key: string, names: readonly string[]): void {
  memory.set(key, names)
  writeHidden(storage(), key, names)
  for (const listener of listeners.get(key) ?? []) listener()
}

/** 시험 · 화면 바꿈에서 메모리 기억을 비운다(저장소는 그대로). */
export function forgetHiddenMemory(): void {
  memory.clear()
}

/** 칸 이름(분류 칸 이름 · 달 칸 이름) — 전체 칸 번호 차례. */
export function columnNames(store: GridStore): string[] {
  return [...store.shell.keyCols.map((column) => column.name), ...store.shell.valueCols]
}

/** 칸 머리 글(판 줄 이름) — 분류 칸은 label, 달 칸은 보일 이름. */
function columnLabel(store: GridStore, c: number): string {
  if (c < store.keyCount) return store.shell.keyCols[c]?.label ?? store.shell.keyCols[c]?.name ?? ''
  return store.shell.valueLabels?.[c - store.keyCount] ?? store.colName(c - store.keyCount)
}

export interface HiddenColumns {
  /** 숨긴 칸(전체 칸 번호). */
  hidden: number[]
  /** 숨길 칸 번호 목록으로 바꾼다(이름으로 기억). */
  setHidden: (cols: readonly number[]) => void
}

/** 표 하나의 숨긴 칸 — 호스트(칸 폭 장부 호스트) · 표 이름 열쇠로 이 브라우저에 기억. 이 표에 없는 이름은 무시(다른 기간 달 칸은 그대로 남김). */
export function useHiddenColumns(host: string, store: GridStore | null): HiddenColumns {
  const key = store ? hiddenStoreKey(host, store.shell.table) : ''
  const subscribe = useCallback(
    (listener: () => void) => {
      if (!key) return () => {}
      let set = listeners.get(key)
      if (!set) {
        set = new Set()
        listeners.set(key, set)
      }
      set.add(listener)
      return () => set.delete(listener)
    },
    [key],
  )
  const names = useSyncExternalStore(subscribe, () => (key ? snapshot(key) : NONE))
  const all = useMemo(() => (store ? columnNames(store) : []), [store])
  // 첫 칸(늘 고정인 첫 열쇠 칸 — core/layout frozen-first-always)은 숨기지 않는다(grid-23) — 기억에 있어도 보인다.
  const hidden = useMemo(() => {
    const picked = new Set(names)
    return all.flatMap((name, c) => (c > 0 && picked.has(name) ? [c] : []))
  }, [all, names])
  const setHidden = useCallback(
    (cols: readonly number[]) => {
      if (!key) return
      const mine = new Set(cols.filter((c) => c > 0).map((c) => all[c]).filter((name): name is string => name !== undefined))
      // 이 표에 지금 없는 이름(다른 조회기간 달)은 남긴다.
      const kept = names.filter((name) => !all.includes(name))
      save(key, [...kept, ...all.filter((name) => mine.has(name))])
    },
    [key, all, names],
  )
  return { hidden, setHidden }
}

/** 작업 줄 글 단추 「열 n개 숨김」 과 판 — 분류 칸 · 달 칸 체크 목록(「모두 고르기」 포함). */
export function HideColumnsButton(props: { store: GridStore; texts: GridTexts | null; columns: HiddenColumns; dataKey: string }) {
  const { store, columns } = props
  const t = (name: string, fallback: string) => tbText(props.texts, name, fallback)
  const [picking, setPicking] = useState(false)
  const box = useRef<HTMLSpanElement>(null)
  // 열면 초점이 판 자체에 선다 — 겉이 같은 읽기 표 · 편집 표 막대 칸 판과 같은 걸음(맞댈 지금 판은 없음 — 보드 MB-KEYS 가).
  const { pickToggle, pickMenu } = usePickMenu(picking, true)
  const close = useCallback(() => setPicking(false), [])
  // 판 끝 Tab 은 겉이 같은 읽기 표 칸 판처럼 돈다(맞댈 지금 판은 없음 — 보드 D7-KEYS ④). 판 자체 · 판 줄의 Esc 는 이 손잡이가 받아
  // 판만 닫고 초점을 단추로 돌린다.
  usePopoverDismiss(picking, close, box, pickToggle, 'cycle')
  const count = columns.hidden.length
  const label = tbFill(t('hideCols', '열 {n}개 숨김'), { n: tbNumber(count) })
  const title = t('hideColsTitle', '열 보이기 · 숨기기')
  const hiddenSet = new Set(columns.hidden)
  const allOn = count === 0
  // 첫 칸은 잠김 — 「모두 고르기」 를 꺼도 남는다.
  const noneOn = count === store.colCount - 1
  return (
    <span className="capa-table-pick cg-hide-cols" ref={box}>
      <button
        ref={pickToggle}
        type="button"
        className="capa-button"
        aria-expanded={picking}
        title={title}
        data-key={props.dataKey}
        data-count={count}
        onClick={() => setPicking((on) => !on)}
      >
        <Icon name="visibility_off" />
        {label}
      </button>
      {picking ? (
        <fieldset ref={pickMenu} className="capa-table-pick-menu" tabIndex={-1} aria-label={title} data-key={`${props.dataKey}_menu`}>
          <div className="capa-table-pick-list">
            <PickRow
              label={t('hideColsAll', '모두 고르기')}
              checked={allOn}
              mixed={!allOn && !noneOn}
              onChange={(checked) => columns.setHidden(checked ? [] : Array.from({ length: store.colCount }, (_value, c) => c))}
              onKeyDown={() => undefined}
            />
            <hr className="capa-table-pick-rule" />
            {Array.from({ length: store.colCount }, (_value, c) => (
              <PickRow
                key={c}
                label={columnLabel(store, c)}
                checked={!hiddenSet.has(c)}
                locked={c === 0 ? t('hideColsLocked', FIRST_PINNED_LOCKED) : undefined}
                onChange={(checked) => columns.setHidden(checked ? columns.hidden.filter((item) => item !== c) : [...columns.hidden, c])}
                onKeyDown={() => undefined}
              />
            ))}
          </div>
        </fieldset>
      ) : null}
    </span>
  )
}
