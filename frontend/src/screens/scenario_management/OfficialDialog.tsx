// Purpose: 「공식버전 지정」 팝업(medium) — 지금 공식 → 새 공식 나란히 · 같은 리비전 표지 · 가상 제품 경고 + 확인 체크 · 폼 (공식버전명 · 메모 · 지정 단추).
// 팝업이 연 순간 받은 「지금 공식」 번호를 지정의 대조 값으로 보낸다(남의 지정을
// 덮지 않는다). 지정은 서버가 전체 기간 계산 판정을 먼저 한다 — 계산이 안 되면 쓰지 않고 그 글을 팝업 안 거부로 낸다.
import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { postJson, useOfficialPreview, type Notice, type OfficialView } from '../../api/scenarioMgmt.ts'
import { Icon } from '../../ui/Icon.tsx'
import { Dialog } from '../../ui/kit/Dialog.tsx'
import { LoadingLine } from '../../ui/kit/StateLine.tsx'
import { Caption, Checkbox, Notice as Place, Spinner, StButton, TextArea, TextInput } from '../../ui/stlike/stlike.tsx'
import { announce, errorText, splitIcon } from './common.ts'

export function OfficialDialog(props: {
  target: { scenario: string; revision: string } | null
  texts: Record<string, string>
  onClose: () => void
  onDone: () => void
}) {
  const { target, texts } = props
  const preview = useOfficialPreview(target)
  const data = preview.data
  if (!target) return null
  return (
    <Dialog look="stl" size="md" title={texts.official_title ?? '공식버전 지정'} open onClose={props.onClose} name="scenario_official_dialog">
      {preview.isError ? <Place kind="error">{errorText(preview.error)}</Place> : null}
      {data ? (
        // 팝업이 다시 읽은 대상(지금 공식 번호가 바뀌면 새 대상)마다 폼을 새로 세운다 — 입력 칸은 그 대상의 기본값에서 선다.
        <OfficialForm
          key={`${data.revision_id}:${data.expected_latest_release_no}`}
          data={data}
          texts={texts}
          onDone={props.onDone}
          onClose={props.onClose}
          onRefused={() => void preview.refetch()}
        />
      ) : preview.isPending ? (
        <LoadingLine />
      ) : null}
    </Dialog>
  )
}

function OfficialForm(props: {
  data: OfficialView
  texts: Record<string, string>
  onDone: () => void
  onClose: () => void
  onRefused: () => void
}) {
  const { data, texts } = props
  const queryClient = useQueryClient()
  const [name, setName] = useState(data.default_name)
  const [note, setNote] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const [refused, setRefused] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const needsConfirm = Boolean(data.virtual_warning)
  const ready = !needsConfirm || confirmed
  const same = splitIcon(texts.same_as_official ?? '')

  const submit = async () => {
    if (!ready) return
    setBusy(true)
    setRefused(null)
    try {
      const done = await postJson<{ release_no: number; notices: Notice[] }>('/scenario-mgmt/official', {
        scenario_id: data.scenario_id,
        revision_id: data.revision_id,
        release_name: name,
        note,
        confirmed,
        expected_latest_release_no: data.expected_latest_release_no,
      })
      announce(done.notices)
      await queryClient.invalidateQueries({ queryKey: ['shell'] })
      props.onDone()
      props.onClose()
    } catch (error) {
      setRefused(errorText(error, '지정하지 못했습니다.'))
      setBusy(false)
      props.onRefused()
    }
  }

  return (
    <>
      <div className="smg-official-pair">
        <div>
          <Caption>{texts.official_now}</Caption>
          {data.current ? (
            <p className="smg-official-line">
              <strong>{data.current.head}</strong> · {data.current.line}
              <br />
              {data.current.name}
            </p>
          ) : (
            <p className="smg-official-line">{texts.official_none}</p>
          )}
        </div>
        <div>
          <Caption>{texts.official_next}</Caption>
          <p className="smg-official-line">
            <strong>{data.next.head}</strong> · {data.next.line}
          </p>
        </div>
      </div>
      {data.same ? (
        <Caption className="smg-icon-line">
          <Icon name={same.icon} />
          {same.label}
        </Caption>
      ) : null}
      {data.virtual_warning ? (
        <>
          <Place kind="warning">{data.virtual_warning}</Place>
          <Checkbox label={texts.official_confirm ?? ''} checked={confirmed} onChange={setConfirmed} />
        </>
      ) : null}
      <div className="smg-form" data-key="scenario_official_form">
        <TextInput label={texts.official_name ?? ''} value={name} onChange={setName} name="scenario_official_release_name" />
        <TextArea label={texts.official_note ?? ''} value={note} onChange={setNote} height={80} name="scenario_official_release_note" />
        <StButton
          kind="primary"
          icon="publish"
          stretch
          disabled={!ready}
          busy={busy}
          help={!ready ? texts.official_confirm_help : data.same ? texts.same_as_official_help : null}
          onClick={submit}
        >
          {texts.official_submit}
        </StButton>
      </div>
      {busy ? <Spinner text={texts.official_spinner ?? ''} /> : null}
      {refused ? <Place kind="error">{refused}</Place> : null}
    </>
  )
}
