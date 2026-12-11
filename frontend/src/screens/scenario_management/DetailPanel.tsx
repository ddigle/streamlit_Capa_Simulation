// Purpose: 「상세」 칸 — 리비전 표(r · 리비전명 · 상태) 아래 제목 · 원천 코드 · 최근 수정과 고른 줄의 값 줄(메모 · 저장일 · 부모 — 지금 list.js revisions 마운트 차례.
// 표가 맨 위라 왼쪽 시나리오 표 머리와 윗선이 같다) · 「선택한 리비전 불러오기」 · 「공식으로 지정…」(관리자부터) · 결과 칸 · 「보관…」 → 보관 칸(확인 체크 · 「보관 실행」,
// 최신 공식이면 잠금 · 까닭 풍선). 쓰는 차례로 짠다 — 불러오기가 먼저, 보관은 아래(UI-LAY-06).
import { useQueryClient } from '@tanstack/react-query'
import { Fragment, useEffect, useRef, useState } from 'react'
import { postJson, type ListDraft, type Notice, type RevisionsBlock, type ScenarioView } from '../../api/scenarioMgmt.ts'
import type { Cell } from '../../api/types.ts'
import { Caption, Checkbox, Notice as Place, StButton } from '../../ui/stlike/stlike.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { needsDiscard, useScenarioEdits } from '../../api/scenarioEdits.ts'
import { useApp } from '../../state/app.ts'
import { announce, DISCARD_REFUSAL, errorText, loadRevision, splitIcon } from './common.ts'
import { ListGrid } from './ListGrid.tsx'
import { rowsOf } from './ListManagement.tsx'
import { OfficialDialog } from './OfficialDialog.tsx'

export function DetailPanel(props: {
  view: ScenarioView
  revisions: RevisionsBlock | undefined
  draft: ListDraft
  setDraft: (draft: ListDraft) => void
  canEdit: boolean
  officialLock: { scenario_id: string; help: string } | null
  onRename: (id: string, text: string, shown: string) => void
  refresh: () => void
}) {
  const { view, revisions, draft, setDraft } = props
  const texts = view.ui.texts
  const queryClient = useQueryClient()
  const [failure, setFailure] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [official, setOfficial] = useState<{ scenario: string; revision: string } | null>(null)
  // 불러오는 입구 둘(이 칸 · 사이드바 시나리오 팝업)의 확인을 맞춘다 — 미저장 편집이 있으면 버린다는 체크를 받는다.
  const loadedRevision = useApp((state) => state.revision)
  const edits = useScenarioEdits(loadedRevision, true)
  const gated = needsDiscard(edits.data)
  const [discard, setDiscard] = useState(false)
  const [archiveOpen, setArchiveOpen] = useState(false)
  const [archiveConfirm, setArchiveConfirm] = useState(false)
  const [archiveFailure, setArchiveFailure] = useState<string | null>(null)
  // 이 칸이 보이는 동안 참 — 보내는 중인 칸 고침을 기다리다 화면을 옮기면(<Activity hidden>) 그 불러오기를 그만둔다(loadRevision wanted).
  const present = useRef(true)
  useEffect(() => {
    present.current = true
    return () => {
      present.current = false
    }
  }, [])
  if (!revisions) return null
  const picked = revisions.picked
  const rows = rowsOf(revisions)
  const pickedIndex = picked ? revisions.ids.indexOf(picked) : -1
  const pickedRow = pickedIndex >= 0 ? rows[pickedIndex] : undefined
  const owner = revisions.owner
  const locked = props.officialLock?.scenario_id === owner

  const load = async () => {
    if (!picked) return
    if (gated && !discard) {
      setFailure(DISCARD_REFUSAL)
      return
    }
    setBusy(true)
    setFailure(null)
    const failed = await loadRevision(queryClient, owner, picked, gated, () => present.current)
    setBusy(false)
    if (failed) setFailure(failed)
    else if (present.current) setDraft({ ...draft, picked: null })
  }

  const archive = async () => {
    setArchiveFailure(null)
    try {
      const done = await postJson<{ notices: Notice[] }>('/scenario-mgmt/archive', { scenario_id: owner, confirmed: archiveConfirm })
      announce(done.notices)
      setArchiveOpen(false)
      setArchiveConfirm(false)
      setDraft({ ...draft, opened: null, picked: null })
      props.refresh()
    } catch (error) {
      setArchiveFailure(errorText(error))
    }
  }

  return (
    <div className="smg-detail" data-key="scenario_detail">
      {revisions.ids.length ? (
        <>
          <ListGrid
            label="리비전"
            name="scenario_list_revisions"
            columns={[
              { key: 'no', head: 'r', width: '44px' },
              { key: 'name', head: '리비전명', editable: true, tip: true },
              { key: 'status', head: '상태', width: '40%', tip: true },
            ]}
            rows={rows}
            ids={revisions.ids}
            marks={revisions.marks}
            selected={picked}
            readonly={!props.canEdit}
            onSelect={(id) => setDraft({ ...draft, opened: owner, picked: id })}
            onRename={props.onRename}
          />
          <RevisionHead title={revisions.title} sub={revisions.sub} picked={pickedRow} />
          {gated && edits.data ? (
            <Checkbox label={edits.data.texts.discard} checked={discard} onChange={setDiscard} name="scenario_discard_unsaved_changes" />
          ) : null}
          <div className="smg-actions">
            <StButton
              kind="primary"
              icon="download"
              disabled={!picked || (gated && !discard)}
              busy={busy}
              help={!picked ? texts.revision_pick_help : gated && !discard ? (edits.data?.texts.discard_lock ?? null) : null}
              name="scenario_card_load"
              onClick={load}
            >
              {texts.load}
            </StButton>
            {view.ui.can.official ? (
              <StButton
                icon="verified"
                disabled={!picked}
                help={picked ? null : texts.revision_pick_help}
                name="scenario_list_action_official"
                onClick={() => picked && setOfficial({ scenario: owner, revision: picked })}
              >
                {texts.official}
              </StButton>
            ) : null}
          </div>
          {failure ? <Place kind="error">{failure}</Place> : null}
        </>
      ) : (
        <>
          <RevisionHead title={revisions.title} sub={revisions.sub} picked={undefined} />
          <Caption>{texts.no_revisions}</Caption>
        </>
      )}
      {view.ui.can.archive ? (
        <>
          <div>
            <StButton kind="tertiary" icon="archive" name="scenario_list_action_archive" onClick={() => setArchiveOpen(!archiveOpen)}>
              {texts.archive}
            </StButton>
          </div>
          {archiveOpen ? (
            <div className="smg-archive-box" data-key="scenario_archive_box">
              {locked ? (
                <>
                  <Caption className="smg-icon-line">
                    <Icon name={splitIcon(texts.archive_locked ?? '').icon} />
                    {splitIcon(texts.archive_locked ?? '').label}
                  </Caption>
                  <StButton kind="primary" icon="archive" disabled stretch help={props.officialLock?.help}>
                    {texts.archive_run}
                  </StButton>
                </>
              ) : (
                <>
                  <Checkbox label={revisions.archive_confirm} checked={archiveConfirm} onChange={setArchiveConfirm} />
                  <StButton
                    kind="primary"
                    icon="archive"
                    disabled={!archiveConfirm}
                    stretch
                    help={archiveConfirm ? texts.archive_effect_help : texts.archive_lock_help}
                    onClick={archive}
                  >
                    {texts.archive_run}
                  </StButton>
                </>
              )}
              {archiveFailure ? <Place kind="error">{archiveFailure}</Place> : null}
            </div>
          ) : null}
        </>
      ) : null}
      <OfficialDialog target={official} texts={texts} onClose={() => setOfficial(null)} onDone={props.refresh} />
    </div>
  )
}

/** 리비전 표 아래 제목 · 원천 코드 · 최근 수정 · 고른 리비전의 값 줄(지금 list.js `paintRevisionHead` — 메모 · 저장일 · 부모,
 *  고른 줄이 없으면 값 칸은 비고 고른 줄의 빈 값은 「없음」. 메모는 세 줄까지 보이고 전부는 풍선). */
function RevisionHead(props: { title: string; sub: string; picked: Record<string, Cell | undefined> | undefined }) {
  const { picked } = props
  const values: [string, string | undefined][] = [
    ['메모', picked?.memo?.text],
    ['저장일', picked?.created?.text],
    ['부모', picked?.parent?.text],
  ]
  return (
    // 글자 언어 ko — 지금 리비전 머리(sgl-title · sgl-sub · 값 줄)는 시나리오 목록 표 부품 안(뿌리 lang="ko")이다(문서는 en).
    <div className="smg-rev-head" lang="ko" data-key="scenario_revision_head">
      <h4 className="smg-rev-title">{props.title}</h4>
      <p className="smg-rev-sub">{props.sub}</p>
      <dl className="smg-rev-values">
        {values.map(([label, value]) => (
          <Fragment key={label}>
            <dt>{label}</dt>
            <dd data-memo={label === '메모' && value ? true : undefined} title={label === '메모' && value ? value : undefined}>
              {value || (picked ? '없음' : '')}
            </dd>
          </Fragment>
        ))}
      </dl>
    </div>
  )
}
