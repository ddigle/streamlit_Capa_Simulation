// Purpose: 설비 마스터 불러오기 줄 — 지금 equipment_master_grid_assets/grid.js 의 drawLoader 꼴.
// 찾기 칸(설비명으로 불러오기 · 제안 여덟
// · 「맞는 n대 모두 불러오기」) → 「공정별 ▾」 · 「조건별 ▾」 팝오버 → 「일정 확인 n대」, 줄 끝 메뉴 「엑셀·CSV」(왼쪽 칸 오른쪽 위 —
// 좁으면 제 줄), 값 줄(「불러온 호기 n대 / 전체 N대」 · 「목록 비우기」 · 「전체 N대 불러오기」 · 못 찾은 설비명), 불러온 호기가
// 없으면 점선 빈 상자(일정 확인 · 전체 불러오기 단추 — 저장된 데이터가 없으면 「엑셀·CSV로 한꺼번에」 · 「+ 새 호기」).
// 설비명 · 공정 · 조건을 행 id 로 푸는 것은 브라우저 몫이고(loaderModel), 결과 글은 서버가 짓는다(알림창 — equipment_loader.load).
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type ClipboardEvent, type KeyboardEvent, type ReactNode } from 'react'
import { useScreenValue } from '../../state/screenValues.ts'
import { SCREEN } from './api.ts'
import {
  CONDITION_LIMIT,
  conditionLabel,
  conditionLockText,
  describeIndex,
  isNameList,
  loadAllLockText,
  loaderFit,
  loaderModel,
  matchConditions,
  matchNames,
  MISSING_LIMIT,
  processRows,
  resolvePicks,
  searchLockText,
  splitNames,
  TOOLS_RESERVE_PX,
  type LoaderModel,
  type Pick,
} from './loaderModel.ts'
import type { LoaderPayload } from './masterTypes.ts'
import './loader.css'
import { GridTip } from './GridTip.tsx'

export type LoadKind = 'names' | 'process' | 'conditions' | 'alerts' | 'all'
export type LoadBody = { kind: LoadKind; ids: string[]; missing: string[]; label: string }

const LT = {
  placeholder: '설비명으로 불러오기 — 일부만 쳐도 되고(WBA), 여러 대는 쉼표·줄바꿈(엑셀 한 열 붙여넣기)',
  searchName: '설비명으로 불러오기',
  go: '불러오기',
  suggestions: '맞는 설비명',
  loadedTail: '불러옴',
  matchAll: (count: number) => `맞는 ${count.toLocaleString()}대 모두 불러오기`,
  process: '공정별',
  processName: '공정으로 불러오기',
  processFind: '공정 이름 찾기',
  conditions: '조건별',
  conditionsName: '조건으로 불러오기',
  conditionsTip: '조건으로 불러오기 — 칸과 값을 골라 모두 맞는 호기를 불러옵니다',
  conditionColumn: (index: number) => `조건 칸 ${index}`,
  conditionValue: (index: number) => `조건 값 ${index}`,
  pickValue: '값 고르기',
  dropCondition: '조건 빼기',
  addCondition: '+ 조건 더하기',
  matchRows: (count: number) => `맞는 ${count.toLocaleString()}대 불러오기`,
  alerts: (count: number) => `일정 확인 ${count.toLocaleString()}대`,
  // 불러오기 줄은 줄인 이름 「일정 확인」 이다 — 원래 뜻은 풍선이 말한다.
  alertsTip: '일정 확인 필요 — 일정이 지났는데 실적이 없거나, 상태와 실적이 맞지 않는 호기',
  alertsLabel: '일정 확인',
  loadedHead: '불러온 호기 ',
  loadedTail2: (total: number) => `대 / 전체 ${total.toLocaleString()}대`,
  clear: '목록 비우기',
  loadAll: (total: number) => `전체 ${total.toLocaleString()}대 불러오기`,
  allLabel: '전체',
  missing: (names: readonly string[]) => `못 찾은 설비명: ${names.join(', ')}`,
  listLabel: '설비명 목록',
  firstEmpty: '저장된 설비 데이터가 없습니다',
  firstTip: '첫 데이터는 「엑셀·CSV로 한꺼번에」 로 붙여 넣고, 「저장 전 변경」 에서 리비전을 저장합니다',
  import: '엑셀·CSV로 한꺼번에',
  newUnit: '+ 새 호기',
  empty: '불러온 호기가 없습니다',
  emptyTip: '고칠 호기를 먼저 불러옵니다 — 위 칸에 설비명을 치거나, 메일·엑셀의 설비명 목록을 붙여 넣거나, 「공정별」 로 불러옵니다',
  alertsLoad: (count: number) => `일정 확인 ${count.toLocaleString()}대 불러오기`,
} as const

/** 새 화면에만 있는 「일정 없음 n대」 글 — 위 `LT` 는 지금 표 글을 옮긴 표라 섞지 않는다. */
const UNSCHEDULED = {
  button: (count: number) => `일정 없음 ${count.toLocaleString()}대`,
  tip: '이 설비 시나리오에 일정이 없는 호기를 불러옵니다',
  /** 넣는 단추가 서는 등급에만 잇는다. */
  how: ' — 「이 시나리오에 넣기」 로 넣습니다',
  label: '일정 없음',
} as const

function SearchGlyph() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" aria-hidden="true">
      <circle cx="11" cy="11" r="7" />
      <path d="M20 20l-3.5-3.5" />
    </svg>
  )
}

function Caret() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M6 9l6 6 6-6" />
    </svg>
  )
}

/** 잠긴 단추 — 꺼진 단추는 풍선을 못 받아 감싼 칸이 까닭을 든다(설계 규칙 UI-INP-07 — 지금 grid.js tipWrap 의 표 부품 풍선). */
function Locked(props: { reason: string; children: ReactNode }) {
  return (
    <GridTip reason={props.reason} className="eql-tip">
      {props.children}
    </GridTip>
  )
}

/** 팝오버가 화면 오른쪽 밖으로 나가면 왼쪽으로 당길 px(왼쪽 끝 margin 은 남김 — 지금 popoverShift). */
export function popoverShift(left: number, width: number, viewport: number, margin: number): number {
  const over = left + width - (viewport - margin)
  if (over <= 0) return 0
  return -Math.min(over, Math.max(left - margin, 0))
}

function Popover(props: {
  label: string
  fullName: string
  title: string
  open: boolean
  wide?: boolean
  testId: string
  onToggle: (open: boolean) => void
  children: ReactNode
}) {
  const { open, onToggle } = props
  const wrap = useRef<HTMLDivElement>(null)
  const panel = useRef<HTMLElement>(null)
  const toggle = useRef<HTMLButtonElement>(null)
  useEffect(() => {
    if (!open) return
    const onDown = (event: MouseEvent) => {
      if (wrap.current && !wrap.current.contains(event.target as Node)) onToggle(false)
    }
    // 패널 · 여는 단추 안에서 누른 Esc 는 닫고 초점을 여는 단추로 돌린다(바깥 칸의 Esc 는 건드리지 않는다).
    const onKey = (event: globalThis.KeyboardEvent) => {
      if (event.key !== 'Escape' || !wrap.current?.contains(document.activeElement)) return
      event.stopPropagation()
      onToggle(false)
      toggle.current?.focus()
    }
    document.addEventListener('mousedown', onDown)
    document.addEventListener('keydown', onKey, true)
    return () => {
      document.removeEventListener('mousedown', onDown)
      document.removeEventListener('keydown', onKey, true)
    }
  }, [open, onToggle])
  useLayoutEffect(() => {
    const node = panel.current
    if (!open || !node) return
    node.style.left = ''
    const rect = node.getBoundingClientRect()
    const shift = popoverShift(rect.left, rect.width, document.documentElement.clientWidth, 8)
    if (shift) node.style.left = `${shift}px`
    // 열자마자 누른 Esc 가 패널에 닿게 — 패널 안 첫 칸으로(이미 안이면 그대로).
    if (!node.contains(document.activeElement)) node.querySelector<HTMLElement>('input, select, button')?.focus()
  }, [open])
  return (
    <div
      className="eql-pop-wrap"
      ref={wrap}
      onBlur={(event) => {
        const next = event.relatedTarget as Node | null
        if (open && next && wrap.current && !wrap.current.contains(next)) onToggle(false)
      }}
    >
      <button
        ref={toggle}
        type="button"
        className="eql-btn"
        title={props.title}
        aria-haspopup="dialog"
        aria-expanded={open}
        data-testid={props.testId}
        onClick={() => onToggle(!open)}
      >
        {props.label} <Caret />
      </button>
      {open ? (
        <section ref={panel} className={`eql-pop${props.wide ? ' eql-pop-wide' : ''}`} aria-label={props.fullName}>
          {props.children}
        </section>
      ) : null}
    </div>
  )
}

function SearchBox(props: { model: LoaderModel; loaded: ReadonlySet<string>; onLoad: (body: LoadBody) => void; disabled: boolean }) {
  const { model, onLoad } = props
  const [query, setQuery] = useState('')
  const [focused, setFocused] = useState(false)
  const [active, setActive] = useState(-1)
  const input = useRef<HTMLInputElement>(null)
  const trimmed = query.trim()
  const matched = useMemo(() => (trimmed && !isNameList(query) ? matchNames(trimmed, model.names) : null), [trimmed, query, model.names])
  const shown = focused && matched && matched.found.length ? matched.found.slice(0, 8) : []
  const options = shown.length ? shown.length + (matched && matched.found.length > 1 ? 1 : 0) : 0

  const clear = () => {
    setQuery('')
    setActive(-1)
  }
  const loadQuery = () => {
    if (!trimmed) return
    const found = matchNames(trimmed, model.names)
    const label = found.list ? LT.listLabel : `「${trimmed}」`
    clear()
    input.current?.focus()
    onLoad({ kind: 'names', ids: found.found.map((index) => model.ids[index] ?? ''), missing: found.missing.slice(0, MISSING_LIMIT), label })
  }
  const loadOne = (index: number) => {
    clear()
    onLoad({ kind: 'names', ids: [model.ids[index] ?? ''], missing: [], label: model.names[index] ?? '' })
  }
  const onKey = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === 'Enter') {
      event.preventDefault()
      if (active >= 0 && active < shown.length) loadOne(shown[active] ?? 0)
      else loadQuery()
    } else if (event.key === 'Escape') {
      event.preventDefault()
      clear()
    } else if ((event.key === 'ArrowDown' || event.key === 'ArrowUp') && options) {
      event.preventDefault()
      const step = event.key === 'ArrowDown' ? 1 : -1
      setActive((current) => (current + step + options) % options)
    }
  }
  const onPaste = (event: ClipboardEvent<HTMLInputElement>) => {
    const text = event.clipboardData.getData('text/plain') || ''
    if (!/[\r\n\t]/.test(text.trim())) return
    event.preventDefault()
    setQuery(splitNames(text.replace(/\r/g, '')).join(', '))
    setActive(-1)
  }
  const lock = props.disabled ? ' ' : searchLockText(query)
  return (
    <div className="eql-search-wrap">
      <label className="eql-search">
        <SearchGlyph />
        <input
          ref={input}
          type="text"
          value={query}
          placeholder={LT.placeholder}
          title={LT.placeholder}
          aria-label={LT.searchName}
          autoComplete="off"
          data-testid="equipment_loader_names"
          onChange={(event) => {
            setQuery(event.currentTarget.value)
            setActive(-1)
          }}
          onFocus={() => setFocused(true)}
          onBlur={() => setFocused(false)}
          onKeyDown={onKey}
          onPaste={onPaste}
        />
        <Locked reason={lock.trim()}>
          {/* 찾기 칸 label 안 단추 — 이름은 제 글(label 이 붙이는 이름이 아니라). */}
          <button
            type="button"
            className="eql-btn eql-btn-small eql-btn-primary"
            aria-label={LT.go}
            disabled={Boolean(lock)}
            onClick={loadQuery}
            data-testid="equipment_loader_load"
          >
            {LT.go}
          </button>
        </Locked>
      </label>
      {shown.length ? (
        // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role -- 찾기 칸 제안 목록(지금 grid.js emg-pop listbox — 위아래 키로 고름)
        <div className="eql-pop eql-pop-full" role="listbox" aria-label={LT.suggestions}>
          {shown.map((index, order) => (
            <button
              key={model.ids[index]}
              type="button"
              // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role -- 제안 한 줄(누르면 그 호기를 불러옴)
              role="option"
              aria-selected={active === order}
              className={`eql-option${active === order ? ' is-active' : ''}`}
              onMouseDown={(event) => event.preventDefault()}
              onClick={() => loadOne(index)}
            >
              <b>{model.names[index]}</b>
              <span className="eql-muted">{model.codes.length ? describeIndex(model, index) : ''}</span>
              {props.loaded.has(model.ids[index] ?? '') ? <span className="eql-tail">{LT.loadedTail}</span> : null}
            </button>
          ))}
          {matched && matched.found.length > 1 ? (
            <button
              type="button"
              // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role -- 「맞는 n대 모두 불러오기」 제안 줄
              role="option"
              aria-selected={active === shown.length}
              className={`eql-option${active === shown.length ? ' is-active' : ''}`}
              onMouseDown={(event) => event.preventDefault()}
              onClick={loadQuery}
            >
              <b>{LT.matchAll(matched.found.length)}</b>
              <span className="eql-tail">Enter</span>
            </button>
          ) : null}
        </div>
      ) : null}
    </div>
  )
}

function ProcessList(props: { loader: LoaderPayload; onPick: (label: string) => void }) {
  const [find, setFind] = useState('')
  const needle = find.trim().toLowerCase()
  return (
    <>
      <input className="eql-input" placeholder={LT.processFind} aria-label={LT.processFind} value={find} onChange={(event) => setFind(event.currentTarget.value)} />
      <div className="eql-pop-list">
        {props.loader.processes
          .filter(([label]) => !needle || String(label).toLowerCase().includes(needle))
          .map(([label, count]) => (
            <button key={label} type="button" className="eql-option" onClick={() => props.onPick(label)}>
              <span>{label}</span>
              <span className="eql-tail">{Number(count).toLocaleString()}대</span>
            </button>
          ))}
      </div>
    </>
  )
}

function Conditions(props: { model: LoaderModel; onLoad: (body: LoadBody) => void }) {
  const { model } = props
  const first = Math.max(model.columns.indexOf('동'), 0)
  // 조건은 화면을 떠났다 와도 남는다(지금 브라우저 상태 S.conds — 탭을 살려 두는 새 판은 화면 값 칸).
  const [stored, setPicks] = useScreenValue<Pick[] | null>(SCREEN, 'master.loaderConditions', null)
  const valid = (stored ?? []).filter((pick) => pick.col >= 0 && pick.col < model.columns.length)
  const picks = valid.length ? valid : [{ col: first, text: null }]
  // 값은 글로 기억한다 — 목록에서 사라진 값은 「값 고르기」 로 돌아간다.
  const resolved = resolvePicks(picks, model.values)
  const shown = picks.map((pick, index) => (resolved[index]?.value === null ? { ...pick, text: null } : pick))
  const count = model.names.length
  const picked = resolved.filter((pick) => pick.value !== null)
  const rows = picked.length ? matchConditions(model.codes, picked, count) : []
  const set = (next: Pick[]) => setPicks(next)
  return (
    <>
      {shown.map((pick, index) => {
        const before = matchConditions(model.codes, resolved.slice(0, index), count)
        const counts = new Map<number, number>()
        for (const row of before) {
          const code = model.codes[pick.col]?.[row] ?? -1
          counts.set(code, (counts.get(code) ?? 0) + 1)
        }
        const value = resolved[index]?.value
        return (
          <div className="eql-cond" key={index}>
            <select
              aria-label={LT.conditionColumn(index + 1)}
              value={String(pick.col)}
              onChange={(event) => set(shown.map((item, k) => (k === index ? { col: Number(event.currentTarget.value), text: null } : item)))}
            >
              {model.columns.map((name, k) => (
                <option key={name} value={String(k)}>
                  {name}
                </option>
              ))}
            </select>
            <select
              aria-label={LT.conditionValue(index + 1)}
              value={value === null || value === undefined ? '' : String(value)}
              onChange={(event) => {
                const raw = event.currentTarget.value
                const text = raw === '' ? null : String(model.values[pick.col]?.[Number(raw)] ?? '')
                set(shown.map((item, k) => (k === index ? { ...item, text } : item)))
              }}
            >
              <option value="">{LT.pickValue}</option>
              {(model.values[pick.col] ?? []).map((item, code) =>
                counts.has(code) ? (
                  <option key={code} value={String(code)}>
                    {`${item || '(빈칸)'} (${(counts.get(code) ?? 0).toLocaleString()})`}
                  </option>
                ) : null,
              )}
            </select>
            {shown.length > 1 ? (
              <button type="button" className="eql-icon" aria-label={LT.dropCondition} title={LT.dropCondition} onClick={() => set(shown.filter((_, k) => k !== index))}>
                <span className="capa-icon" aria-hidden="true">
                  close
                </span>
              </button>
            ) : null}
          </div>
        )
      })}
      <div className="eql-row-buttons">
        {shown.length < CONDITION_LIMIT ? (
          <button type="button" className="eql-btn eql-btn-small" onClick={() => set([...shown, { col: Math.max(model.columns.indexOf('Qual상태'), 0), text: null }])}>
            {LT.addCondition}
          </button>
        ) : null}
        <Locked reason={conditionLockText(picked.length, rows.length)}>
          <button
            type="button"
            className="eql-btn eql-btn-small eql-btn-primary"
            disabled={!rows.length}
            onClick={() => props.onLoad({ kind: 'conditions', ids: rows.map((row) => model.ids[row] ?? ''), missing: [], label: conditionLabel(model, picked) })}
          >
            {LT.matchRows(rows.length)}
          </button>
        </Locked>
      </div>
    </>
  )
}

export function Loader(props: {
  loader: LoaderPayload | null
  ready: boolean
  /** 열람 · 실무 등급(표를 고치지 못함) — 서지 않는 단추로 안내하지 않는다. */
  readOnly?: boolean
  /** 표에서 줄을 고른 동안 — 찾기 줄 · 메뉴는 자리를 지킨 채 숨고(값 줄은 남음) 고른 줄 띠가 그 위에 선다. */
  selecting?: boolean
  onLoad: (body: LoadBody) => void
  onClear: () => void
  onImport: () => void
  onNew: () => void
  menu: ReactNode
}) {
  const { loader, onLoad } = props
  const model = useMemo(() => loaderModel(loader), [loader])
  const root = useRef<HTMLDivElement>(null)
  const [fit, setFit] = useState<'' | 'stack' | 'tight'>('')
  const [pop, setPop] = useState<'process' | 'conditions' | null>(null)
  const reserve = props.menu ? TOOLS_RESERVE_PX : 0
  useLayoutEffect(() => {
    const node = root.current
    if (!node) return
    const measure = () => {
      const width = node.clientWidth
      // 숨은 화면에서는 폭이 0 이다 — 화면을 다시 열어 폭이 생기면 관찰자가 다시 고른다.
      if (width) setFit(loaderFit(width, reserve))
    }
    measure()
    if (typeof ResizeObserver !== 'function') return
    const observer = new ResizeObserver(measure)
    observer.observe(node)
    return () => observer.disconnect()
  }, [reserve])
  const toggle = useCallback((name: 'process' | 'conditions') => (open: boolean) => setPop(open ? name : null), [])
  const onProcess = useMemo(() => toggle('process'), [toggle])
  const onConditions = useMemo(() => toggle('conditions'), [toggle])

  const loaded = useMemo(() => new Set(loader?.loaded ?? []), [loader])
  const alertIds = loader?.alertIds ?? []
  const unscheduledIds = loader?.unscheduledIds ?? []
  const total = loader?.total ?? 0
  const listed = loader?.loaded.length ?? 0
  // 불러온 수는 전체(살아 있는 호기)와 같은 기준 — 지울 목록에 든 호기는 표에 남아도 세지 않는다.
  const shown = loader?.loadedCount ?? listed
  const missing = loader?.missing ?? []
  const off = !props.ready
  const load = (body: LoadBody) => {
    setPop(null)
    onLoad(body)
  }
  const loadAlerts = () => load({ kind: 'alerts', ids: [...alertIds], missing: [], label: LT.alertsLabel })
  // 갈래는 조건으로 고른 호기와 같다 — 서버 불러오기는 받은 행 id 와 이름만 본다.
  const loadUnscheduled = () => load({ kind: 'conditions', ids: [...unscheduledIds], missing: [], label: UNSCHEDULED.label })
  const loadAll = () => load({ kind: 'all', ids: [], missing: [], label: LT.allLabel })
  const allLock = loadAllLockText(shown, total)

  let empty: ReactNode = null
  if (loader && !listed) {
    empty = loader.firstData ? (
      <div className="eql-empty" title={LT.firstTip} data-testid="equipment_loader_empty">
        <b>{LT.firstEmpty}</b>
        <div className="eql-row-buttons">
          <button type="button" className="eql-btn eql-btn-primary" onClick={props.onImport} data-testid="equipment_loader_import">
            {LT.import}
          </button>
          {loader.newEnabled ? (
            <button type="button" className="eql-btn" disabled={loader.newRowsLocked} onClick={props.onNew} data-testid="equipment_loader_new">
              {LT.newUnit}
            </button>
          ) : null}
        </div>
      </div>
    ) : (
      <div className="eql-empty" title={LT.emptyTip} data-testid="equipment_loader_empty">
        <b>{LT.empty}</b>
        <div className="eql-row-buttons">
          <button type="button" className="eql-btn" disabled={off || !alertIds.length} title={LT.alertsTip} onClick={loadAlerts} data-testid="equipment_loader_alerts_empty">
            {LT.alertsLoad(alertIds.length)}
          </button>
          <button type="button" className="eql-btn" disabled={off || !total} onClick={loadAll} data-testid="equipment_loader_all_empty">
            {LT.loadAll(total)}
          </button>
        </div>
      </div>
    )
  }

  return (
    // 글자 언어 ko — 지금 설비 마스터 표 부품 뿌리(equipment_master_grid grid.html <div class="emg" lang="ko">)와 같다(문서는 en). 줄 끝
    // 메뉴 「엑셀·CSV」 는 지금 표 부품 밖 st.popover 라 문서 언어(en)로 둔다.
    <div className="eql" lang="ko" ref={root} data-lb={fit || undefined} data-selecting={props.selecting || undefined} data-testid="equipment_grid_loader">
      <div className="eql-bar">
        <SearchBox model={model} loaded={loaded} onLoad={load} disabled={off} />
        {/* 단추 셋은 한 덩이로 줄을 바꾼다 — 낱개로 바뀌면 찾기 칸 곁에 하나둘 남아 입력 칸을 누른다. */}
        <div className="eql-picks">
          <Popover label={LT.process} fullName={LT.processName} title={LT.processName} open={pop === 'process'} onToggle={onProcess} testId="equipment_loader_processes">
            {loader ? (
              <ProcessList
                loader={loader}
                onPick={(label) => load({ kind: 'process', ids: processRows(model, label).map((row) => model.ids[row] ?? ''), missing: [], label: `공정 ${label}` })}
              />
            ) : null}
          </Popover>
          <Popover label={LT.conditions} fullName={LT.conditionsName} title={LT.conditionsTip} open={pop === 'conditions'} wide onToggle={onConditions} testId="equipment_loader_conditions">
            <Conditions model={model} onLoad={load} />
          </Popover>
          <button type="button" className="eql-btn eql-btn-warn" disabled={off || !alertIds.length} title={LT.alertsTip} onClick={loadAlerts} data-testid="equipment_loader_alerts">
            {LT.alerts(alertIds.length)}
          </button>
          {unscheduledIds.length ? (
            <button type="button" className="eql-btn eql-btn-warn" disabled={off} title={UNSCHEDULED.tip + (props.readOnly ? '' : UNSCHEDULED.how)} onClick={loadUnscheduled} data-testid="equipment_loader_unscheduled">
              {UNSCHEDULED.button(unscheduledIds.length)}
            </button>
          ) : null}
        </div>
      </div>
      {props.menu ? (
        <div className="eql-tools" lang="en">
          {props.menu}
        </div>
      ) : null}
      <div className="eql-info" data-testid="equipment_loader_info">
        <span>
          <span>{LT.loadedHead}</span>
          <b>{shown.toLocaleString()}</b>
          <span className="eql-muted">{LT.loadedTail2(total)}</span>
        </span>
        {listed ? (
          <button type="button" className="eql-link" disabled={off} onClick={props.onClear} data-testid="equipment_loader_clear">
            {LT.clear}
          </button>
        ) : null}
        {total ? (
          <Locked reason={allLock}>
            <button type="button" className="eql-link" disabled={off || Boolean(allLock)} onClick={loadAll} data-testid="equipment_loader_all">
              {LT.loadAll(total)}
            </button>
          </Locked>
        ) : null}
        {missing.length ? <span className="eql-miss">{LT.missing(missing)}</span> : null}
      </div>
      {empty}
    </div>
  )
}
