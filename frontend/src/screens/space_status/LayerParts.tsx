// Purpose: Space 현황 색 기준 「필요 단축」 보기의 칸 — 지금 앱 components/space_shortening_view.py 와 같은 자리 · 같은 글(글은 서버가 짓는다).
// 카드의 현재 일정 기준 전환 · 「단축 없는 호기 흐리게」 · 기준 달 한 줄, 도면 위 못 칠함 자리 · 쉼 표지, FAB 아래 요약 한 줄 ·
// 「도면에 자리가 없는 추가 호기」 펼침, 층 아래 칸(머리 줄 · 「이 층 공정」 칩 · 누른 호기 상세 · 목록 둘 · 빈 글).
import { Icon } from '../../ui/Icon.tsx'
import { useScreenValue } from '../../state/screenValues.ts'
import type { FloorPanel, LayerStop, PickedView, ScreenLayer, TableData } from './api.ts'
import { Help, StButton, StCaption, StCheckbox, StExpander } from './widgets.tsx'

const SCREEN = 'space_status'

/** 두 칸 전환(지금 st.segmented_control · 라벨 숨김) — 같은 줄 끝 「?」 하나가 뜻이다. */
export function StSegmented(props: {
  label: string
  options: readonly string[]
  value: string
  help?: string | null | undefined
  onChange: (value: string) => void
  testId?: string | undefined
}) {
  return (
    <div className="capa-space-row capa-space-segmented-row">
      <fieldset className="st-segmented" aria-label={props.label} data-testid={props.testId}>
        <div className="st-segmented-options">
          {props.options.map((option) => (
            <button
              key={option}
              type="button"
              aria-pressed={props.value === option}
              onClick={() => {
                if (props.value !== option) props.onChange(option)
              }}
            >
              {option}
            </button>
          ))}
        </div>
      </fieldset>
      <Help text={props.help} />
    </div>
  )
}

/** 칩 고르기(지금 st.pills · 하나만) — 고른 칩을 다시 누르면 비운다. 글은 글자 그대로다(마크다운 아님). */
export function StPills(props: {
  label: string
  help?: string | null | undefined
  options: readonly { value: string; text: string }[]
  value: string | null
  onChange: (value: string | null) => void
  testId?: string | undefined
}) {
  return (
    <div className="st-pills" data-testid={props.testId}>
      <div className="st-widget-label">
        <span>{props.label}</span>
        <Help text={props.help} />
      </div>
      <fieldset className="st-pills-options" aria-label={props.label}>
        {props.options.map((option) => {
          const on = props.value === option.value
          return (
            <button
              key={option.value}
              type="button"
              aria-pressed={on}
              className="st-pill"
              data-selected={on || undefined}
              onClick={() => props.onChange(on ? null : option.value)}
            >
              {option.text}
            </button>
          )
        })}
      </fieldset>
    </div>
  )
}

function cell(value: unknown): string {
  if (value === null || value === undefined) return ''
  if (typeof value === 'number') return value.toLocaleString('en-US', { maximumFractionDigits: 4 })
  return String(value)
}

/** 표(지금 st.dataframe 꼴) — `onPick` 이 있으면 한 줄 고르기(누르면 그 줄 차례를 넘기고 고른 표지는 남기지 않는다). */
export function LayerTable(props: { table: TableData; label: string; onPick?: (index: number) => void; testId?: string }) {
  const { table } = props
  return (
    <div className="st-dataframe capa-space-layer-table" data-testid={props.testId} aria-label={props.label}>
      <table>
        <thead>
          <tr>
            {props.onPick ? <th className="st-df-select" aria-hidden="true" /> : null}
            {table.columns.map((column) => (
              <th key={column}>{column}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {table.rows.map((row, index) => (
            <tr
              key={index}
              tabIndex={props.onPick ? 0 : undefined}
              onClick={props.onPick ? () => props.onPick?.(index) : undefined}
              onKeyDown={
                props.onPick
                  ? (event) => {
                      if (event.key === 'Enter' || event.key === ' ') {
                        event.preventDefault()
                        props.onPick?.(index)
                      }
                    }
                  : undefined
              }
            >
              {props.onPick ? (
                <td className="st-df-select" aria-hidden="true">
                  <span className="st-df-select-box" />
                </td>
              ) : null}
              {row.map((value, at) => (
                <td key={at} data-kind={typeof value === 'number' ? 'number' : undefined}>
                  {cell(value)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

/** 카드 칸 — 현재 일정 기준 전환(필요 단축 일정과 같은 칸) · 흐리게 체크 · 기준 달 한 줄(그린 회차만). */
export function LayerCard(props: { layer: ScreenLayer; onBasis: (basis: string) => void; onDim: (dim: boolean) => void }) {
  const { card } = props.layer
  return (
    <div className="capa-space-stack" data-testid="capa-space-layer-card">
      <StSegmented
        label={card.switch.label}
        options={card.switch.options}
        value={card.switch.value}
        help={card.switch.help}
        onChange={props.onBasis}
        testId="capa-space-layer-basis"
      />
      <StCheckbox label={card.dim.label} checked={card.dim.value} onChange={props.onDim} testId="capa-space-layer-dim" />
      {card.line ? <StCaption icon={card.line.icon} text={card.line.text} help={card.line.help} testId="capa-space-layer-line" /> : null}
    </div>
  )
}

/** 못 칠함 자리 — 빈 상태는 회색 평문 한 줄, 그 밖은 「데이터 Error」 마크(글은 알림 · 「그 화면으로」 가 채울 화면). */
export function LayerStopMark(props: { stop: LayerStop }) {
  const { stop } = props
  if (stop.kind === 'info') return <StCaption text={stop.text} testId="capa-space-layer-empty" />
  return (
    <span className="capa-data-error-mark" data-code="EQ-10" data-key="capa-data-error-mark" data-testid="capa-space-layer-stop">
      <span className="capa-data-error-mark-icon" aria-hidden="true">
        !
      </span>
      {stop.text}
    </span>
  )
}

/** FAB 도면 아래 — 요약 한 줄(+ 풍선)과 「도면에 자리가 없는 추가 호기 n대」 펼침(처음 접힘). */
export function FabLayerSummary(props: { layer: ScreenLayer }) {
  const { summary, virtuals } = props.layer
  const [open, setOpen] = useScreenValue(SCREEN, 'layer.virtualsOpen', false)
  if (!summary) return null
  return (
    <div className="capa-space-layer-fab" data-testid="capa-space-layer-fab">
      <StCaption icon={summary.icon} text={summary.text} help={summary.help} testId="capa-space-layer-summary" />
      {virtuals ? (
        <StExpander label={virtuals.label} open={open} onToggle={setOpen} testId="capa-space-layer-virtuals">
          <LayerTable table={virtuals.table} label={virtuals.label} />
        </StExpander>
      ) : null}
    </div>
  )
}

function Picked(props: { picked: PickedView; onOpenBoard: (process: string, level: number) => void }) {
  const { picked } = props
  if (picked.none !== undefined) {
    return (
      <div className="capa-space-layer-picked" data-testid="capa-space-layer-picked">
        <p className="capa-space-layer-strong">{picked.name}</p>
        <p className="st-caption">
          <span>{picked.none}</span>
        </p>
      </div>
    )
  }
  return (
    <div className="capa-space-layer-picked" data-testid="capa-space-layer-picked">
      <p>
        <strong>{picked.name}</strong> · {(picked.facts ?? []).join(' · ')}
      </p>
      <h3 className="capa-space-layer-main">
        {picked.main}{' '}
        {picked.tag ? (
          <span className="capa-space-layer-tag" data-tone={picked.tag.tone}>
            {picked.tag.text}
          </span>
        ) : null}
      </h3>
      <p className="capa-space-layer-lines">
        {picked.qual ? (
          picked.qual.from ? (
            <span>
              Qual 일정 <del>{picked.qual.from}</del> → <strong>{picked.qual.to}</strong>
            </span>
          ) : (
            <span>
              현재 일정 없음(남는 호기) → 필요 <strong>{picked.qual.to}</strong>
            </span>
          )
        ) : null}
        {(picked.lines ?? []).map((line) => (
          <span key={line}>{line}</span>
        ))}
      </p>
      {picked.open ? (
        <StButton
          label={picked.open.label}
          icon="event_upcoming"
          help={picked.open.help}
          onClick={() => props.onOpenBoard(picked.open?.process ?? '', picked.open?.level ?? 1.1)}
          testId="capa-space-layer-open-board"
        />
      ) : null}
    </div>
  )
}

/** 층 칸 — 머리 줄 · 「이 층 공정」 칩 · 누른 호기 상세 · 「이 층에서 단축할 호기」(줄 고르기 = 그 호기 누름) · 자리 없는 호기. */
export function FloorLayerPanel(props: {
  panel: FloorPanel
  onChip: (value: string | null) => void
  onPick: (unit: string) => void
  onOpenBoard: (process: string, level: number) => void
}) {
  const { panel } = props
  return (
    <section className="capa-space-layer-panel" data-testid="capa-space-layer-panel" data-floor={panel.key}>
      <p className="capa-space-layer-head">
        <Icon name={panel.head.icon} />
        <strong>{panel.head.text}</strong>
        <Help text={panel.head.help} />
      </p>
      {panel.chips.options.length ? (
        <StPills
          label={panel.chips.label}
          help={panel.chips.help}
          options={panel.chips.options}
          value={panel.chips.value}
          onChange={props.onChip}
          testId="capa-space-layer-chips"
        />
      ) : null}
      {panel.picked ? <Picked picked={panel.picked} onOpenBoard={props.onOpenBoard} /> : null}
      {panel.empty ? <StCaption text={panel.empty} testId="capa-space-layer-none" /> : null}
      {panel.rows ? (
        <>
          <p className="capa-space-layer-strong">{panel.rows.title}</p>
          <LayerTable
            table={panel.rows.table}
            label={panel.rows.title}
            testId="capa-space-layer-rows"
            onPick={(index) => {
              const unit = panel.rows?.pick[index]
              if (unit) props.onPick(unit)
            }}
          />
        </>
      ) : null}
      {panel.loose ? (
        <>
          <p className="capa-space-layer-strong">
            {panel.loose.title} <Help text={panel.loose.help} />
          </p>
          <LayerTable table={panel.loose.table} label={panel.loose.title} testId="capa-space-layer-loose" />
        </>
      ) : null}
    </section>
  )
}

/** 쉼 표지(FAB 배치 편집 중 — 지금 `_render_layer_rest_caption`). */
export function RestNote(props: { note: { icon: string; text: string; help: string } }) {
  return <StCaption icon={props.note.icon} text={props.note.text} help={props.note.help} testId="capa-space-layer-rest" />
}
