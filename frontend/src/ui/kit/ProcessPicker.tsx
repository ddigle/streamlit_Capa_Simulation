// Purpose: 공용 공정 고르기 판(규격 K6) — 찾기 → 「전체」 → 「적용」 → 공정 타일 차례의 판 하나를 팝업(ProcessPicker)과 조건 카드 팝오버 속(ProcessBoard)이 함께 쓴다.
// 여럿 고름은 타일이 초안만 켜고 끄고 「적용」 이 초안을 보낸다 — 초안이 지금 값 그대로면 잠긴다(모두 켬은 고르지 않음과 같다. 판이 화면 공정의
// 일부만 보이면 wholeIsAll 을 꺼 그대로 고른 것으로 본다). 하나 고름은 다른 타일을 누르면 곧 적용이고 지금 공정은 보내지 않는다(단추 없음).
// 정해 둔 변형: 「전체」 자리(clear — 바깥 거름을 지우고 닫음, 또는 초안만 비우는 「선택 해제」) · 누른 차례 지킴(order) · HOME 몫(bulk 「전체 ON ·
// OFF」 · 「적용값 복원」, presets 그룹 단추, groups 구역, 타일 곁 글 · 풍선 · 표지, resend 같은 고름도 다시 보냄).
// 키: 찾기 칸 Enter · ↓ 는 보이는 첫 타일, 타일에서 ← → ↑ ↓ · Home · End(타일 판의 Tab 자리는 하나), Ctrl(⌘)+Enter 는 어디서나 「적용」, 찾기 칸에
// 글이 있을 때 첫 Esc 는 글만 지우고 판을 둔다(키를 막아 팝업 닫기 요청 · 팝오버 닫기로 가지 않는다 — 눌러 둔 되풀이도).
// 찾기는 보이는 이름과 원본 이름을 함께 본다. 겹친 표시명은 부르는 쪽이 「표시명 (원본)」 으로 준다.
import { useEffect, useId, useImperativeHandle, useLayoutEffect, useMemo, useRef, useState, type KeyboardEvent, type Ref } from 'react'
import { Icon } from '../Icon.tsx'
import { Help, TipBubble, useTip } from '../Tip.tsx'
import { Button } from './Button.tsx'
import { DialogBox } from './Dialog.tsx'
import { LoadingLine } from './StateLine.tsx'
import './processPicker.css'

export type ProcessOption = {
  /** 원본 공정명 — 고른 값. */
  value: string
  /** 보이는 글자(표시명 — 겹치면 「표시명 (원본)」). */
  label: string
  /** 공정이 아닌 선택지(「전체 합계」) — 공정 수에 세지 않는다. */
  whole?: boolean | undefined
  /** 이름 오른쪽 작은 글(최저 확보율 · 「계산 밖」). */
  note?: string | null | undefined
  /** 사람이 끈 것이 아니라 자동 갱신이 뺀 공정 — 꺼진 동안의 표식이 다르다. */
  marked?: boolean | undefined
  /** 타일 풍선(켬 · 끔) — 없으면 이름, 표시명이 원본과 다르면 원본까지. */
  tips?: { on: string; off: string } | undefined
}

/** 원본 공정명과 보이는 글자 두 목록(서버가 같은 차례로 싣는다) → 선택지. 글자가 없으면 원본. */
export function processOptions(values: readonly string[], labels: readonly string[] | undefined): ProcessOption[] {
  return values.map((value, index) => ({ value, label: labels?.[index] ?? value }))
}

/** 「전체」 자리 — outer: 바깥 거름을 지우고 닫는다(지울 것이 없으면 잠김), draft: 판의 고름만 비운다(이름을 따로 준다 — 「적용」 이 보낸다). */
export type ProcessClear = { kind: 'outer'; ready: boolean; run: () => void } | { kind: 'draft'; label: string }

export type ProcessBoardProps = {
  options: readonly ProcessOption[]
  /** 지금 고른 값 — 연 때의 초안. */
  selected: readonly string[]
  onApply: (chosen: string[]) => void
  mode?: 'multi' | 'single' | undefined
  clear?: ProcessClear | undefined
  /** 판이 이 화면의 공정을 모두 보이나(기본 그렇다) — 일부만 보이면 모두 켠 것도 고른 것이다. */
  wholeIsAll?: boolean | undefined
  /** 보내는 차례 — options: 선택지 차례(기본), picked: 누른 차례(차례만 바꿔도 「적용」). */
  order?: 'options' | 'picked' | undefined
  /** 구역 — 제목마다 그 공정들(없으면 한 판). */
  groups?: readonly { key: string; title: string; values: readonly string[] }[] | undefined
  /** 「전체 ON」 · 「전체 OFF」 · 「적용값 복원」 — 적용한 값(복원이 되돌릴 값). */
  bulk?: { applied: readonly string[] } | undefined
  /** 초안을 그 공정들로 바꾸는 단추 줄(라인 그룹). */
  presets?: readonly { key: string; label: string; values: readonly string[]; why: string | null }[] | undefined
  /** 판 위 값 줄 — 지금 초안에 맞춰 짓는다(빈 줄 없음). */
  notes?: ((draft: readonly string[]) => readonly string[]) | undefined
  /** 수 옆 ⓘ · 「적용」 풍선. */
  help?: string | undefined
  applyHelp?: string | undefined
  /** 지금 값 그대로여도 「적용」 이 다시 보낸다(HOME — 고른 공정을 다른 화면에도 보내는 단추). */
  resend?: boolean | undefined
  /** 단추 · 타일 이름표의 앞말(data-key). */
  name: string
}

const TEXT = {
  title: '공정 고르기',
  icon: 'filter_alt',
  list: '공정',
  find: '찾기',
  findLabel: '공정 찾기',
  all: '전체',
  apply: '적용',
  on: '전체 ON',
  off: '전체 OFF',
  restore: '적용값 복원',
  none: '찾는 공정이 없습니다',
}

function normal(text: string): string {
  return text.normalize('NFC').trim().toLowerCase()
}

function sameList(left: readonly string[], right: readonly string[]): boolean {
  return left.length === right.length && left.every((item, index) => item === right[index])
}

/** 「적용」 이 보낼 것이 있나 — 초안이 지금 값 그대로면 없다. `total` 은 모두 켬을 고르지 않음으로 볼 공정 수(0 이면 그렇게 보지 않음),
 *  `ordered` 면 차례만 달라도 다른 값이다. */
export function applyReady(draft: readonly string[], applied: readonly string[], total: number, ordered = false): boolean {
  const whole = (picked: readonly string[]) => (total > 0 && picked.length >= total ? [] : [...picked])
  const left = whole(draft)
  const right = whole(applied)
  return ordered ? !sameList(left, right) : !sameList(left.sort(), right.sort())
}

/** 키 한 번의 새 자리 — `rows` 는 줄마다 보이는 타일 수, `at` 은 차례 번호. ↑ ↓ 는 이웃 줄의 같은 칸(모자라면 줄 끝), 더 갈 줄이 없으면 처음 · 끝.
 *  다루지 않는 키는 null. */
export function stepTile(rows: readonly number[], at: number, key: string): number | null {
  const count = rows.reduce((sum, size) => sum + size, 0)
  if (count <= 0) return null
  const clip = (index: number) => Math.min(Math.max(index, 0), count - 1)
  if (key === 'ArrowLeft') return clip(at - 1)
  if (key === 'ArrowRight') return clip(at + 1)
  if (key === 'Home') return 0
  if (key === 'End') return count - 1
  if (key !== 'ArrowUp' && key !== 'ArrowDown') return null
  const starts = rows.map((_size, row) => rows.slice(0, row).reduce((sum, size) => sum + size, 0))
  const row = Math.max(starts.findLastIndex((start) => start <= at), 0)
  const next = key === 'ArrowUp' ? row - 1 : row + 1
  const start = starts[next]
  if (start === undefined) return key === 'ArrowUp' ? 0 : count - 1
  return start + Math.min(at - (starts[row] ?? 0), (rows[next] ?? 1) - 1)
}

function Tile(props: { option: ProcessOption; on: boolean; hidden: boolean; tab: boolean; onPress: () => void; onFocus: () => void }) {
  const { option, on } = props
  const tip = useTip('start', { kind: 'tile' })
  const { tips } = option
  return (
    <>
      {/* oxlint-disable-next-line jsx-a11y/prefer-tag-over-role -- 타일 판(listbox)의 선택지 — 방향키로 옮기고 여럿을 켜는 단추 타일 */}
      <button role="option"
        type="button"
        className="kit-proc-tile"
        data-value={option.value}
        aria-selected={on}
        tabIndex={props.tab ? 0 : -1}
        hidden={props.hidden}
        title={tips ? undefined : option.label === option.value ? option.label : `${option.label}\n원본 공정: ${option.value}`}
        onFocus={props.onFocus}
        onClick={props.onPress}
        onPointerEnter={tips ? tip.handlers.onPointerEnter : undefined}
        onPointerLeave={tips ? tip.handlers.onPointerLeave : undefined}
      >
        <Icon name={on ? 'check' : option.marked ? 'auto_mode' : 'remove'} className="kit-proc-mark" />
        <span className="kit-proc-name">{option.label}</span>
        {option.note ? <span className="kit-proc-note">{option.note}</span> : null}
      </button>
      {tips && tip.open ? (
        <TipBubble tip={tip} text="">
          <span className="kit-proc-tip">{on ? tips.on : tips.off}</span>
        </TipBubble>
      ) : null}
    </>
  )
}

export type ProcessBoardHandle = { onKeyDown: (event: KeyboardEvent<HTMLElement>) => void }

/** 판 하나 — 팝업 속(inDialog)이면 찾기 칸에 초점을 두고 「적용」 뒤 닫는다. 팝오버 속이면 열 때 판이 다 보이게 굴리고 「적용」 뒤에도 열린 채다. */
export function ProcessBoard(
  props: ProcessBoardProps & {
    /** 팝업 손잡이 — 팝업은 판 밖(머리 · 빈 자리)에서 누른 글쇠도 판에 넘긴다. 주지 않으면 판이 제 칸에서 듣는다. */
    handle?: Ref<ProcessBoardHandle> | undefined
    inDialog?: boolean | undefined
    /** 「적용」 · 하나 고름 · 「전체」 뒤(팝업은 닫기). */
    onDone?: (() => void) | undefined
    /** 「적용」 단추에 초점을 둔 채 키보드(Enter · Space · Ctrl+Enter)로 적용해 그 단추가 잠긴 뒤 — 초점 둘 곳을 부르는 쪽이 정한다(팝오버). */
    onKeyApplied?: (() => void) | undefined
  },
) {
  const { options, inDialog = false, name } = props
  const single = props.mode === 'single'
  const picked = props.order === 'picked'
  const order = useMemo(() => options.map((option) => option.value), [options])
  const applied = useMemo(
    () => (picked ? [...props.selected] : order.filter((value) => props.selected.includes(value))),
    [picked, order, props.selected],
  )
  const [draft, setDraft] = useState<string[]>(applied)
  const [query, setQuery] = useState('')
  const [focus, setFocus] = useState<string | null>(() => applied[0] ?? null)
  const root = useRef<HTMLDivElement>(null)
  const search = useRef<HTMLInputElement>(null)
  const list = useRef<HTMLDivElement>(null)
  const applyButton = useRef<HTMLButtonElement>(null)
  // 마지막 누름이 글쇠인가 — 키보드로 누른 「적용」 만 초점을 옮긴다(마우스 누름은 그대로).
  const byKey = useRef(false)
  const labelId = useId()

  useEffect(() => {
    if (!inDialog) return
    // 공용 팝업이 팝업 칸에 둔 초점 뒤에 선다(그림 한 장 뒤).
    const frame = requestAnimationFrame(() => search.current?.focus({ preventScroll: true }))
    return () => cancelAnimationFrame(frame)
  }, [inDialog])
  useLayoutEffect(() => {
    if (!inDialog) root.current?.scrollIntoView?.({ block: 'nearest' })
  }, [inDialog])

  const needle = normal(query)
  const shows = (option: ProcessOption) => !needle || normal(option.label).includes(needle) || normal(option.value).includes(needle)
  const known = new Set(order)
  const groups = props.groups
    ? props.groups.map((group) => ({ ...group, items: options.filter((option) => group.values.includes(option.value)) })).filter((group) => group.items.length)
    : [{ key: '', title: '', items: options }]
  const visible = groups.flatMap((group) => group.items.filter(shows))
  const tab = visible.some((option) => option.value === focus) ? focus : (visible[0]?.value ?? null)
  const total = options.filter((option) => !option.whole).length
  const ready = props.resend === true || applyReady(draft, applied, props.wholeIsAll === false ? 0 : order.length, picked)

  const tiles = () => [...(list.current?.querySelectorAll<HTMLButtonElement>('.kit-proc-tile') ?? [])].filter((tile) => !tile.hidden)
  const focusTile = (tile: HTMLButtonElement | undefined) => {
    if (!tile) return
    setFocus(tile.dataset.value ?? null)
    tile.focus()
  }
  /** 초안을 보낸다 — 보냈나. */
  const apply = (): boolean => {
    if (single || !ready) return false
    props.onApply(draft)
    props.onDone?.()
    return true
  }
  const press = (value: string) => {
    setFocus(value)
    if (single) {
      // 지금 공정을 다시 누르면 바뀌는 것이 없다 — 보내지 않는다(닫기는 × · Esc).
      if (applied[0] === value) return
      props.onApply([value])
      props.onDone?.()
      return
    }
    setDraft((before) => {
      const next = before.includes(value) ? before.filter((item) => item !== value) : [...before, value]
      return picked ? next : order.filter((item) => next.includes(item))
    })
  }
  const clear = props.clear
  const onKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    if (event.defaultPrevented || event.nativeEvent.isComposing) return
    const inSearch = event.target === search.current
    if (event.key === 'Escape') {
      if (!inSearch || !(query || event.repeat)) return
      event.preventDefault()
      setQuery('')
      return
    }
    if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
      event.preventDefault()
      // 「적용」 단추에서 눌렀으면 그 단추가 잠겨 초점을 잃는다 — 찾기 칸 · 타일의 초점은 그대로 둔다.
      if (apply() && event.target === applyButton.current) props.onKeyApplied?.()
      return
    }
    const all = tiles()
    if (inSearch) {
      if (event.key !== 'Enter' && event.key !== 'ArrowDown') return
      event.preventDefault()
      focusTile(all[0])
      return
    }
    const at = all.indexOf((event.target as Element).closest<HTMLButtonElement>('.kit-proc-tile') as HTMLButtonElement)
    if (at < 0) return
    const rows: number[] = []
    let top: number | null = null
    for (const tile of all) {
      if (tile.offsetTop !== top) rows.push(0)
      top = tile.offsetTop
      rows[rows.length - 1] = (rows.at(-1) ?? 0) + 1
    }
    const next = stepTile(rows, at, event.key)
    if (next === null) return
    event.preventDefault()
    focusTile(all[next])
  }
  useImperativeHandle(props.handle, () => ({ onKeyDown }))

  return (
    // oxlint-disable-next-line jsx-a11y/no-static-element-interactions -- 판 안 글쇠를 한 곳에서 받는다(찾기 칸 · 타일은 저마다 초점을 받는 요소)
    <div
      ref={root}
      className="kit-proc"
      // 글 언어 ko — 문서는 en 이고 지금 공정 판 뿌리(process_field.html)도 ko 다.
      lang="ko"
      data-in={inDialog ? 'dialog' : 'popover'}
      data-bulk={props.bulk ? '' : undefined}
      data-key={`${name}_body`}
      onKeyDown={props.handle ? undefined : onKeyDown}
      onKeyDownCapture={() => (byKey.current = true)}
      onPointerDownCapture={() => (byKey.current = false)}
    >
      <div className="kit-proc-bar">
        <input
          ref={search}
          className="kit-proc-find"
          type="search"
          placeholder={TEXT.find}
          aria-label={TEXT.findLabel}
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          autoComplete="off"
          spellCheck={false}
        />
        {single ? null : (
          <>
            {clear?.kind === 'outer' ? (
              <Button
                label={TEXT.all}
                icon="filter_alt_off"
                disabled={!clear.ready}
                name={`${name}_all`}
                onClick={() => {
                  clear.run()
                  props.onDone?.()
                }}
              />
            ) : clear ? (
              <Button
                label={clear.label}
                disabled={!draft.length}
                name={`${name}_clear`}
                onClick={() => {
                  setDraft([])
                  // 누른 단추가 잠기므로 초점은 찾기 칸으로 옮긴다.
                  search.current?.focus({ preventScroll: true })
                }}
              />
            ) : null}
            <Button
              label={TEXT.apply}
              icon="check"
              kind="primary"
              disabled={!ready}
              help={props.applyHelp}
              name={`${name}_apply`}
              buttonRef={applyButton}
              onClick={() => {
                apply()
                if (byKey.current) props.onKeyApplied?.()
              }}
            />
            {props.bulk ? (
              <>
                <Button label={TEXT.on} icon="select_all" name={`${name}_all_on`} onClick={() => setDraft([...order])} />
                <Button label={TEXT.off} icon="deselect" name={`${name}_all_off`} onClick={() => setDraft([])} />
                <Button label={TEXT.restore} icon="undo" name={`${name}_restore`} onClick={() => setDraft([...(props.bulk?.applied ?? [])])} />
              </>
            ) : null}
          </>
        )}
        <span className="kit-proc-count">
          <span aria-live="polite">{single ? `${total}개 공정` : `선택 ${draft.filter((value) => known.has(value)).length} / ${total}`}</span>
          <Help text={props.help} />
        </span>
      </div>
      {props.presets?.length ? (
        <div className="kit-proc-presets">
          {props.presets.map((preset) => (
            <Button key={preset.key} label={preset.label} disabled={preset.why !== null} why={preset.why} name={`${name}_group_${preset.key}`} onClick={() => setDraft([...preset.values])} />
          ))}
        </div>
      ) : null}
      {props.notes?.(draft).map((note) => (
        <p key={note} className="kit-proc-line">
          {note}
        </p>
      ))}
      {/* oxlint-disable-next-line jsx-a11y/prefer-tag-over-role -- 여럿을 켜는 타일 판(listbox) — <select> 로는 타일 · 구역 · 곁 글을 그리지 못한다 */}
      <div ref={list} className="kit-proc-list" role="listbox" aria-label={TEXT.list} aria-multiselectable={!single}>
        {groups.map((group, index) => {
          const tilesOf = group.items.map((option) => (
            <Tile
              key={option.value}
              option={option}
              on={draft.includes(option.value)}
              hidden={!shows(option)}
              tab={option.value === tab}
              onFocus={() => setFocus(option.value)}
              onPress={() => press(option.value)}
            />
          ))
          if (!props.groups) {
            return (
              <div key={group.key} className="kit-proc-grid" role="presentation">
                {tilesOf}
              </div>
            )
          }
          const titleId = `${labelId}-${index}`
          return (
            // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role -- listbox 안 구역(role=group) — <fieldset> 은 listbox 안에 설 수 없다
            <div key={group.key} className="kit-proc-group" role="group" aria-labelledby={titleId} hidden={!group.items.some(shows)}>
              <p id={titleId} className="kit-proc-group-title">
                {group.title} · {group.items.length}
              </p>
              <div className="kit-proc-grid" role="presentation">
                {tilesOf}
              </div>
            </div>
          )
        })}
      </div>
      {visible.length === 0 ? <p className="kit-proc-line">{TEXT.none}</p> : null}
    </div>
  )
}

/** 공정 고르기 팝업 — 어느 화면에서 열어도 같은 제목 · 폭 · 차례 · 키. 재료가 오기 전(`waiting`)에는 받는 중 뼈대, 받지 못했으면 그 까닭(`failed`) 한 줄만 선다. */
export function ProcessPicker(props: Omit<ProcessBoardProps, 'name'> & { onClose: () => void; open?: boolean | undefined; waiting?: boolean | undefined; failed?: string | null | undefined; name?: string | undefined }) {
  const board = useRef<ProcessBoardHandle>(null)
  const { onClose, open = true, waiting, failed, name = 'sidebar_process', ...rest } = props
  return (
    <DialogBox
      open={open}
      title={TEXT.title}
      icon={TEXT.icon}
      size="md"
      kind="picker"
      onClose={onClose}
      name={`${name}_dialog`}
      onKeyDown={(event) => board.current?.onKeyDown(event)}
    >
      {waiting && failed ? <p className="kit-proc-line">{failed}</p> : waiting ? <LoadingLine /> : <ProcessBoard {...rest} name={name} handle={board} inDialog onDone={onClose} />}
    </DialogBox>
  )
}
