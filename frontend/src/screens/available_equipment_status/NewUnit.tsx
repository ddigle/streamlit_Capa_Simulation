// Purpose: 오른쪽 「새 호기」 — 지금 grid.js drawNew 의 꼴.
// 머리 「새 호기 추가」 → 체크 상자(막대 · 「에러 없이 추가하려면 · 가용대수에
// 세려면 · 도면에 놓으려면」 세 줄 · 기본값 줄 · 「나머지 칸 · 선택」) → 칸 위 안내(가정 배치 · 배치 잠금) → 「비슷한 호기에서 값
// 가져오기」 → 상세 묶음 다섯의 칸(필수 · 가용대수 · 도면 꼬리표, 오류는 만졌거나 값이 있을 때만) → 「양식 비우기」 · 「호기
// 추가」. 초안(39칸 글)은 화면 값(Master 가 든다 — 탭을 다녀와도 남음)이고 칸을 확정할 때마다 번호를 올려 서버가 판정만 한다
// (new-unit/check). 「호기 추가」 는 op add 이고 서버가 그 초안으로 다시 본다(업무 검증은 늘 파이썬).
import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { choiceOptions } from '../../grid/core/equip/choice.ts'
import { Icon } from '../../ui/Icon.tsx'
import { send } from './api.ts'
import { DATE_PLACEHOLDER, MT, SCOPE_LABELS, type MasterColumn, type NewDraft, type NewUnitPayload } from './masterTypes.ts'
import './card.css'
import { GridTip } from './GridTip.tsx'
import { EmptyLine } from '../../ui/kit/StateLine.tsx'

type Tier = 'required' | 'calc' | 'map'

function tierDone(serverDone: boolean, value: string | undefined, fresh: boolean): boolean {
  return fresh ? serverDone : String(value ?? '').trim() !== ''
}

function showsError(hasError: boolean, fresh: boolean, value: string | undefined, touched: boolean, base: boolean): boolean {
  if (!hasError || !fresh) return false
  return String(value ?? '').trim() !== '' || touched || !base
}

export function NewUnit(props: {
  draftId: string
  rev: number
  draft: NewDraft
  setDraft: (draft: NewDraft) => void
  note: string | null
  onCloseNote: () => void
  onAdd: (draft: NewDraft) => void
  onCopy: (query: string, draft: NewDraft) => void
}) {
  const { draftId, rev, setDraft } = props
  const given = props.draft
  const [edits, setEdits] = useState<{ base: NewDraft; values: string[] } | null>(null)
  const [touched, setTouched] = useState<ReadonlySet<number>>(() => new Set())
  const [copyQuery, setCopyQuery] = useState('')
  const check = useQuery({
    queryKey: ['available_equipment_status', 'new-unit', draftId, rev, given.seq, given.values.join('\u001f')],
    queryFn: () => send<NewUnitPayload>('POST', `/equipment/drafts/${draftId}/new-unit/check`, { seq: given.seq, values: given.values }),
    placeholderData: (previous) => previous,
    staleTime: Infinity,
  })
  const data = check.data
  if (!data) return <p className="eqm-side-empty">…</p>
  // 처음 연 칸 — 화면 값 초안이 아직 비었으면 서버가 낸 빈 초안(Y/N 기본값)이 지금 초안이다.
  const draft: NewDraft = given.values.length ? given : data.draft
  // 친 글(확정 전)은 그 초안 위의 것만 — 서버가 초안을 바꾸면(가져오기 · 「호기 추가」 뒤 · 양식 비우기) 걷힌다.
  const typed = edits && edits.base === draft ? edits.values : draft.values
  const setTyped = (values: string[]) => setEdits({ base: draft, values })
  const columns = data.columns
  const pending = typed.some((value, k) => value !== draft.values[k])
  const fresh = data.checked === draft.seq && !check.isFetching
  const locked = data.locked
  const required = data.required
  const base = new Set(required)
  const tierOf = new Map<number, [Tier, boolean]>()
  for (const [name] of MT.tiers) for (const [k, ok] of data.tiers[name]) if (!tierOf.has(k)) tierOf.set(k, [name, ok])
  for (const [k, ok] of data.tiers.flags) tierOf.set(k, ['required', ok])
  const done = (item: [number, boolean]) => tierDone(item[1], typed[item[0]], fresh && !pending)
  const must = data.tiers.required.concat(data.tiers.flags)
  const ready = must.filter(done).length
  const flagsOk = data.tiers.flags.every(done)

  const commit = (k: number, text: string) => {
    const values = typed.slice()
    values[k] = text
    setTyped(values)
    setTouched((current) => new Set([...current, k]))
    if (text === draft.values[k]) return
    setDraft({ seq: draft.seq + 1, values })
  }
  const missing = required.filter((k) => String(typed[k] ?? '').trim() === '').map((k) => columns[k]?.name ?? '')
  const judged = fresh && !pending
  const canAdd = !locked && missing.length === 0 && !(judged && data.blocked)
  const addTip = judged ? data.hint : !pending ? MT.addChecking : missing.length ? MT.addMissing(missing) : MT.addLeave

  return (
    <div className="eqm-side eqm-card" data-testid="equipment_new_unit">
      {props.note ? (
        <output className="eqm-note">
          <span>{props.note}</span>
          <button type="button" className="eqm-icon" aria-label={MT.closeNote} title={MT.closeNote} onClick={props.onCloseNote}>
            <Icon name="close" />
          </button>
        </output>
      ) : null}
      <div className="eqm-side-head">
        <div className="eqm-side-name" title={MT.newHeadTip}>
          {MT.newHead}
        </div>
      </div>
      {locked ? (
        <EmptyLine look="side">{locked}</EmptyLine>
      ) : (
        <>
          <div className="eqm-check" aria-live="polite">
            <div
              className="eqm-progress"
              // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role -- 지금 grid.js 체크 상자 막대와 같은 꼴(칸 채움 비율)
              role="progressbar"
              aria-label="에러 없이 추가하려면"
              aria-valuemin={0}
              aria-valuemax={must.length}
              aria-valuenow={ready}
            >
              <span style={{ width: `${must.length ? Math.round((ready / must.length) * 100) : 0}%` }} />
            </div>
            {MT.tiers.map(([name, title]) => {
              const items = data.tiers[name].concat(name === 'required' && !flagsOk ? data.tiers.flags : [])
              return (
                <div key={name}>
                  <div className="eqm-check-row" title={name === 'map' && data.tiers.map.length ? MT.mapTip : undefined}>
                    <span className="eqm-check-head">{title}</span>
                    {items.map((item) => {
                      const ok = done(item)
                      const label = columns[item[0]]?.name ?? ''
                      const shown = name === 'calc' && label === '사용기준' ? '사용기준 HBM·EDP' : label
                      return (
                        <span key={item[0]} className="eqm-check-item" data-state={ok ? 'ok' : name === 'required' ? 'no' : 'opt'}>
                          {ok ? '✓ ' : '· '}
                          {shown}
                        </span>
                      )
                    })}
                    {name === 'map' && !data.tiers.map.length ? (
                      <span className="eqm-muted" title={MT.mapOffTip}>
                        {MT.mapOff}
                      </span>
                    ) : null}
                  </div>
                  {name === 'required' && flagsOk ? (
                    <div className="eqm-check-row">
                      <span className="eqm-check-head" />
                      <span className="eqm-muted" title={MT.defaultsTip}>
                        {MT.defaults}
                      </span>
                    </div>
                  ) : null}
                </div>
              )
            })}
            <div className="eqm-check-row">
              <span className="eqm-check-head" />
              <span className="eqm-muted" title={MT.restTip}>
                {MT.rest}
              </span>
            </div>
          </div>
          {data.notes.map((note, index) => {
            const [text, tip] = Array.isArray(note) ? note : [note, '']
            return (
              <div key={index} className="eqm-sec eqm-muted" title={tip || undefined}>
                {text}
              </div>
            )
          })}
          <div className="eqm-sec eqm-copy" title={MT.copyTip}>
            <span>{MT.copyLabel}</span>
            <input
              className="eqm-input"
              value={copyQuery}
              placeholder={MT.copyPlaceholder}
              aria-label="값을 가져올 설비명"
              onChange={(event) => setCopyQuery(event.currentTarget.value)}
              onKeyDown={(event) => {
                if (event.key === 'Enter' && copyQuery.trim()) {
                  event.preventDefault()
                  props.onCopy(copyQuery.trim(), { seq: draft.seq, values: typed })
                }
              }}
            />
            <button type="button" className="capa-button capa-button-small" disabled={!copyQuery.trim()} onClick={() => props.onCopy(copyQuery.trim(), { seq: draft.seq, values: typed })}>
              {MT.copyGo}
            </button>
          </div>
          {data.groups.map((group) => (
            <section key={group[0]} className="eqm-group">
              <h4 title={group[3] || undefined}>
                <span>{group[1]}</span>
                <span className="eqm-scope" data-scope={SCOPE_LABELS[group[2]] ? group[2] : undefined}>
                  {SCOPE_LABELS[group[2]] ?? '공통'}
                </span>
              </h4>
              <div className="eqm-fields">
                {group[4].map((k) => {
                  const column = columns[k]
                  if (!column) return null
                  const tier = tierOf.get(k) ?? null
                  return (
                    <NewField
                      key={k}
                      columns={columns}
                      column={column}
                      k={k}
                      values={typed}
                      tier={tier ? tier[0] : null}
                      ok={tier ? done([k, tier[1]]) : false}
                      error={data.errors[String(k)]}
                      warn={data.warns[String(k)]}
                      lock={data.locks[String(k)]}
                      fresh={fresh && typed[k] === draft.values[k]}
                      base={base.has(k)}
                      touched={touched.has(k)}
                      onType={(text) => {
                        const values = typed.slice()
                        values[k] = text
                        setTyped(values)
                      }}
                      onCommit={(text) => commit(k, text)}
                    />
                  )
                })}
              </div>
            </section>
          ))}
          <div className="eqm-side-actions" data-foot="new">
            <button
              type="button"
              className="capa-button"
              onClick={() => {
                setTouched(new Set())
                setDraft({ seq: draft.seq + 1, values: data.blank.slice() })
              }}
            >
              {MT.reset}
            </button>
            <GridTip reason={addTip} locked={!canAdd} testId="equipment_new_unit_add_tip">
              <button
                type="button"
                className="capa-button capa-button-primary"
                disabled={!canAdd}
                onClick={() => {
                  setTouched((current) => new Set([...current, ...required]))
                  if (!canAdd) return
                  const values = typed.slice()
                  // 서버 편집본의 초안 번호가 앞서 있으면(새로고침 · 다시 연 화면 — 서버는 그보다 작은 번호의 「호기 추가」 를
                  // 말없이 버린다) 그 번호부터 싣는다.
                  const seq = Math.max(pending ? draft.seq + 1 : draft.seq, data.serverSeq)
                  const next = { seq, values }
                  if (seq !== draft.seq) setDraft(next)
                  props.onAdd(next)
                }}
                data-testid="equipment_new_unit_add"
              >
                {MT.add}
              </button>
            </GridTip>
          </div>
        </>
      )}
    </div>
  )
}

function NewField(props: {
  columns: MasterColumn[]
  column: MasterColumn
  k: number
  values: string[]
  tier: Tier | null
  ok: boolean
  error: string | undefined
  warn: string | undefined
  lock: string | undefined
  fresh: boolean
  base: boolean
  touched: boolean
  onType: (text: string) => void
  onCommit: (text: string) => void
}) {
  const { column, k, values } = props
  const value = values[k] ?? ''
  const showError = showsError(props.error !== undefined, props.fresh, value, props.touched, props.base)
  const id = `eqm-n-${k}`
  return (
    <div
      className="eqm-field"
      data-wide={column.kind === 'memo' || undefined}
      data-error={showError || undefined}
      data-need={(props.tier === 'required' && !props.ok && !showError) || undefined}
      title={[props.lock ?? '', column.help].filter(Boolean).join('\n')}
    >
      <label htmlFor={id}>
        <span>{column.name}</span>
        {props.tier ? (
          <span className="eqm-tier" data-tier={props.tier} data-done={props.ok || undefined}>
            {MT.tierTags[props.tier]}
          </span>
        ) : null}
      </label>
      {column.kind === 'choice' && !props.lock ? (
        // oxlint-disable-next-line jsx-a11y/prefer-tag-over-role -- 고르는 칸 낱말 칩 묶음
        <div className="eqm-chips" role="group" aria-label={column.name} id={id}>
          {choiceOptions(props.columns, column, (j) => values[j], value).map((option) => (
            <button key={option || '(비움)'} type="button" className="eqm-chip" aria-pressed={option === value} onClick={() => props.onCommit(option)}>
              {option || '(비움)'}
            </button>
          ))}
        </div>
      ) : (
        <input
          id={id}
          className="eqm-input"
          value={value}
          disabled={Boolean(props.lock)}
          placeholder={column.kind === 'date' ? DATE_PLACEHOLDER : column.kind === 'name' ? '예: WBA-11' : undefined}
          onChange={(event) => props.onType(event.currentTarget.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter') {
              event.preventDefault()
              props.onCommit(event.currentTarget.value)
            }
          }}
          onBlur={(event) => props.onCommit(event.currentTarget.value)}
        />
      )}
      {showError ? <span className="eqm-field-error">{props.error}</span> : null}
      {props.warn !== undefined && props.fresh ? <span className="eqm-field-warn">{props.warn}</span> : null}
      {props.lock ? <span className="eqm-muted eqm-field-lock">{props.lock}</span> : null}
    </div>
  )
}
