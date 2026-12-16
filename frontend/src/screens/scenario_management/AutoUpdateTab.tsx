// Purpose: 「자동 갱신」 탭 — 지금 auto_official_update_tab 의 모습.
// 「지금 상태」(예약 · 다음 실행 · 현재 공식버전 값 줄) · 「설정」(공용
// 버전 줄 · 켜기 · 확인 시각 · 키워드 · 기준 확보율 · 「설정 저장」 · 바꾼 사람 — 개발자만 고치고 관리자는 값만) · 「지금 실행」
// (개발자만 — 결과 오류 · 경고는 단추 아래 칸에도) · 「실행 기록」(off 공정 목록 접는 상자) · 「설정 변경 기록」. 상태 알림 AU-01 ·
// AU-02 는 이 탭이 열린 때만 낸다. 글 · 표는 서버가 짓는다(결정 4).
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useId, useState } from 'react'
import { getJson } from '../../api/client.ts'
import { postJson, type Notice, type TableData } from '../../api/scenarioMgmt.ts'
import type { AlertNote } from '../../api/types.ts'
import { alertsStore } from '../../state/alerts.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { Toggle } from '../../ui/controls.tsx'
import { LoadingLine } from '../../ui/kit/StateLine.tsx'
import { Help as TipHelp } from '../../ui/Tip.tsx'
import { Caption, Expander, Help, Notice as Place, Spinner, StButton, TextInput } from '../../ui/stlike/stlike.tsx'
import { announce, asTable, errorText, SCREEN, TITLE } from './common.ts'

type StatusLine = { label: string; value: string; tone?: 'orange' | 'red'; help?: string; tail?: string }
type Config = { enabled: boolean; check_time: string; keyword: string; threshold_percent: number }
type Table = TableData

type AutoUpdate = {
  blocks: Record<string, { items: AlertNote[] }>
  status: { lines: StatusLine[]; caption: string | null; error: string | null }
  settings: {
    version: number
    version_line: string
    read_only: boolean
    config: Config
    limits: { keyword: number; min: number; max: number }
    helps: Record<'enabled' | 'time' | 'keyword' | 'threshold' | 'changed_by', string>
  }
  run: { can: boolean; help: string }
  history: {
    runs: Table | null
    runs_caption: string
    runs_empty: string
    off: { label: string; table: Table | null; empty: string }
    changes: Table | null
    changes_empty: string
  }
}

const KEY = ['scenario_management', 'auto_update'] as const

function Card(props: { icon: string; title: string; side?: string | undefined; name: string; children: React.ReactNode }) {
  return (
    <section className="smg-card" data-key={props.name}>
      <div className="smg-card-head">
        <h4 className="smg-card-title">
          <Icon name={props.icon} />
          {props.title}
        </h4>
        {props.side ? <span className="smg-card-side">{props.side}</span> : null}
      </div>
      {props.children}
    </section>
  )
}

function Line(props: { line: StatusLine }) {
  const { line } = props
  return (
    <p className="smg-value-row">
      <strong>{line.label}</strong> · <span data-tone={line.tone}>{line.value}</span>
      {line.tail ?? ''}
      <Help text={line.help} />
    </p>
  )
}

/** 소수 한 자리 숫자 칸(st.number_input format %.1f · step 1) — 치는 동안 글을 들고 확정 때 끼운다. */
function DecimalInput(props: { label: string; value: number; min: number; max: number; help: string; disabled: boolean; onChange: (value: number) => void }) {
  const id = useId()
  const [typing, setTyping] = useState<string | null>(null)
  const clamp = (value: number) => Math.min(props.max, Math.max(props.min, value))
  const commit = (raw: string) => {
    const parsed = Number.parseFloat(raw)
    if (Number.isFinite(parsed)) props.onChange(clamp(parsed))
    setTyping(null)
  }
  return (
    <div className="stl-field smg-au-number">
      <div className="stl-label">
        <label htmlFor={id}>{props.label}</label>
        <Help text={props.help} />
      </div>
      <div className="stl-number">
        <input
          id={id}
          className="stl-input"
          inputMode="decimal"
          disabled={props.disabled}
          value={typing ?? props.value.toFixed(1)}
          onChange={(event) => setTyping(event.target.value)}
          onBlur={(event) => commit(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter') commit(event.currentTarget.value)
          }}
        />
        <button type="button" className="stl-number-step" aria-label="줄이기" disabled={props.disabled} onClick={() => props.onChange(clamp(props.value - 1))}>
          <Icon name="remove" />
        </button>
        <button type="button" className="stl-number-step" aria-label="늘리기" disabled={props.disabled} onClick={() => props.onChange(clamp(props.value + 1))}>
          <Icon name="add" />
        </button>
      </div>
    </div>
  )
}

function placeKind(kind: Notice['kind']): 'error' | 'warning' | 'success' | 'info' {
  return kind
}

export function AutoUpdateTab(props: { active: boolean }) {
  const queryClient = useQueryClient()
  const query = useQuery({ queryKey: KEY, queryFn: () => getJson<AutoUpdate>('/scenario-mgmt/auto-update'), staleTime: 30_000 })
  const data = query.data
  // 설정 칸 초안 — 저장본 version 이 바뀌면 그 값으로 다시 선다(지금 칸은 key 없이 value= 를 따라온다).
  const [draft, setDraft] = useState<{ version: number; config: Config } | null>(null)
  const [changedBy, setChangedBy] = useState('')
  const [settingsLine, setSettingsLine] = useState<Notice | null>(null)
  const [saving, setSaving] = useState(false)
  const [running, setRunning] = useState(false)
  const [runLine, setRunLine] = useState<Notice | null>(null)
  const [offOpen, setOffOpen] = useScreenValue(SCREEN, 'auto_off_open', false)

  useEffect(() => {
    if (!props.active || !data) return
    const notes = Object.values(data.blocks).flatMap((block) => block.items)
    alertsStore.getState().ingest(notes, { title: TITLE, href: SCREEN })
  }, [props.active, data])

  if (!data) {
    if (query.isError) return <Place kind="error">{errorText(query.error)}</Place>
    return query.isPending ? <LoadingLine /> : null
  }
  const settings = data.settings
  const held = draft && draft.version === settings.version ? draft.config : settings.config
  const setConfig = (config: Config) => setDraft({ version: settings.version, config })
  const readOnly = settings.read_only
  const history = data.history

  const save = async () => {
    setSaving(true)
    setSettingsLine(null)
    try {
      const done = await postJson<{ saved: boolean; version?: number; notice: Notice }>('/scenario-mgmt/auto-update/settings', {
        ...held,
        changed_by: changedBy,
        expected_version: settings.version,
      })
      if (done.saved) {
        announce([done.notice])
        setDraft(null)
        setChangedBy('')
        await queryClient.invalidateQueries({ queryKey: KEY })
      } else {
        setSettingsLine(done.notice)
      }
    } catch (error) {
      setSettingsLine({ kind: 'error', text: errorText(error, '저장하지 못했습니다.') })
    } finally {
      setSaving(false)
    }
  }

  const run = async () => {
    setRunning(true)
    setRunLine(null)
    try {
      const done = await postJson<{ notices: Notice[] }>('/scenario-mgmt/auto-update/run', {})
      announce(done.notices)
      setRunLine(done.notices.find((notice) => notice.place === 'beside') ?? null)
      // 발행했으면 공식버전이 바뀐다 — 계산 화면 · 껍데기 상태도 다시 받는다.
      await queryClient.invalidateQueries()
    } catch (error) {
      setRunLine({ kind: 'error', text: errorText(error, '돌리지 못했습니다.') })
    } finally {
      setRunning(false)
    }
  }

  return (
    <div className="smg-auto" data-key="auto_official_update">
      <Card icon="schedule" title="지금 상태" name="auto_official_update_status">
        {data.status.lines.map((line) => (
          <Line key={line.label} line={line} />
        ))}
        {data.status.caption ? <Caption>{data.status.caption}</Caption> : null}
        {data.status.error ? (
          <div className="capa-data-error" role="alert">
            {data.status.error}
          </div>
        ) : null}
      </Card>
      <Card icon="tune" title="설정" side={settings.version_line} name="auto_official_update_settings">
        <div className="smg-au-form" data-readonly={readOnly || undefined}>
          {/* 토글 help ⓘ — 지금 st.toggle(help=) 의 Streamlit 풍선(글 뒤 ⓘ · Markdown 글 — `코드`)을 공용 풍선 부품으로. 잠긴 토글이어도 ⓘ 는 풍선을 연다. */}
          <span className="smg-au-toggle">
            <span className={readOnly ? 'smg-au-locked' : undefined}>
              <Toggle label="자동 갱신 켜기" checked={held.enabled} onChange={(value) => !readOnly && setConfig({ ...held, enabled: value })} dataKey="auto_official_update_enabled" />
            </span>
            <TipHelp text={settings.helps.enabled} label="자동 갱신 켜기 도움말" className="stl-help" />
          </span>
          <div className="smg-au-row">
            <div className="stl-field smg-au-time">
              <div className="stl-label">
                <label htmlFor="smg-au-time">확인 시각</label>
                <Help text={settings.helps.time} />
              </div>
              <input
                id="smg-au-time"
                type="time"
                step={60}
                className="stl-input"
                disabled={readOnly}
                value={held.check_time}
                onChange={(event) => setConfig({ ...held, check_time: event.target.value })}
              />
            </div>
            <div className="smg-au-keyword">
              <TextInput
                label="시뮬레이션명 키워드"
                value={held.keyword}
                maxLength={settings.limits.keyword}
                help={settings.helps.keyword}
                disabled={readOnly}
                onChange={(value) => setConfig({ ...held, keyword: value })}
                name="auto_official_update_keyword"
              />
            </div>
            <DecimalInput
              label="기준 확보율(%)"
              value={held.threshold_percent}
              min={settings.limits.min}
              max={settings.limits.max}
              help={settings.helps.threshold}
              disabled={readOnly}
              onChange={(value) => setConfig({ ...held, threshold_percent: value })}
            />
          </div>
          {readOnly ? null : (
            <div className="smg-au-row smg-au-bottom">
              <StButton kind="primary" icon="save" busy={saving} name="auto_official_update_save" onClick={() => void save()}>
                설정 저장
              </StButton>
              <div className="smg-au-by">
                <TextInput label="바꾼 사람(선택)" value={changedBy} help={settings.helps.changed_by} onChange={setChangedBy} name="auto_official_update_changed_by" />
              </div>
            </div>
          )}
        </div>
        {settingsLine ? <Place kind={placeKind(settingsLine.kind)}>{settingsLine.text}</Place> : null}
      </Card>
      {data.run.can ? (
        <section className="smg-card" data-key="auto_official_update_run">
          <div>
            {/* 단추 풍선(지금 st.button(help=) — 보이는 「?」 없이 단추에 올리면 뜬다). */}
            <StButton icon="play_arrow" busy={running} help={data.run.help} name="auto_official_update_run_now" onClick={() => void run()}>
              지금 실행
            </StButton>
          </div>
          {running ? <Spinner text="자동 갱신 회차를 돌리는 중입니다..." /> : null}
          {runLine ? <Place kind={placeKind(runLine.kind)}>{runLine.text}</Place> : null}
        </section>
      ) : null}
      <Card icon="history" title="실행 기록" name="auto_official_update_runs">
        {history.runs ? (
          <>
            <Caption>{history.runs_caption}</Caption>
            <DataTable screen={SCREEN} name="auto_update_runs" table={asTable(history.runs)} label="실행 기록" />
            <Expander label={history.off.label} open={offOpen} onToggle={setOffOpen} name="auto_official_update_off_list_expander">
              {history.off.table ? (
                <DataTable screen={SCREEN} name="auto_update_off" table={asTable(history.off.table)} label="off 공정 목록" />
              ) : (
                <Caption>{history.off.empty}</Caption>
              )}
            </Expander>
          </>
        ) : (
          <Caption>{history.runs_empty}</Caption>
        )}
      </Card>
      <Card icon="manage_history" title="설정 변경 기록" name="auto_official_update_setting_history">
        {history.changes ? (
          <DataTable screen={SCREEN} name="auto_update_changes" table={asTable(history.changes)} label="설정 변경 기록" />
        ) : (
          <Caption>{history.changes_empty}</Caption>
        )}
      </Card>
    </div>
  )
}
