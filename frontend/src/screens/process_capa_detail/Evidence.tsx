// Purpose: 산출 근거 패널 — 접힌 머리 한 줄(달 칸을 누르면 편다), 펼치면 ◀▶ 달 · 근거 카드(넓으면 한 줄에 넷) · 그 달 원인의 다음 화면 · 「경로별 인자」(펼칠 때 받는다).
// 카드 글 · 식은 서버가 지은 글 그대로다(결정 4).
import { DataTable } from '../../ui/DataTable.tsx'
import { useScreenValue } from '../../state/screenValues.ts'
import { useRouteFactors, type EvidenceMonth } from './api.ts'
import { Badge, Caption, ErrorMark, Expander, PageLink, TertiaryButton } from './Controls.tsx'
import { SCREEN } from './state.ts'

const ROUTES_LABEL = '경로별 인자 — 반영 UPEH·환산 UPEH·측정률과 공통 인자'

function RouteFactors(props: { search: string; month: number }) {
  const [open, setOpen] = useScreenValue(SCREEN, 'routes.open', false)
  const routes = useRouteFactors(props.search, props.month, open)
  const meta = routes.data?.meta
  return (
    <Expander label={ROUTES_LABEL} icon="table_rows" open={open} dataKey="process_detail_route_factors" onToggle={setOpen}>
      {routes.isPending ? <p className="pcd-caption">불러오는 중…</p> : null}
      {meta?.upeh ? <Caption icon="science" text={meta.upeh.text.replace(/^:material\/science:\s*/, '')} help={meta.upeh.help} /> : null}
      {meta?.mark ? <ErrorMark text={meta.mark} next={meta.next} /> : null}
      {meta?.empty ? <Caption text={meta.empty} /> : null}
      {routes.data?.table ? (
        <div className="pcd-routes">
          <DataTable screen={SCREEN} name={`routes.${props.month}`} table={routes.data.table} label={ROUTES_LABEL} />
        </div>
      ) : null}
      {meta?.common ? <Caption text={meta.common} /> : null}
      {meta?.excluded ? (
        <>
          <Caption text={meta.excluded.caption} />
          <DataTable screen={SCREEN} name={`excluded.${props.month}`} table={meta.excluded.table} />
        </>
      ) : null}
    </Expander>
  )
}

export function Evidence(props: {
  months: readonly number[]
  month: number
  data: EvidenceMonth
  search: string
  open: boolean
  setOpen: (open: boolean) => void
  onStep: (step: 1 | -1) => void
  shorteningHelp: string | null
  onGo: (href: string) => void
  onShortening: () => void
  onGap: () => void
}) {
  const { data } = props
  const next = data.next_screens
  return (
    <div className="pcd-evidence capa-stale-split" data-key="process_detail_evidence">
      <Expander label={data.heading} icon="calculate" open={props.open} dataKey="process_detail_evidence_box" onToggle={props.setOpen}>
        <div className="pcd-row pcd-row-right">
          <TertiaryButton label={data.previous} dataKey="process_detail_previous_month" onClick={() => props.onStep(-1)} />
          <TertiaryButton label={data.next} dataKey="process_detail_next_month" onClick={() => props.onStep(1)} />
        </div>
        <div className="pcd-cards" data-key="process_detail_evidence_cards">
          {data.cards.map((card) => (
            <div key={card.title} className="pcd-card" data-ref={card.reference || undefined}>
              <h5>{card.title}</h5>
              <div className="pcd-f">{card.formula}</div>
              {card.notes.map((note, index) => (
                <div key={index} className="pcd-m">
                  {note}
                </div>
              ))}
            </div>
          ))}
        </div>
        {next.owned || next.mismatch || next.schedule ? (
          <div className="pcd-row" data-key="process_detail_next_screens">
            <span className="pcd-caption pcd-inline">다음 화면</span>
            {next.owned ? (
              <>
                <Badge color="red" text="투자 검토 대상" />
                <PageLink label={next.owned} icon="calculate" href="/calculation_result" onGo={props.onGo} />
              </>
            ) : null}
            {next.mismatch ? (
              <TertiaryButton label={next.mismatch} icon="compare_arrows" dataKey="process_detail_evidence_open_gap" onClick={props.onGap} />
            ) : null}
            {next.schedule ? (
              <TertiaryButton
                label={next.schedule}
                icon="event_upcoming"
                help={props.shorteningHelp}
                dataKey="process_detail_evidence_open_shortening"
                onClick={props.onShortening}
              />
            ) : null}
          </div>
        ) : null}
        <RouteFactors search={props.search} month={props.month} />
      </Expander>
    </div>
  )
}
