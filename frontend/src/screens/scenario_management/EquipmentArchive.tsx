// Purpose: 「설비 시나리오」 탭의 「보관…」(고른 시나리오 — 확인 체크 · 「보관 실행」, 지금 공식이거나 저장하지 않은 편집이 있으면 잠금)과 「보관함」(보관본 고르기 · 「되살리기」 · 영구 삭제 — 지울 양 한 줄 · 이름 입력 · 「영구 삭제 실행」).
// 글 · 잠금 까닭 · 지울 양은 서버가 짓고(api/equipment_scenario_archive.py), 쓰기 결과는 이웃 쓰기처럼 탭이 알린다(onDone).
import { useState } from 'react'
import { useEquipmentArchive, type ArchivedPick, type ArchiveTool } from '../../api/equipmentArchive.ts'
import type { Pair, WriteOutcome } from '../../api/equipmentScenario.ts'
import { EmptyLine } from '../../ui/kit/StateLine.tsx'
import { Caption, Checkbox, Notice as Place, Popover, Select, StButton, TextInput } from '../../ui/stlike/stlike.tsx'
import { BlockedWrite, useWrite, type WriteDone } from './EquipmentWrites.tsx'

function ArchiveForm(props: { scenarioId: string; tool: ArchiveTool; onStart: (scenario: string) => void; onDone: WriteDone; close: () => void }) {
  const { tool } = props
  const [agreed, setAgreed] = useState(false)
  const { busy, run } = useWrite(props.onDone)
  if (tool.kind === 'locked') return <BlockedWrite tool={{ ...tool, icon: 'archive' }} />
  return (
    <>
      <Checkbox label={tool.confirm} checked={agreed} onChange={setAgreed} name="equipment_scenario_manage_archive_confirm" />
      <StButton
        kind="primary"
        icon="archive"
        stretch
        busy={busy}
        disabled={!agreed}
        help={agreed ? tool.help : tool.help_locked}
        name="equipment_scenario_manage_archive"
        onClick={() => {
          props.onStart(props.scenarioId)
          void run('/equipment-scenarios/archive', { scenario_id: props.scenarioId, confirmed: agreed }, props.close)
        }}
      >
        {tool.button}
      </StButton>
    </>
  )
}

/** 고른 보관본 — 되살리기와 영구 삭제. 이름을 그대로 적어야 삭제 단추가 열린다(부르는 쪽이 보관본마다 새 칸으로 세운다). */
function PickedForm(props: { picked: ArchivedPick; texts: Record<string, string>; settling: boolean; onDone: WriteDone; close: () => void }) {
  const { picked, texts } = props
  const [typed, setTyped] = useState('')
  const { busy, run } = useWrite(props.onDone)
  const ready = typed.trim() === picked.name
  return (
    <>
      <StButton
        icon="unarchive"
        stretch
        busy={busy}
        disabled={props.settling}
        name="equipment_scenario_manage_unarchive"
        onClick={() => void run('/equipment-scenarios/unarchive', { scenario_id: picked.id }, props.close)}
      >
        {texts.unarchive ?? '되살리기'}
      </StButton>
      <div className="smg-delete">
        <Place kind="warning" icon="delete_forever">
          {picked.scope}
        </Place>
        <Caption>{picked.confirm}</Caption>
        <TextInput label={picked.confirm} labelHidden value={typed} onChange={setTyped} name="equipment_scenario_manage_purge_name" />
        <StButton
          icon="delete_forever"
          stretch
          danger={ready}
          busy={busy}
          disabled={!ready || props.settling}
          help={ready ? null : texts.purge_locked}
          name="equipment_scenario_manage_purge"
          onClick={() => void run('/equipment-scenarios/purge', { scenario_id: picked.id, typed, seen: picked.seen }, props.close)}
        >
          {texts.purge_run ?? '영구 삭제 실행'}
        </StButton>
      </div>
    </>
  )
}

/** 고른 시나리오 줄 끝의 두 단추 — 「보관…」 · 「보관함」. 등급이 모자라면 서지 않는다(서버 can_change). `scenario` 는 지금 값이 온 시나리오(오는 중이면 null). */
export function ArchiveWrites(props: {
  pair: Pair
  scenario: string | null
  active: boolean
  generation: number
  /** 그 시나리오를 보관하기 시작했다 — 답이 오기 전에 그것을 읽는 칸을 멈추게. */
  onArchive: (scenario: string) => void
  onDone: WriteDone
  /** 되살린 시나리오를 탭의 고르기에 둔다. */
  onRestored: (scenario: string) => void
}) {
  const [archived, setArchived] = useState<string | null>(null)
  const view = useEquipmentArchive(props.pair, props.scenario, archived, props.active, props.generation)
  const data = view.data
  if (!data?.can_change) return null
  const { archive, box, texts } = data
  const done: WriteDone = (outcome: WriteOutcome, close) => {
    const restored = outcome.ok ? outcome.reply.pick_scenario : undefined
    const line = props.onDone(outcome, close)
    if (restored) props.onRestored(restored)
    return line
  }
  return (
    <>
      {archive && data.scenario === props.scenario ? (
        <Popover key={`archive-${props.generation}`} label={texts.archive ?? '보관…'} icon="archive" name="equipment_scenario_manage_archive_popover">
          {(close) => <ArchiveForm key={data.scenario} scenarioId={data.scenario ?? ''} tool={archive} onStart={props.onArchive} onDone={done} close={close} />}
        </Popover>
      ) : null}
      {box ? (
        <Popover key={`box-${props.generation}`} label={texts.box ?? '보관함'} icon="inventory_2" name="equipment_scenario_manage_box_popover">
          {(close) =>
            box.picked ? (
              <div className="smg-archive">
                <Select
                  label={texts.archived_label ?? '보관본'}
                  options={box.items.map((item) => ({ value: item.id, label: item.name }))}
                  value={box.picked.id}
                  onChange={setArchived}
                  name="equipment_scenario_manage_archived"
                />
                <PickedForm key={box.picked.id} picked={box.picked} texts={texts} settling={view.isPlaceholderData} onDone={done} close={close} />
              </div>
            ) : (
              <EmptyLine look="line">{texts.box_empty}</EmptyLine>
            )
          }
        </Popover>
      ) : null}
    </>
  )
}
