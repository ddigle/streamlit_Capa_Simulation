// Purpose: 「설비 시나리오」 탭 쓰기 팝오버 — 시나리오 이름 바꾸기 · 배치 차이 모두 지우기(고른 시나리오), 이 리비전으로 되돌리기 · 여기서 새 시나리오 · 리비전명 · 공식으로 지정(고른 리비전), 옛 배포 흔적 「이대로 이어 쓰기」(탭 맨 위).
// 지금
// equipment_scenario_management 의 `_render_*` 와 같은 칸 · 차례 · 글이고, 글은 서버가 짓는다(결정 4). 확인 체크는 그 확인 글을
// 정한 값(token)에 묶여 값이 바뀌면 풀린 새 칸으로 선다(지금 체크 key 꼬리). 쓰기 결과는 부르는 쪽(onDone)이 알림 · 세션
// 옮기기 · 다시 받기를 한다.
import { useState } from 'react'
import {
  sendEquipmentWrite,
  type BranchTool,
  type ClearTool,
  type ClearToken,
  type EquipmentTools,
  type IconLine,
  type LegacyTool,
  type PublishTool,
  type RestoreTool,
  type WriteOutcome,
} from '../../api/equipmentScenario.ts'
import { ResendKey } from '../../api/write.ts'
import { Icon } from '../../ui/Icon.tsx'
import { Caption, Checkbox, Notice as Place, Popover, StButton, TextInput } from '../../ui/stlike/stlike.tsx'

/** 쓰기 결과를 받는 쪽 — 그 자리 곁에 둘 한 줄(「바뀐 것이 없습니다」 — 지금 `_unchanged` 의 st.info)이 있으면 돌려준다. */
export type WriteDone = (outcome: WriteOutcome, close: () => void) => string | null

function Line(props: { line: IconLine }) {
  return (
    <Caption className="smg-icon-line">
      {props.line.icon ? <Icon name={props.line.icon} /> : null}
      {props.line.text}
    </Caption>
  )
}

/** 누름 하나에 열쇠 하나 — 겹친 둘째 누름은 서버가 쓰지 않고 첫 답을 준다(지금 save_remembered · write_once). 답이 끊긴 누름 뒤 같은
 *  곳 · 같은 내용으로 다시 누르면 같은 열쇠로 보내 첫 쓰기의 답(새 리비전 · 옮길 쌍)을 받는다(ResendKey — 부르는 쪽은 끊긴 뒤 팝오버 ·
 *  칸을 그대로 둔다). 내용이 바뀌었거나 서버가 답한 뒤에는 새 열쇠다. */
export function useWrite(onDone: WriteDone) {
  const [busy, setBusy] = useState(false)
  const [beside, setBeside] = useState<string | null>(null)
  const [resend] = useState(() => new ResendKey())
  const run = async (path: string, body: unknown, close: () => void) => {
    if (busy) return
    const key = resend.take(JSON.stringify([path, body]))
    setBusy(true)
    setBeside(null)
    try {
      const outcome = await sendEquipmentWrite(path, body, key)
      resend.settle(!outcome.ok && Boolean(outcome.lost))
      // 쓰지 않은 누름(같은 이름)은 곁 한 줄이다.
      const line = onDone(outcome, close)
      if (line) setBeside(line)
    } finally {
      setBusy(false)
    }
  }
  return { busy, run, beside: beside ? <Place kind="info">{beside}</Place> : null }
}

/** 칸을 세울 때 본 이름을 따로 든다 — 고치지 않은 칸은 지금 이름을 따라가고(지금 seed_field), 쓰기는 본 이름과 대조한다. */
function useSeededName(current: string) {
  const [state, setState] = useState<{ seen: string; value: string; touched: boolean }>({ seen: current, value: current, touched: false })
  const shown = state.touched ? state : { seen: current, value: current, touched: false }
  return {
    value: shown.value,
    seen: shown.seen,
    set: (value: string) => setState({ seen: shown.seen, value, touched: true }),
  }
}

/** 막힌 쓰기 팝오버 — 표지 한 마디 · 꺼진 단추와 까닭 풍선(옛 배포 흔적 · 보관할 수 없는 시나리오). */
export function BlockedWrite(props: { tool: { mark: IconLine; button: string; icon: string; help: string } }) {
  return (
    <>
      <Line line={props.tool.mark} />
      <StButton kind="primary" icon={props.tool.icon} disabled stretch help={props.tool.help}>
        {props.tool.button}
      </StButton>
    </>
  )
}

function RenameForm(props: { scenarioId: string; name: string; texts: Record<string, string>; onDone: WriteDone; close: () => void }) {
  const field = useSeededName(props.name)
  const { busy, run, beside } = useWrite(props.onDone)
  return (
    <>
      <TextInput label={props.texts.rename_field ?? '이름'} value={field.value} onChange={field.set} name="equipment_scenario_manage_rename" />
      <StButton
        kind="primary"
        stretch
        busy={busy}
        name="equipment_scenario_manage_rename_button"
        onClick={() =>
          void run('/equipment-scenarios/rename', { scenario_id: props.scenarioId, name: field.value, seen_name: field.seen }, props.close)
        }
      >
        {props.texts.rename_button ?? '이름 바꾸기'}
      </StButton>
      {beside}
    </>
  )
}

/** 「배치 차이 모두 지우기」 확인 체크는 부르는 쪽이 쥔다(agreed — 그 시나리오 최신에 묶인 값) — 팝오버를 닫았다 열어도 켠 채
 *  남고(지금 체크 칸은 위젯 값), 다시 받은 확인 글의 최신이 바뀌면 풀린다. `notice` 는 그렇게 풀린 까닭 한 줄로, 지금처럼 체크 칸
 *  바로 위에 선다(clear_layout_unchecked_notice — 한 회차). */
function ClearForm(props: {
  scenarioId: string
  tool: ClearTool
  agreed: boolean
  onAgree: (agreed: boolean) => void
  notice: string | null
  onDone: WriteDone
  close: () => void
}) {
  const { tool } = props
  const [note, setNote] = useState('')
  const [savedBy, setSavedBy] = useState('')
  const { busy, run } = useWrite(props.onDone)
  if (tool.kind === 'legacy') return <BlockedWrite tool={tool} />
  const agreed = props.agreed
  return (
    <>
      <Caption>{tool.value_line}</Caption>
      <TextInput label={tool.fields.note} value={note} onChange={setNote} name="equipment_scenario_manage_clear_layout_note" />
      <TextInput label={tool.fields.saved_by} value={savedBy} onChange={setSavedBy} name="equipment_scenario_manage_clear_layout_by" />
      {props.notice ? (
        <div data-key="equipment_scenario_manage_clear_layout_unchecked">
          <Place kind="warning" icon="sync_problem">
            {props.notice}
          </Place>
        </div>
      ) : null}
      <Checkbox label={tool.confirm} checked={agreed} onChange={props.onAgree} name="equipment_scenario_manage_clear_layout_confirm" />
      <StButton
        kind="primary"
        icon="layers_clear"
        stretch
        busy={busy}
        disabled={!agreed}
        help={agreed ? tool.help : tool.help_locked}
        name="equipment_scenario_manage_clear_layout"
        onClick={() =>
          void run(
            '/equipment-scenarios/clear-layout',
            { scenario_id: props.scenarioId, token: tool.token, note, saved_by: savedBy },
            props.close,
          )
        }
      >
        {tool.button}
      </StButton>
    </>
  )
}

function RestoreForm(props: { scenarioId: string; revisionId: string; tool: RestoreTool; onDone: WriteDone; close: () => void }) {
  const { tool } = props
  const [name, setName] = useState('')
  const [note, setNote] = useState('')
  const [savedBy, setSavedBy] = useState('')
  const [agreed, setAgreed] = useState(false)
  const { busy, run } = useWrite(props.onDone)
  if (tool.kind === 'latest' || tool.kind === 'nothing') {
    return (
      <>
        {tool.captions.map((line) => (
          <Caption key={line}>{line}</Caption>
        ))}
      </>
    )
  }
  if (tool.kind === 'legacy') return <BlockedWrite tool={tool} />
  if (tool.kind === 'error') return <Place kind="error">{tool.text}</Place>
  return (
    <>
      <Caption>{tool.value_line}</Caption>
      <TextInput
        label={tool.fields.name}
        value={name}
        onChange={setName}
        placeholder={tool.fields.name_placeholder}
        maxLength={tool.fields.name_max}
        name="equipment_scenario_manage_restore_name"
      />
      <TextInput label={tool.fields.note} value={note} onChange={setNote} name="equipment_scenario_manage_restore_note" />
      <TextInput label={tool.fields.saved_by} value={savedBy} onChange={setSavedBy} name="equipment_scenario_manage_restore_by" />
      <Checkbox label={tool.confirm} checked={agreed} onChange={setAgreed} name="equipment_scenario_manage_restore_confirm" />
      <StButton
        kind="primary"
        icon="history"
        stretch
        busy={busy}
        disabled={!agreed}
        help={agreed ? tool.help : tool.help_locked}
        name="equipment_scenario_manage_restore"
        onClick={() =>
          void run(
            '/equipment-scenarios/restore',
            {
              scenario_id: props.scenarioId,
              revision_id: props.revisionId,
              token: tool.token,
              revision_name: name,
              note,
              saved_by: savedBy,
            },
            props.close,
          )
        }
      >
        {tool.button}
      </StButton>
    </>
  )
}

function BranchForm(props: { scenarioId: string; revisionId: string; tool: BranchTool; onDone: WriteDone; close: () => void }) {
  const { tool } = props
  const [name, setName] = useState('')
  const [createdBy, setCreatedBy] = useState('')
  const { busy, run } = useWrite(props.onDone)
  if (tool.kind === 'error') return <Place kind="error">{tool.text}</Place>
  return (
    <>
      <Caption>{tool.value_line}</Caption>
      <TextInput
        label={tool.fields.name}
        value={name}
        onChange={setName}
        placeholder={tool.fields.name_placeholder}
        name="equipment_scenario_manage_clone_name"
      />
      <TextInput label={tool.fields.created_by} value={createdBy} onChange={setCreatedBy} name="equipment_scenario_manage_clone_by" />
      <StButton
        kind="primary"
        icon="call_split"
        stretch
        busy={busy}
        help={tool.help}
        name="equipment_scenario_manage_clone"
        onClick={() =>
          void run(
            '/equipment-scenarios/clone',
            { scenario_id: props.scenarioId, revision_id: props.revisionId, name, created_by: createdBy },
            props.close,
          )
        }
      >
        {tool.button}
      </StButton>
    </>
  )
}

function RevisionNameForm(props: {
  scenarioId: string
  revisionId: string
  name: string
  help: string
  max: number
  texts: Record<string, string>
  onDone: WriteDone
  close: () => void
}) {
  const field = useSeededName(props.name)
  const { busy, run, beside } = useWrite(props.onDone)
  return (
    <>
      <TextInput
        label={props.texts.revision_name ?? '리비전명'}
        value={field.value}
        onChange={field.set}
        help={props.help}
        maxLength={props.max}
        name="equipment_scenario_manage_revision_name"
      />
      <StButton
        kind="primary"
        stretch
        busy={busy}
        name="equipment_scenario_manage_revision_name_button"
        onClick={() =>
          void run(
            '/equipment-scenarios/revision-name',
            { scenario_id: props.scenarioId, revision_id: props.revisionId, name: field.value, seen_name: field.seen },
            props.close,
          )
        }
      >
        {props.texts.revision_name_button ?? '리비전명 저장'}
      </StButton>
      {beside}
    </>
  )
}

function PublishForm(props: { scenarioId: string; revisionId: string; tool: PublishTool; onDone: WriteDone; close: () => void }) {
  const { tool } = props
  const [by, setBy] = useState('')
  const [note, setNote] = useState('')
  const { busy, run } = useWrite(props.onDone)
  if (tool.kind === 'error') return <Place kind="error">{tool.text}</Place>
  return (
    <>
      {tool.lines.map((line) => (
        <Line key={line.text} line={line} />
      ))}
      <TextInput label={tool.fields.released_by} value={by} onChange={setBy} name="equipment_scenario_manage_publish_by" />
      <TextInput label={tool.fields.note} value={note} onChange={setNote} name="equipment_scenario_manage_publish_note" />
      <StButton
        kind="primary"
        stretch
        busy={busy}
        disabled={tool.disabled}
        help={tool.help}
        name="equipment_scenario_manage_publish"
        onClick={() =>
          void run(
            '/equipment-scenarios/publish',
            { scenario_id: props.scenarioId, revision_id: props.revisionId, token: tool.token, released_by: by, note },
            props.close,
          )
        }
      >
        {tool.button}
      </StButton>
    </>
  )
}

/** 「배치 차이 모두 지우기」 확인 체크 — 켠 값(그 시나리오 최신에 묶인 token) · 바꾸기 · 체크가 풀린 까닭(팝오버 안 몫). */
export type ClearAgree = { held: ClearToken | null; set: (token: ClearToken | null) => void; notice: string | null }

/** 쥔 체크 값이 지금 확인 글(같은 시나리오 · 같은 최신)의 것인가 — 최신이 바뀌면 풀린 새 칸이다(지금 체크 key 꼬리). */
function clearAgreed(tool: ClearTool | null, held: ClearToken | null): boolean {
  if (!held || !tool || tool.kind !== 'ready') return false
  return tool.token.scenario === held.scenario && tool.token.latest === held.latest
}

/** 고른 시나리오 줄 오른쪽 — 「시나리오 이름 바꾸기」 · 「배치 차이 모두 지우기」(가정 시나리오 최신에 배치 차이가 있을 때만). */
export function ScenarioWrites(props: { tools: EquipmentTools; generation: number; onDone: WriteDone; clear: ClearAgree }) {
  const { tools } = props
  const scenario = tools.scenario
  if (!scenario || !tools.can_change) return null
  const texts = tools.texts
  return (
    <>
      <Popover key={`rename-${props.generation}`} label={texts.rename ?? '시나리오 이름 바꾸기'} icon="edit" name="equipment_scenario_manage_rename_popover">
        {(close) => <RenameForm scenarioId={scenario.id} name={scenario.name} texts={texts} onDone={props.onDone} close={close} />}
      </Popover>
      {scenario.clear ? (
        <Popover key={`clear-${props.generation}`} label={texts.clear ?? '배치 차이 모두 지우기'} icon="layers_clear" name="equipment_scenario_manage_clear_layout_popover">
          {(close) => (
            <ClearForm
              key={scenario.clear?.kind === 'ready' ? `${scenario.clear.token.latest}` : 'legacy'}
              scenarioId={scenario.id}
              tool={scenario.clear as ClearTool}
              agreed={clearAgreed(scenario.clear, props.clear.held)}
              onAgree={(agreed) => {
                const tool = scenario.clear
                props.clear.set(agreed && tool?.kind === 'ready' ? tool.token : null)
              }}
              notice={props.clear.notice}
              onDone={props.onDone}
              close={close}
            />
          )}
        </Popover>
      ) : null}
    </>
  )
}

/** 고른 리비전 작업 줄 — 「이 리비전 불러오기」(부르는 쪽) 뒤에 되돌리기 · 새 시나리오 · 리비전명(관리자부터), 공식으로 지정. */
export function RevisionWrites(props: { tools: EquipmentTools; generation: number; onDone: WriteDone }) {
  const { tools } = props
  const scenario = tools.scenario
  const revision = tools.revision
  if (!scenario || !revision) return null
  const texts = tools.texts
  return (
    <>
      {tools.can_change && revision.restore ? (
        <Popover key={`restore-${props.generation}`} label={texts.restore ?? '이 리비전으로 되돌리기'} icon="history" name="equipment_scenario_manage_restore_popover">
          {(close) => (
            <RestoreForm
              key={revision.restore?.kind === 'ready' ? revision.restore.token : `${revision.id}-${revision.restore?.kind}`}
              scenarioId={scenario.id}
              revisionId={revision.id}
              tool={revision.restore as RestoreTool}
              onDone={props.onDone}
              close={close}
            />
          )}
        </Popover>
      ) : null}
      {tools.can_change && revision.branch ? (
        <Popover key={`branch-${props.generation}`} label={texts.branch ?? '여기서 새 시나리오'} icon="call_split" name="equipment_scenario_manage_clone_popover">
          {(close) => (
            <BranchForm
              key={revision.id}
              scenarioId={scenario.id}
              revisionId={revision.id}
              tool={revision.branch as BranchTool}
              onDone={props.onDone}
              close={close}
            />
          )}
        </Popover>
      ) : null}
      {tools.can_change ? (
        <Popover key={`revision-name-${props.generation}`} label={texts.revision_name ?? '리비전명'} icon="label" name="equipment_scenario_manage_revision_name_popover">
          {(close) => (
            <RevisionNameForm
              key={revision.id}
              scenarioId={scenario.id}
              revisionId={revision.id}
              name={revision.name}
              help={revision.name_help}
              max={revision.name_max}
              texts={texts}
              onDone={props.onDone}
              close={close}
            />
          )}
        </Popover>
      ) : null}
      {tools.can_publish && revision.publish ? (
        <Popover key={`publish-${props.generation}`} label={texts.publish ?? '공식으로 지정'} icon="verified" name="equipment_scenario_manage_publish_popover">
          {(close) => (
            <PublishForm
              key={revision.publish?.kind === 'ready' ? JSON.stringify(revision.publish.token) : revision.id}
              scenarioId={scenario.id}
              revisionId={revision.id}
              tool={revision.publish as PublishTool}
              onDone={props.onDone}
              close={close}
            />
          )}
        </Popover>
      ) : null}
    </>
  )
}

/** 옛 배포 흔적 칸 — 값 한 줄과 「이대로 이어 쓰기」(개발자만 · 확인 체크 뒤). 흔적이 없으면 아무것도 그리지 않는다. */
export function LegacyTrace(props: { tool: LegacyTool | null; onDone: WriteDone }) {
  const { tool } = props
  const [agreed, setAgreed] = useState(false)
  const { busy, run } = useWrite(props.onDone)
  if (!tool) return null
  return (
    <div className="smg-legacy" data-key="equipment_scenario_manage_legacy">
      <Line line={tool.line} />
      {tool.kind === 'error' ? <Place kind="error">{tool.text}</Place> : null}
      {tool.kind === 'blocked' ? (
        <>
          <Line line={tool.mark} />
          <StButton icon="fast_forward" disabled help={tool.help} name="equipment_scenario_manage_continue">
            {tool.button}
          </StButton>
        </>
      ) : null}
      {tool.kind === 'ready' ? (
        <>
          <Checkbox
            key={JSON.stringify(tool.token)}
            label={tool.confirm}
            checked={agreed}
            onChange={setAgreed}
            name="equipment_scenario_manage_continue_confirm"
          />
          <StButton
            icon="fast_forward"
            busy={busy}
            disabled={!agreed}
            help={agreed ? tool.help : tool.help_locked}
            name="equipment_scenario_manage_continue"
            onClick={() => void run('/equipment-scenarios/legacy-ack', { token: tool.token }, () => setAgreed(false))}
          >
            {tool.button}
          </StButton>
        </>
      ) : null}
    </div>
  )
}
