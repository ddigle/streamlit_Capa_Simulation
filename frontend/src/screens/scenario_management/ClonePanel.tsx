// Purpose: 「복제」 — 올라와 있는 리비전(서버 편집본이 서면 그 번호)을 새 시나리오로.
// 폼: 시나리오명 · 원천 시뮬레이션 코드 ·
// 원천 시뮬레이션명(빈 칸으로 선다 — 까닭 풍선) · 초기 리비전명 · 메모 · 「신규 시나리오 저장」. 빈 필수 칸은 서버가 한 번에
// 알리고, 계산 검사(리비전 저장과 같은 판정)를 지난 뒤 저장한다. 저장하면 새 시나리오의 초기 리비전을 불러온다.
import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { postJson, type Notice } from '../../api/scenarioMgmt.ts'
import { appStore, useApp } from '../../state/app.ts'
import { Notice as Place, Spinner, StButton, TextArea, TextInput } from '../../ui/stlike/stlike.tsx'
import { announce, errorText } from './common.ts'

type Fields = { scenario_name: string; source_code: string; source_name: string; revision_name: string; note: string }

export function ClonePanel(props: { texts: Record<string, string> & { clone_fields: Record<string, string> } }) {
  const { texts } = props
  const queryClient = useQueryClient()
  const revision = useApp((state) => state.revision)
  const period = useApp((state) => state.period)
  const blank: Fields = { scenario_name: '', source_code: '', source_name: '', revision_name: texts.clone_revision_default ?? '', note: '' }
  const [fields, setFields] = useState<Fields>(blank)
  const [busy, setBusy] = useState(false)
  const [refused, setRefused] = useState<string | null>(null)
  const set = (name: keyof Fields) => (value: string) => setFields({ ...fields, [name]: value })

  const submit = async () => {
    setBusy(true)
    setRefused(null)
    try {
      const done = await postJson<{ scenario_id: string; revision_id: string; period: [number, number]; notices: Notice[] }>(
        '/scenario-mgmt/clone',
        fields,
        { revision, period },
      )
      announce(done.notices)
      // 새 시나리오가 된다 — 시나리오를 바꾸는 길처럼 그 초기 리비전을 불러온다(빈 폼으로 다시 선다).
      appStore.getState().activate(done.revision_id, done.period)
      setFields(blank)
      await queryClient.invalidateQueries({ queryKey: ['scenario_management'] })
    } catch (error) {
      setRefused(errorText(error, '저장하지 못했습니다.'))
    } finally {
      setBusy(false)
    }
  }

  const labels = texts.clone_fields
  return (
    <div className="smg-form smg-clone" data-key="scenario_create_form">
      <TextInput label={labels.name ?? ''} value={fields.scenario_name} onChange={set('scenario_name')} name="scenario_create_name" />
      <TextInput label={labels.source_code ?? ''} value={fields.source_code} onChange={set('source_code')} help={texts.clone_source_help} name="scenario_create_source_code" />
      <TextInput label={labels.source_name ?? ''} value={fields.source_name} onChange={set('source_name')} help={texts.clone_source_help} name="scenario_create_source_name" />
      <TextInput label={labels.revision_name ?? ''} value={fields.revision_name} onChange={set('revision_name')} name="scenario_create_revision_name" />
      <TextArea label={labels.note ?? ''} value={fields.note} onChange={set('note')} height={100} name="scenario_create_note" />
      <StButton kind="primary" icon="save" stretch busy={busy} onClick={submit}>
        {texts.clone_submit}
      </StButton>
      {busy ? <Spinner text={texts.clone_spinner ?? ''} /> : null}
      {refused ? <Place kind="error">{refused}</Place> : null}
    </div>
  )
}
