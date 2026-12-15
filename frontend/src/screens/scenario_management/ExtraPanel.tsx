// Purpose: 「부대공정 얹기」 — 바탕 시나리오 · 리비전 · (섞인 바탕이면 바로 아래 거부와 그 공정 표 — UI-NTF-03) · 합친 결과 한 줄과 공정별 결과 표 · 저장 칸.
// 지금 scenario_extra_overlay._render 차례 그대로 — 활성 판이 없으면 아무것도 그리지 않는다(그때는 서버가 작업 목록에서 이 작업을 뺀다).
// 합치기는 몇 초가 걸려 그동안 받는 중 뼈대를 세운다. 저장 요청은 본 판 차례를 함께 보내 그 사이 판이 바뀌면 서버가 거절한다.
import { postJson } from '../../api/scenarioMgmt.ts'
import { useExtraPreview } from '../../api/scenarioDerive.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { Caption, Notice as Place } from '../../ui/stlike/stlike.tsx'
import { asTable, errorText, SCREEN } from './common.ts'
import { DeriveSaveForm, type SaveAnswer } from './DeriveSave.tsx'
import { SourceBoxes, useDeriveSource } from './DeriveSource.tsx'
import './derive.css'
import { LoadingLine } from '../../ui/kit/StateLine.tsx'

export function ExtraPanel(props: { texts: Record<string, string> }) {
  const { texts } = props
  const source = useDeriveSource('extra_source')
  const preview = useExtraPreview(source.revision)
  // 바탕을 바꾸면 앞 결과를 들고 있지 않는다(합치기 동안 받는 중 뼈대만).
  const data = preview.data && !preview.isPlaceholderData ? preview.data : undefined

  return (
    <div className="smg-derive" data-key="scenario_extra">
      <SourceBoxes source={source} texts={texts} textKey="extra" />
      {source.revision && preview.isError ? <Place kind="error">{errorText(preview.error)}</Place> : null}
      {source.revision && preview.isFetching && !data ? <LoadingLine label={texts.extra_spinner} /> : null}
      {source.revision && data && data.active !== null ? (
        <>
          {data.refusal ? (
            <>
              <Place kind="error">{data.refusal}</Place>
              {data.mixed ? <DataTable screen={SCREEN} name="extra_mixed" table={asTable(data.mixed)} label={data.refusal} /> : null}
            </>
          ) : null}
          {data.caption ? <Caption>{data.caption}</Caption> : null}
          {data.outcomes ? <DataTable screen={SCREEN} name="extra_outcomes" table={asTable(data.outcomes)} label={data.caption ?? ''} /> : null}
          {data.save ? (
            <DeriveSaveForm
              save={data.save}
              texts={texts}
              requestKey={`${source.revision}|extra-${data.active}`}
              name="scenario_extra"
              send={(name, note) =>
                postJson<SaveAnswer>('/scenario-mgmt/extra', { revision_id: source.revision, version: data.active, name, note })
              }
            />
          ) : null}
        </>
      ) : null}
    </div>
  )
}
