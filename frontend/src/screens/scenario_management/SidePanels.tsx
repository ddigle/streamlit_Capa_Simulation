// Purpose: 오른쪽 칸 셋 — 「저장 전 변경」(수 넷 · 옛 값 → 새 값 · 줄 되돌리기 · 「모두 버리기」 팝오버 · 「변경 저장」 · 결과 칸), 「공식 이력」(최근 20건 읽기 표), 「보관함」(보관본 고르기 · 「되살리기」 · 영구 삭제 — 지워질 양 한 줄 · 이름 입력 · 「영구 삭제 실행」).
// 쓰기는 지금 저장소 함수를 부르는 새 서버 창구다.
import { useState } from 'react'
import { postJson, useArchived, useHistory, type Changes, type ListDraft, type Notice, type ScenarioView } from '../../api/scenarioMgmt.ts'
import type { TableBlock } from '../../api/types.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { Badge as KitBadge } from '../../ui/kit/Badge.tsx'
import { LoadingLine } from '../../ui/kit/StateLine.tsx'
import { Caption, Notice as Place, Popover, Select, StButton, TextInput } from '../../ui/stlike/stlike.tsx'
import { announce, asTable, block, errorText, SCREEN } from './common.ts'

export function ChangesPanel(props: { view: ScenarioView; changes: Changes; draft: ListDraft; setDraft: (draft: ListDraft) => void; refresh: () => void }) {
  const { changes, draft, setDraft, view } = props
  const texts = view.ui.texts
  const [result, setResult] = useState<Notice | null>(null)
  const [busy, setBusy] = useState(false)
  const counts = changes.counts
  const hasEdits = Object.keys(draft.scenarios).length > 0 || Object.keys(draft.revisions).length > 0 || draft.order !== null

  const revert = (kind: 'scenario' | 'revision', id: string) => {
    const key = kind === 'scenario' ? 'scenarios' : 'revisions'
    const next = { ...draft[key] }
    delete next[id]
    setDraft({ ...draft, [key]: next })
  }
  const discard = () => {
    if (!hasEdits) {
      setResult({ kind: 'info', text: '버릴 것이 없습니다.' })
      return
    }
    setDraft({ ...draft, scenarios: {}, revisions: {}, order: null, order_base: null })
    setResult({ kind: 'info', text: '저장하지 않은 이름 · 순서 고침을 모두 버렸습니다.' })
  }
  const save = async () => {
    setBusy(true)
    setResult(null)
    try {
      const done = await postJson<{ saved: boolean; draft?: ListDraft; notices: Notice[] }>('/scenario-mgmt/list/save', { draft })
      if (done.draft) setDraft(done.draft)
      const first = done.notices[0] ?? null
      setResult(first)
      if (first?.kind === 'success') announce(done.notices)
      if (done.saved) props.refresh()
    } catch (error) {
      setResult({ kind: 'error', text: errorText(error, '저장하지 못했습니다.') })
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="smg-changes" data-key="scenario_list_changes">
      <div className="smg-counts" aria-label="저장 전 변경 수">
        <span>시나리오명 {counts.scenario.toLocaleString()}</span>
        <span>순서 {counts.order.toLocaleString()}</span>
        <span>리비전명 {counts.revision.toLocaleString()}</span>
        <span data-blocked={counts.blocked > 0 || undefined}>막힘 {counts.blocked.toLocaleString()}</span>
      </div>
      {changes.groups.map((group) => (
        <div key={group.id} className="smg-change-group">
          <div className="smg-change-name">{group.name}</div>
          {group.lines.map((line) => (
            <div key={`${line.kind}:${line.id}`} className="smg-change-line" data-problem={line.problem ? true : undefined}>
              <span className="smg-change-label">{line.label}</span>
              {line.mark ? (
                <KitBadge look="stl" mark="green" title={line.note}>
                  {line.mark}
                </KitBadge>
              ) : null}
              <span className="smg-change-before">{line.before}</span>
              <Icon name="arrow_forward" />
              <span className="smg-change-after">{line.after}</span>
              {line.problem ? <span className="smg-change-problem">{line.problem}</span> : null}
              <StButton kind="tertiary" icon="undo" onClick={() => revert(line.kind, line.id)}>
                되돌리기
              </StButton>
            </div>
          ))}
        </div>
      ))}
      {changes.order.moved > 0 || changes.order.problem ? (
        <div className="smg-change-line" data-problem={changes.order.problem ? true : undefined}>
          <span className="smg-change-label">순서</span>
          <span>{changes.order.moved.toLocaleString()}줄 옮김</span>
          {changes.order.problem ? <span className="smg-change-problem">{changes.order.problem}</span> : null}
          <StButton kind="tertiary" icon="undo" onClick={() => setDraft({ ...draft, order: null, order_base: null })}>
            되돌리기
          </StButton>
        </div>
      ) : null}
      <div className="smg-actions">
        <Popover label={texts.discard ?? '모두 버리기'} icon="delete_sweep" name="scenario_list_discard_v1">
          {(close) => (
            <>
              <Caption>저장하지 않은 이름 · 순서 고침을 모두 버립니다 — 되돌릴 수 없습니다.</Caption>
              <StButton
                kind="primary"
                icon="delete_forever"
                onClick={() => {
                  discard()
                  close()
                }}
              >
                {`${texts.discard ?? '모두 버리기'} 확인`}
              </StButton>
            </>
          )}
        </Popover>
        <StButton kind="primary" icon="save" busy={busy} name="scenario_list_save" onClick={save}>
          {texts.save_changes}
        </StButton>
      </div>
      {result ? (
        <Place kind={result.kind === 'success' ? 'success' : result.kind === 'error' ? 'error' : result.kind === 'warning' ? 'warning' : 'info'}>{result.text}</Place>
      ) : null}
    </div>
  )
}

export function HistoryPanel() {
  const history = useHistory(true, 0)
  const table = block<TableBlock>(history.data?.blocks, 'history')
  if (history.isError) return <Place kind="error">{errorText(history.error)}</Place>
  if (!table) return history.isLoading ? <LoadingLine /> : null
  return <DataTable screen={SCREEN} name="official_history" table={asTable(table)} label="공식 이력" />
}

export function ArchivePanel(props: { view: ScenarioView; refresh: () => void }) {
  const texts = props.view.ui.texts
  const [chosen, setChosen] = useState<string | null>(null)
  const [version, setVersion] = useState(0)
  const archived = useArchived(chosen, true, version)
  const [typed, setTyped] = useState('')
  const [failure, setFailure] = useState<string | null>(null)
  const data = archived.data
  if (archived.isError) return <Place kind="error">{errorText(archived.error)}</Place>
  if (!data) return archived.isLoading ? <LoadingLine /> : null
  if (!data.items.length) return <Caption>{texts.archived_empty}</Caption>
  const current = data.items.find((item) => item.id === data.chosen) ?? data.items[0]
  if (!current) return null
  const ready = typed.trim() === current.name

  const write = async (path: string, body: Record<string, unknown>) => {
    setFailure(null)
    try {
      const done = await postJson<{ notices: Notice[] }>(path, body)
      announce(done.notices)
      setChosen(null)
      setTyped('')
      setVersion(version + 1)
      props.refresh()
    } catch (error) {
      setFailure(errorText(error))
    }
  }

  return (
    <div className="smg-archive" data-key="scenario_archived">
      <Select
        label={texts.archived_label ?? '보관본'}
        options={data.items.map((item) => ({ value: item.id, label: item.name }))}
        value={current.id}
        onChange={(value) => {
          setChosen(value)
          setTyped('')
        }}
        name="scenario_list_archived_id"
      />
      {props.view.ui.can.archive ? (
        <div className="smg-half">
          <StButton icon="unarchive" stretch name="scenario_archived_restore" onClick={() => void write('/scenario-mgmt/restore', { scenario_id: current.id })}>
            {texts.restore}
          </StButton>
        </div>
      ) : null}
      {props.view.ui.can.delete ? (
        <div className="smg-delete">
          {data.scope ? (
            <Place kind="warning" icon="delete_forever">
              {data.scope}
            </Place>
          ) : null}
          <Caption>{data.confirm}</Caption>
          <TextInput
            label={data.confirm ?? ''}
            labelHidden
            value={typed}
            onChange={setTyped}
            name="scenario_list_delete_confirm"
          />
          <StButton
            icon="delete_forever"
            danger={ready}
            disabled={!ready}
            help={ready ? null : texts.delete_lock_help}
            name="scenario_list_delete_execute"
            onClick={() => void write('/scenario-mgmt/delete', { scenario_id: current.id, typed })}
          >
            {texts.delete_run}
          </StButton>
        </div>
      ) : null}
      {failure ? <Place kind="error">{failure}</Place> : null}
    </div>
  )
}
