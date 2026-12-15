// Purpose: 필요 단축 일정 팝업 · 팝오버 — 목표 확보율 · 누적 진척 설정 · 기준선 저장 · 지우기 · 내려받기 · 공정 고르기 판.
// 쓰기는 서버 창구로 보내고(결정 1 — 지금 저장소 함수), 결과 글 · 알림은 서버가 지은 것을 그린다(결정 4).
// 겹친 저장 대조 값(그 주에서 본 일수 · 본 목표 version)은 팝업을 열 때 · 주차를 고를 때 · 쓴 뒤에만 잡는다 —
// 뒤에서 다시 받은 값으로 바꾸지 않는다(남의 저장을 옛 값으로 덮지 않게 — 지금 `_seen_days` · `_seen_goal_version`).
import { useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import { ApiError, getJson } from '../../api/client.ts'
import { ForeignAnswerError, LostAnswerError } from '../../api/lostAnswer.ts'
import type { AlertNote } from '../../api/types.ts'
import { Icon } from '../../ui/Icon.tsx'
import { Dialog as KitDialog } from '../../ui/kit/Dialog.tsx'
import { Tipped } from '../../ui/Tip.tsx'
import { sendJson, VIEW_PATH, WriteError, type Baselines, type Cumulative, type WriteResult } from './api.ts'
import { Help, Popover } from './parts.tsx'

export type Notify = (notes: AlertNote[]) => void
export type Flash = { kind: 'success' | 'info' | 'warning' | 'error'; text: string } | null

/** 쓰기 결과 → 곁 글 + 알림(서버가 봉투 `alerts` 에 실은 결과 알림). */
export async function write(
  run: () => Promise<WriteResult>,
  notify: Notify,
): Promise<{ ok: boolean; flash: Flash; code: string | null }> {
  try {
    const done = await run()
    if (done.alerts?.length) notify(done.alerts)
    return { ok: true, flash: { kind: done.result === 'saved' || done.result === 'deleted' ? 'success' : 'info', text: done.message }, code: null }
  } catch (error) {
    if (error instanceof ApiError) {
      if (error instanceof WriteError && error.alerts.length) notify(error.alerts)
      // 서버가 거절한 것이 아닌 실패(5xx · 답을 받지 못함 · 앱이 아닌 쪽의 답 — api/lostAnswer)는 오류 색이다.
      const failed = error.status >= 500 || error instanceof LostAnswerError || error instanceof ForeignAnswerError
      return { ok: false, flash: { kind: failed ? 'error' : 'warning', text: error.detail ?? `요청이 거절되었습니다(${error.status}).` }, code: error.code }
    }
    return { ok: false, flash: { kind: 'error', text: '서버에 닿지 못했습니다.' }, code: null }
  }
}


/** 단추 풍선(지금 st.button(help=) — Streamlit 풍선) — 공용 풍선 부품을 감싼 칸에 단다. 잠긴 단추는 마우스 · 초점을 받지 못해
 *  감싼 칸이 받고 Tab 차례에 든다(UI-INP-07 — 지금 앱도 꺼진 단추 위에서 까닭 풍선이 선다). 글이 없으면 단추 그대로. */
function ButtonTip(props: { text: string | null | undefined; locked: boolean; stretch?: boolean | undefined; children: ReactNode }) {
  if (!props.text) return <>{props.children}</>
  return (
    <Tipped text={props.text} className="shk-button-tip" stretch={props.stretch} focusable={props.locked}>
      {props.children}
    </Tipped>
  )
}

export function FlashLine(props: { flash: Flash }) {
  if (!props.flash || !props.flash.text) return null
  return (
    <output className="shk-flash" data-kind={props.flash.kind}>
      {props.flash.text}
    </output>
  )
}

/** 큰 팝업(지금 st.dialog) — 열림은 부르는 쪽이 쥔다. Esc · 바깥 · × 로 닫힌다. 짜임 · 여닫기는 공용 팝업 부품(ui/kit/Dialog — 옛 겉 shk,
 *  꼴 바뀜 0). */
export function Modal(props: {
  open: boolean
  title: string
  icon?: string
  name: string
  width?: 'small' | 'medium' | 'large'
  /** 폭을 따로 줄 팝업(Qual 마감 계산기 — 창 폭을 따라 넓힌다). */
  widthCss?: string
  onClose: () => void
  children: ReactNode
}) {
  const width = props.widthCss
    ? props.widthCss
    : props.width === 'small'
      ? // 손 팝업 small 꼴 — 공용 이름(틀 500 · iX 겉 sm 480 — 4장 「팝업 폭」), 좁은 창 양옆 16px(다른 손 팝업 small 과 같은 값).
        'min(var(--capa-dialog-w-form), calc(100vw - 32px))'
      : props.width === 'medium'
        ? // st.dialog width="medium" — 단계 이름(지금 750px) · 좁은 창 양옆 14px(stlike Dialog 와 같은 값).
          'min(var(--capa-dialog-w-medium), calc(100vw - 28px))'
        : undefined
  return (
    <KitDialog
      look="shk"
      title={props.title}
      icon={props.icon}
      open={props.open}
      onClose={props.onClose}
      name={props.name}
      width={width}
      maxWidth={props.widthCss}
    >
      {props.children}
    </KitDialog>
  )
}

// ---------------------------------------------------------------- 목표 확보율
export type LevelField = {
  label: string
  value: number
  text: string
  options: { value: number; text: string }[]
  preset: number | null
  entryLabel: string
  entry: number
}

export function LevelDialog(props: { open: boolean; field: LevelField | undefined; onPick: (level: number) => void; onClose: () => void }) {
  const field = props.field
  return (
    <Modal open={props.open} title={field?.label ?? '목표 확보율'} icon="flag" name="shortening_level_dialog" width="small" onClose={props.onClose}>
      {field ? <LevelBody field={field} onPick={props.onPick} /> : null}
    </Modal>
  )
}

/** 팝업 본문 — 열 때마다 새로 서므로 직접 입력 칸은 늘 지금 목표에서 시작한다. */
function LevelBody(props: { field: LevelField; onPick: (level: number) => void }) {
  const { field } = props
  const [typed, setTyped] = useState(String(field.entry))
  const [refusal, setRefusal] = useState<string | null>(null)
  const submit = async () => {
    const answer = await getJson<{ level: number | null; refusal: string | null }>(
      `${VIEW_PATH}/level?value=${encodeURIComponent(typed)}`,
    )
    if (answer.level === null) {
      setRefusal(answer.refusal)
      return
    }
    props.onPick(answer.level)
  }
  return (
    <div className="shk-dialog-section">
      <div className="shk-radios" role="radiogroup" aria-label={field.label}>
        {field.options.map((option) => (
          <label key={option.value}>
            <input
              type="radio"
              name="shk-level"
              checked={field.preset !== null && Math.abs(field.preset - option.value) < 1e-9}
              onChange={() => props.onPick(option.value)}
            />
            {option.text}
          </label>
        ))}
      </div>
      <div className="shk-row-inline">
        <input
          className="shk-input"
          style={{ width: 132 }}
          type="number"
          step={1}
          aria-label={`${field.label} 직접 입력`}
          value={typed}
          onChange={(event) => setTyped(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter') void submit()
          }}
          onBlur={() => {
            if (typed !== String(field.entry)) void submit()
          }}
        />
        <span className="shk-caption">{field.entryLabel}</span>
      </div>
      {refusal ? (
        <p className="shk-refusal" role="alert">
          {refusal}
        </p>
      ) : null}
    </div>
  )
}

// ---------------------------------------------------------------- 누적 진척 설정
type CumulativeProps = {
  open: boolean
  data: Cumulative | undefined
  onClose: () => void
  notify: Notify
  refresh: () => Promise<unknown>
  fillQuery: () => URLSearchParams
}

export function CumulativeDialog(props: CumulativeProps) {
  if (!props.data) return null
  return (
    <Modal open={props.open} title={props.data.title} icon="timeline" name="shortening_cumulative_dialog" width="medium" onClose={props.onClose}>
      <CumulativeBody {...props} data={props.data} />
    </Modal>
  )
}

/** 팝업 본문 — 열 때마다 새로 선다. 겹친 저장 대조 값(본 일수 · 본 version)은 이때와 고를 때 · 쓴 뒤에만 잡는다. */
function CumulativeBody(props: CumulativeProps & { data: Cumulative }) {
  const data = props.data
  const first = data.thisWeek ?? ''
  const firstDays = data.weeks?.find((item) => item.week === first)?.days ?? null
  const [week, setWeek] = useState<string>(first)
  const [days, setDays] = useState<string>(firstDays === null ? '' : String(firstDays))
  const [savedBy, setSavedBy] = useState('')
  const [seen, setSeen] = useState<number | null>(firstDays)
  const [filled, setFilled] = useState<string | null>(null)
  const [goalDays, setGoalDays] = useState(data.goal ? String(data.goal.days) : '')
  const [goalWeek, setGoalWeek] = useState(data.goal?.week ?? '')
  const [goalSeen, setGoalSeen] = useState(data.goalVersion ?? 0)
  const [recordFlash, setRecordFlash] = useState<Flash>(null)
  const [goalFlash, setGoalFlash] = useState<Flash>(null)
  const [busy, setBusy] = useState(false)

  const settle = (chosen: string, from: Cumulative | undefined) => {
    const stored = from?.weeks?.find((item) => item.week === chosen)?.days ?? null
    setWeek(chosen)
    setSeen(stored)
    setDays(stored === null ? '' : String(stored))
    setFilled(null)
  }
  const settleGoal = (from: Cumulative | undefined) => {
    setGoalSeen(from?.goalVersion ?? 0)
    setGoalDays(from?.goal ? String(from.goal.days) : '')
    setGoalWeek(from?.goal?.week ?? '')
  }
  const stored = data.weeks?.find((item) => item.week === week)?.days ?? null
  const fill = data.fill
  // 쓴 뒤에는 저장본을 다시 읽어 그 칸의 본 값만 새로 잡는다 — 다른 묶음(기록 ↔ 목표)에 적던 칸은 건드리지 않는다.
  const afterWrite = async (part: 'record' | 'goal') => {
    const fresh = ((await props.refresh()) as Cumulative | undefined) ?? data
    if (part === 'record') settle(week, fresh)
    else settleGoal(fresh)
  }
  const saveRecord = async () => {
    setBusy(true)
    const result = await write(
      () =>
        sendJson('PUT', `/shortening/cumulative/weeks/${encodeURIComponent(week)}`, filled ? props.fillQuery() : null, {
          days: days === '' ? null : Number(days),
          expectedDays: seen,
          savedBy,
          fill: filled,
        }),
      props.notify,
    )
    await afterWrite('record')
    setRecordFlash(result.flash)
    setBusy(false)
  }
  const deleteRecord = async () => {
    setBusy(true)
    const result = await write(
      () => sendJson('DELETE', `/shortening/cumulative/weeks/${encodeURIComponent(week)}`, null, { expectedDays: seen }),
      props.notify,
    )
    await afterWrite('record')
    setRecordFlash(result.flash)
    setBusy(false)
  }
  const saveGoal = async (clear: boolean) => {
    if (!clear && (goalDays === '' || !goalWeek)) {
      setGoalFlash({ kind: 'warning', text: '목표 일수와 목표 주차를 함께 적으세요.' })
      return
    }
    setBusy(true)
    const result = await write(
      () =>
        sendJson('PUT', '/shortening/cumulative/goal', null, {
          goal: clear ? null : { days: Number(goalDays), week: goalWeek },
          expectedVersion: goalSeen,
          savedBy,
        }),
      props.notify,
    )
    await afterWrite('goal')
    setGoalFlash(result.flash)
    setBusy(false)
  }
  return (
    <>
      {data.error ? (
        <p className="shk-refusal">{data.error}</p>
      ) : (
        <>
          <section className="shk-dialog-section">
            <h4>
              <Icon name="timeline" />
              주차 기록
            </h4>
            {data.records?.length ? (
              <div className="shk-records-wrap">
                <table className="shk-records" data-key="shortening_cumulative_record_table">
                  <thead>
                    <tr>
                      <th>주차</th>
                      <th>단축 필요일수</th>
                      <th>지난 기록 대비</th>
                      <th>저장자</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.records.map((record) => (
                      <tr key={record.week}>
                        <td>{record.week}</td>
                        <td>{record.daysText}</td>
                        <td>{record.change ?? ''}</td>
                        <td>{record.savedBy ?? ''}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="shk-caption">기록이 없습니다.</p>
            )}
            {data.canLog ? (
              <>
                <div className="shk-form-row">
                  <label className="shk-field">
                    <span className="shk-field-label">주차</span>
                    <select className="shk-select" value={week} onChange={(event) => settle(event.target.value, data)}>
                      {(data.weeks ?? []).map((item) => (
                        <option key={item.week} value={item.week}>
                          {item.days === null ? item.week : `${item.week} · ${item.days.toLocaleString('en-US')}일`}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="shk-field" style={{ width: 150 }}>
                    <span className="shk-field-label">단축 필요일수</span>
                    <input
                      className="shk-input"
                      type="number"
                      min={0}
                      max={data.daysMax}
                      step={1}
                      placeholder="일"
                      value={days}
                      onChange={(event) => setDays(event.target.value)}
                    />
                  </label>
                  <label className="shk-field" style={{ width: 160 }}>
                    <span className="shk-field-label">저장자</span>
                    <input className="shk-input" value={savedBy} maxLength={40} onChange={(event) => setSavedBy(event.target.value)} />
                  </label>
                </div>
                <div className="shk-form-row">
                  <ButtonTip text="고른 주차의 단축 필요일수를 모두가 보는 누적 진척 기록에 남깁니다(있으면 고칩니다)." locked={busy}>
                    <button
                      type="button"
                      className="capa-button capa-button-primary"
                      data-key="shortening_cumulative_record_save"
                      disabled={busy}
                      onClick={() => void saveRecord()}
                    >
                      <Icon name="save" />
                      기록 저장
                    </button>
                  </ButtonTip>
                  <ButtonTip text={fill?.help} locked={busy || !fill || fill.locked}>
                    <button
                      type="button"
                      className="capa-button"
                      data-key="shortening_cumulative_fill_this_week"
                      disabled={busy || !fill || fill.locked}
                      onClick={() => {
                        if (!fill || fill.days === null || !data.thisWeek) return
                        settle(data.thisWeek, data)
                        setDays(String(fill.days))
                        setFilled(fill.token)
                      }}
                    >
                      <Icon name="input" />
                      이번 주 값 넣기
                    </button>
                  </ButtonTip>
                  <ButtonTip
                    text={stored !== null ? `${week} 기록을 지웁니다 — 모든 사용자의 누적 진척에서 사라집니다.` : '이 주에는 기록이 없습니다.'}
                    locked={busy || stored === null}
                  >
                    <button
                      type="button"
                      className="capa-button"
                      data-key="shortening_cumulative_record_delete"
                      disabled={busy || stored === null}
                      onClick={() => void deleteRecord()}
                    >
                      <Icon name="delete" />
                      기록 지우기
                    </button>
                  </ButtonTip>
                </div>
                <FlashLine flash={recordFlash} />
              </>
            ) : null}
          </section>
          <section className="shk-dialog-section">
            <h4>
              <Icon name="flag" />
              최종 목표
            </h4>
            {data.canGoal ? (
              <>
                <div className="shk-form-row">
                  <label className="shk-field" style={{ width: 150 }}>
                    <span className="shk-field-label">목표 일수</span>
                    <input
                      className="shk-input"
                      type="number"
                      min={0}
                      max={data.daysMax}
                      step={1}
                      placeholder="일"
                      value={goalDays}
                      onChange={(event) => setGoalDays(event.target.value)}
                    />
                  </label>
                  <label className="shk-field">
                    <span className="shk-field-label">목표 주차</span>
                    <select className="shk-select" value={goalWeek} onChange={(event) => setGoalWeek(event.target.value)}>
                      <option value="" disabled>
                        주차
                      </option>
                      {(data.goalWeeks ?? []).map((item) => (
                        <option key={item} value={item}>
                          {item}
                        </option>
                      ))}
                    </select>
                  </label>
                </div>
                <div className="shk-form-row">
                  <ButtonTip text="모두가 보는 최종 목표(일수 · 주차)로 저장합니다 — 머리 띠 · 주차별 그림의 목표선이 바뀝니다." locked={busy}>
                    <button
                      type="button"
                      className="capa-button capa-button-primary"
                      data-key="shortening_cumulative_goal_save"
                      disabled={busy}
                      onClick={() => void saveGoal(false)}
                    >
                      <Icon name="flag" />
                      목표 저장
                    </button>
                  </ButtonTip>
                  <ButtonTip text={data.goal ? '최종 목표를 지웁니다 — 모든 사용자의 목표선이 사라집니다.' : '지울 목표가 없습니다.'} locked={busy || !data.goal}>
                    <button
                      type="button"
                      className="capa-button"
                      data-key="shortening_cumulative_goal_clear"
                      disabled={busy || !data.goal}
                      onClick={() => void saveGoal(true)}
                    >
                      <Icon name="delete" />
                      목표 지우기
                    </button>
                  </ButtonTip>
                </div>
                <FlashLine flash={goalFlash} />
              </>
            ) : (
              <p className="shk-caption">최종 목표 · {data.goalText}</p>
            )}
          </section>
        </>
      )}
    </>
  )
}

// ---------------------------------------------------------------- 기준선
export function BaselineSave(props: {
  baselines: Baselines
  refusal: string | null
  token: string
  query: () => URLSearchParams
  notify: Notify
  onSaved: (id: string | null) => void
}) {
  const { baselines } = props
  const [name, setName] = useState(baselines.defaultName)
  const [savedBy, setSavedBy] = useState('')
  const [nameRefusal, setNameRefusal] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [generation, setGeneration] = useState(0)
  if (!baselines.canSave) return null
  return (
    <Popover key={generation} label="기준선 저장" icon="bookmark_add" name="equipment_shortening_baseline_popover">
      {() =>
        props.refusal ? (
          <>
            <p className="shk-mark-line-text">
              <Icon name="block" />
              기준선 저장 막힘
            </p>
            {/* 꺼진 단추 까닭 풍선 — 지금 st.button(disabled, help=) 의 Streamlit 풍선(공용 풍선 부품 · 감싼 칸이 받음). */}
            <ButtonTip text={props.refusal} locked stretch>
              <button type="button" className="capa-button" disabled style={{ width: '100%' }}>
                <Icon name="bookmark_add" />
                기준선 저장
              </button>
            </ButtonTip>
          </>
        ) : (
          <form
            className="shk-dialog-section"
            onSubmit={(event) => {
              event.preventDefault()
              setBusy(true)
              void write(
                () => sendJson('POST', '/shortening/baselines', props.query(), { name, savedBy, token: props.token }),
                props.notify,
              ).then((result) => {
                setBusy(false)
                if (result.ok) {
                  setNameRefusal(null)
                  setName(baselines.defaultName)
                  setGeneration(generation + 1)
                  props.onSaved(null)
                } else if (result.code === 'name_taken' || result.code === 'name_invalid') {
                  setNameRefusal(result.flash?.text ?? null)
                } else if (result.code === 'plan_changed') {
                  props.onSaved(null)
                }
              })
            }}
          >
            {nameRefusal ? (
              <p className="shk-refusal" role="alert">
                {nameRefusal}
              </p>
            ) : null}
            <label className="shk-field">
              <span className="shk-field-label">
                기준선 이름 <Help text={baselines.nameHelp} />
              </span>
              <input
                className="shk-input"
                data-key="equipment_shortening_baseline_name"
                value={name}
                maxLength={baselines.nameMax}
                onChange={(event) => setName(event.target.value)}
              />
            </label>
            <label className="shk-field">
              <span className="shk-field-label">저장한 사람 (선택)</span>
              <input
                className="shk-input"
                value={savedBy}
                maxLength={baselines.savedByMax}
                placeholder="예: 홍길동 / 제조기술"
                onChange={(event) => setSavedBy(event.target.value)}
              />
            </label>
            {/* 제출 단추 풍선 — 지금 st.form_submit_button(help=) 의 Streamlit 풍선. */}
            <ButtonTip text={baselines.saveHelp} locked={busy} stretch>
              <button type="submit" className="capa-button" disabled={busy} data-key="equipment_shortening_baseline_submit">
                <Icon name="bookmark_add" />
                기준선 저장
              </button>
            </ButtonTip>
          </form>
        )
      }
    </Popover>
  )
}

export function BaselineDelete(props: { selected: { id: string; name: string }; notify: Notify; onDeleted: () => void }) {
  const [confirm, setConfirm] = useState(false)
  const [busy, setBusy] = useState(false)
  return (
    <Popover label="기준선 지우기" icon="bookmark_remove" name="equipment_shortening_baseline_delete_popover">
      {(close) => (
        <>
          <p className="shk-caption">「{props.selected.name}」 기준선을 지웁니다. 모든 사용자의 목록에서 사라지고 되돌릴 수 없습니다.</p>
          <label className="shk-row-inline">
            <input type="checkbox" checked={confirm} onChange={(event) => setConfirm(event.target.checked)} />
            정말 지웁니다
          </label>
          <button
            type="button"
            className="capa-button"
            disabled={busy}
            onClick={() => {
              setBusy(true)
              void write(
                () => sendJson('DELETE', `/shortening/baselines/${encodeURIComponent(props.selected.id)}`, null, { confirm, name: props.selected.name }),
                props.notify,
              ).then((result) => {
                setBusy(false)
                if (result.ok) {
                  close()
                  props.onDeleted()
                }
              })
            }}
          >
            <Icon name="delete" />
            기준선 지우기
          </button>
        </>
      )}
    </Popover>
  )
}

/** 「내려받기 ▾」(지금 render_download_menu — CSV 들 · 「진척 보고」) — 항목을 눌러 받아도 판은 열린 채다(지금 st.popover 안 st.download_button). */
export function Downloads(props: { label: string; items: { key: string; label: string; fileName: string; href: string }[] }) {
  return (
    <Popover label={props.label} icon="download" name="equipment_shortening_downloads">
      {() => (
        <>
          {props.items.map((item) => (
            <a key={item.key} className="shk-menu-item" href={item.href} download={item.fileName} data-key={item.key}>
              {/* 항목 그림은 파일 종류와 상관없이 내려받기 — 지금 앱 · 다른 「내려받기 ▾」 메뉴와 같은 꼴(보드 D7-LOOK ③). */}
              <Icon name="download" />
              {item.label}
            </a>
          ))}
        </>
      )}
    </Popover>
  )
}

/** 공정 고르기 칸(필요 단축 일정 · 표준 목표 조건 카드) — 한 줄 값 칸(처음 고른 공정 + 「외 n개」)을 누르면 판이 펴진다. 여럿 고른 뒤
 *  「적용」 한 번(고른 차례대로). 「선택 해제」 는 판 안의 고름만 비운다. 「적용」 뒤에도 팝오버는 열린 채다(지금 st.popover 는 판
 *  콜백이 부른 회차 뒤에도 열려 있다 — 적용한 고름 · 잠긴 「적용」 이 보인다). 판을 열면 「적용」 줄까지 보이게 사이드바를 굴리고, 키보드로
 *  적용하면 초점이 값 칸 단추로 돌아온다(「적용」 은 잠겨 초점을 잃는다 — 마우스 누름은 옮기지 않는다, 값 칸 풍선이 판을 덮지 않게). */
export function ProcessPicker(props: {
  name: string
  empty: string
  clearLabel: string
  options: { value: string; label: string }[]
  selected: readonly string[]
  onApply: (values: string[]) => void
  /** 이름 줄 끝 풍선. */
  help?: string
  dataKey?: string
}) {
  const label = (value: string) => props.options.find((option) => option.value === value)?.label ?? value
  const names = props.selected.map(label)
  const shown = names.length === 0 ? props.empty : names.length === 1 ? names[0] : `${names[0]} 외 ${names.length - 1}개`
  return (
    <div className="shk-field">
      <span className="shk-field-label">
        {props.name} {props.help ? <Help text={props.help} /> : null}
      </span>
      <Popover label={shown} name={props.dataKey ?? 'equipment_shortening_process_popover'} wide title={names.length >= 2 ? names.join(' · ') : undefined}>
        {() => <PickerBoard {...props} />}
      </Popover>
    </div>
  )
}

function PickerBoard(props: {
  clearLabel: string
  options: { value: string; label: string }[]
  selected: readonly string[]
  onApply: (values: string[]) => void
}) {
  const [draft, setDraft] = useState<string[]>([...props.selected])
  const [query, setQuery] = useState('')
  const actions = useRef<HTMLDivElement>(null)
  useLayoutEffect(() => {
    actions.current?.scrollIntoView?.({ block: 'nearest' })
  }, [])
  const same = draft.length === props.selected.length && draft.every((value, index) => value === props.selected[index])
  const shown = props.options.filter((option) => option.label.toLowerCase().includes(query.trim().toLowerCase()))
  return (
    <>
      <input
        className="shk-input"
        placeholder="찾기"
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === 'Escape' && query) {
            event.stopPropagation()
            setQuery('')
          }
        }}
      />
      <div className="shk-tiles">
        {shown.map((option) => {
          const on = draft.includes(option.value)
          return (
            <button
              key={option.value}
              type="button"
              className="shk-tile"
              aria-pressed={on}
              onClick={() => setDraft(on ? draft.filter((value) => value !== option.value) : [...draft, option.value])}
            >
              {option.label}
            </button>
          )
        })}
      </div>
      <div ref={actions} className="shk-form-row shk-picker-actions">
        <button type="button" className="capa-button" disabled={!draft.length} onClick={() => setDraft([])}>
          {props.clearLabel}
        </button>
        <button
          type="button"
          className="capa-button capa-button-primary"
          disabled={same}
          onClick={(event) => {
            props.onApply(draft)
            if (event.detail === 0) event.currentTarget.closest('.shk-popover')?.querySelector<HTMLElement>(':scope > button')?.focus()
          }}
        >
          적용
        </button>
      </div>
    </>
  )
}
