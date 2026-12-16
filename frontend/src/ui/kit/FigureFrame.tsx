// Purpose: 공용 그림 틀(규격 K4) — 화면이 그림을 부르는 창구 하나: 제목 줄(제목 · ⓘ · 곁글 · 범례 · 도구) + 그림(엔진 둘 — Plotly · Vega) + 그림이 없을 때 설 한 줄 + 그림 밑 한 줄, 좁은 창에서 줄지 않는 그림의 가로 굴림.
// 그림은 서버가 지은 것을 그리기만 한다(결정 4 — 겉 값은 서버 api/figure_look 한 표). 받는 중 · 빈 · 못 그림은 서버가 먼저 실은 자리(slot)가 있으면 그림 그릇이 같은
// 높이로 세우고(charts/SlotState), 다시 받는 동안 · 못 받은 동안은 앞 그림을 흐리게 남긴다(stale · problem — UI-PRF-03). 자리가 없는 그림은 `empty` 를 준다.
// 제목을 주지 않으면 상자 · 제목 줄 없이 그림만 선다 — 펼침 머리 · 결과 구획 제목(그림 ↔ 표가 함께 쓰는 제목)이 이미 말하는 자리다. `children` 을 주면 그림 대신 그것을
// 담는다(월 시트 틀 — MonthSheetFrame).
// look 은 옮기는 동안만 쓰는 옛 겉 이름이다 — 그 자리 지금 짜임 · 클래스를 그대로 그려 꼴 바뀜 0 으로 한 벌에 모으고, 겉 입힘(규격 ④)에서 'kit' 하나로
// 걷는다: cs = 제약 시뮬레이션 상자, plan = 생산 계획 환산 표 상자.
import type { ReactNode } from 'react'
import { PlotlyFigure, type PlotlyFigureProps } from '../../charts/PlotlyFigure.tsx'
import { VegaFigure, type VegaFigureProps } from '../../charts/VegaFigure.tsx'
import './figureFrame.css'

/** 겉 — kit = 규격 겉. 나머지는 옮기는 동안만 쓰는 옛 겉(규격 ④ 에서 걷는다). */
export type FigureLook = 'kit' | LegacyFigureLook
export type LegacyFigureLook = 'cs' | 'plan'

type Head = {
  /** 제목 — 주면 상자와 제목 줄이 선다. */
  title?: ReactNode
  /** 제목 곁 ⓘ(그 화면의 풍선 부품). */
  help?: ReactNode
  /** 제목 곁 작은 글(단위 · 기준). */
  note?: ReactNode
  /** 색 이름 범례 — 그림 안 범례를 쓰지 않는 그림만. */
  legend?: ReactNode
  /** 제목 줄 오른쪽 끝 도구(「내려받기 ▾」 — 공용 메뉴). */
  tools?: ReactNode
}
type Drawing = {
  /** 그림 이름(읽기 도구가 읽는다). */
  label?: string
  /** Plotly 그림 덩이(서버 api/figures). */
  figure?: PlotlyFigureProps['figure'] | undefined
  /** Altair 그림 덩이(서버 api/vega_charts). */
  vega?: VegaFigureProps['payload'] | undefined
  /** 그림이 없을 때 대신 설 한 줄(빈 글 · 못 받은 까닭) — 주지 않으면 그림 그릇이 그대로 서서 기다린다. null 이면 아무것도 서지 않는다. */
  empty?: ReactNode
  /** 그림 밑 한 줄 — 그림이 있을 때만. */
  caption?: ReactNode
  /** 이보다 좁은 칸에서는 그림을 줄이지 않고 가로로 민다(px). */
  minWidth?: number | undefined
  /** 그림 대신 담을 것(월 시트 틀). */
  children?: ReactNode
}
export type FigureFrameProps = Head &
  Drawing &
  Pick<PlotlyFigureProps, 'stale' | 'problem' | 'slot' | 'phase' | 'onPress' | 'onHover' | 'onUnhover' | 'className'> & { look?: FigureLook; name?: string | undefined }

/** 그림 하나(제목 줄 없이) — 엔진은 준 덩이가 정한다. */
function Plot(props: FigureFrameProps) {
  const { label = '', figure, vega, slot, phase, className } = props
  const shared = { label, slot, phase, ...(className ? { className } : {}) }
  if (vega !== undefined) return <VegaFigure payload={vega} {...shared} />
  const { onPress, onHover, onUnhover } = props
  return (
    <PlotlyFigure
      figure={figure ?? null}
      {...shared}
      stale={props.stale}
      problem={props.problem}
      {...(onPress ? { onPress } : {})}
      {...(onHover ? { onHover } : {})}
      {...(onUnhover ? { onUnhover } : {})}
    />
  )
}

function body(props: FigureFrameProps, look: FigureLook): ReactNode {
  if (props.children !== undefined) return props.children
  const drawn = Boolean(props.figure ?? props.vega)
  if (!drawn && props.empty !== undefined) return props.empty
  const plot = <Plot {...props} />
  return (
    <>
      {props.minWidth === undefined ? (
        plot
      ) : (
        <div className={look === 'cs' ? 'cs-chart-scroll' : 'kit-figure-scroll'}>
          <div style={{ minWidth: props.minWidth }}>{plot}</div>
        </div>
      )}
      {drawn ? props.caption : null}
    </>
  )
}

export function FigureFrame(props: FigureFrameProps) {
  const { title, help, note, legend, tools, name } = props
  const look = props.look ?? 'kit'
  if (title === undefined) return body(props, look)
  if (look === 'cs')
    return (
      <section className="cs-box" data-key={name}>
        <h3 className="cs-box-title">
          <strong>{title}</strong>
          {help}
        </h3>
        {body(props, look)}
      </section>
    )
  if (look === 'plan')
    return (
      <div className="capa-st-container capa-plan-table-box" data-key={name}>
        <div className="capa-plan-heading">
          <div className="capa-plan-heading-text">
            <h3 className="capa-plan-heading-title">{title}</h3>
            <span className="capa-st-caption">
              {note}
              {help}
            </span>
          </div>
          {tools}
        </div>
        {body(props, look)}
      </div>
    )
  return (
    <section className="kit-figure" data-key={name}>
      <div className="kit-figure-head">
        <h3 className="kit-figure-title">{title}</h3>
        {help}
        {note ? <span className="kit-figure-note">{note}</span> : null}
        {legend ? <span className="kit-figure-legend">{legend}</span> : null}
        {tools ? <span className="kit-figure-tools">{tools}</span> : null}
      </div>
      <div className="kit-figure-body">{body(props, look)}</div>
    </section>
  )
}
