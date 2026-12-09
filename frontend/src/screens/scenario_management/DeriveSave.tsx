// Purpose: 파생 저장(월 머지 · 부대공정 얹기) 공통 조각 — 값 줄(이름 · 주황 값 · 꼬리 · 풍선), 잠긴 저장 단추(까닭 풍선 — UI-INP-07), 저장 칸(가상제품 이력 펼침 · 출처 메모 펼침 · 새 이름 · 추가 메모 · 「새 시나리오로 저장」 — 지금 render_derived_save 차례).
// 기본 이름은 친 이름이 없을 때 원본을 따라간다 — 친 이름은 그 기본 이름에 묶여 원본이 바뀌면 새 기본 이름으로 돌아간다(지금 이름 칸 세대 규칙).
// 같은 요청으로 이미 저장했으면 단추를 잠그고 그 까닭을 풍선에 둔다(지금 saved_button_help).
import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import type { DeriveSave, ValueLine } from '../../api/scenarioDerive.ts'
import type { Notice } from '../../api/scenarioMgmt.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { Caption, Expander, Help, Notice as Place, Spinner, StButton, TextArea, TextInput } from '../../ui/stlike/stlike.tsx'
import { announce, asTable, errorText, SCREEN } from './common.ts'

export type SaveAnswer = { scenario_id: string; revision_id: string; saved_help: string; notices: Notice[] }

export function ValueLines(props: { lines: readonly ValueLine[] | undefined }) {
  return (
    <>
      {(props.lines ?? []).map((line, at) => (
        <Caption key={`${line.label}-${at}`} className="smg-derive-line">
          <strong>{line.label}</strong> <span data-tone={line.tone}>{line.value}</span>
          {line.tail ? ` · ${line.tail}` : ''}
          <Help text={line.help} />
        </Caption>
      ))}
    </>
  )
}

export function LockedSave(props: { texts: Record<string, string>; help: string; name: string }) {
  return (
    <div>
      <StButton kind="primary" disabled help={props.help} name={props.name}>
        {props.texts.derived_submit}
      </StButton>
    </div>
  )
}

export function DeriveSaveForm(props: {
  save: DeriveSave
  texts: Record<string, string>
  /** 저장 요청 열쇠(원본 · 범위 · 처리 — 같으면 같은 저장). */
  requestKey: string
  name: string
  /** 미리보기가 새 입력으로 다시 오는 중(앞 값을 들고 있음) — 그동안은 누르지 못한다. */
  stale?: boolean
  send: (name: string, note: string) => Promise<SaveAnswer>
}) {
  const { save, texts, requestKey } = props
  const queryClient = useQueryClient()
  const [typed, setTyped] = useState<{ base: string; value: string } | null>(null)
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [refused, setRefused] = useState<{ key: string; text: string } | null>(null)
  const [saved, setSaved] = useState<{ key: string; help: string } | null>(null)
  const [virtualOpen, setVirtualOpen] = useState(false)
  const [provenanceOpen, setProvenanceOpen] = useState(false)
  if (save.error) return <Place kind="error">{save.error}</Place>
  const fallback = save.default_name ?? ''
  const name = typed !== null && typed.base === fallback ? typed.value : fallback
  const done = saved?.key === requestKey

  const submit = async () => {
    setBusy(true)
    setRefused(null)
    try {
      const answer = await props.send(name, note)
      announce(answer.notices)
      setSaved({ key: requestKey, help: answer.saved_help })
      await queryClient.invalidateQueries({ queryKey: ['scenario_management'] })
    } catch (error) {
      setRefused({ key: requestKey, text: errorText(error, '저장하지 못했습니다.') })
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="smg-form" data-key={`${props.name}_save_form`}>
      {save.virtual ? (
        <Expander label={save.virtual.label} open={virtualOpen} onToggle={setVirtualOpen} name={`${props.name}_virtual_products_expander`}>
          <DataTable screen={SCREEN} name={`${props.name}_virtual_products`} table={asTable(save.virtual.table)} label={save.virtual.label} />
        </Expander>
      ) : null}
      <Expander label={texts.derived_provenance ?? ''} open={provenanceOpen} onToggle={setProvenanceOpen}>
        <pre className="smg-pre">{save.provenance}</pre>
      </Expander>
      <TextInput
        label={texts.derived_name ?? ''}
        value={name}
        onChange={(value) => setTyped(value === fallback ? null : { base: fallback, value })}
        name={`${props.name}_name`}
      />
      <TextArea label={texts.derived_note ?? ''} value={note} onChange={setNote} height={80} name={`${props.name}_note`} />
      <div>
        <StButton kind="primary" busy={busy} disabled={done || props.stale} help={done ? saved?.help : texts.derived_help} onClick={submit} name={`${props.name}_save`}>
          {texts.derived_submit}
        </StButton>
      </div>
      {busy ? <Spinner text={texts.derived_spinner ?? ''} /> : null}
      {refused && refused.key === requestKey ? <Place kind="error">{refused.text}</Place> : null}
    </div>
  )
}
