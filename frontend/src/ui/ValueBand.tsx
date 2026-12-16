// Purpose: 공용 한 줄 값 띠 — 작업 면 위 지표를 「이름 · 값」 한 줄로 세우고 내역(회색 줄 · 비교 · 설명)은 ⓘ 풍선으로, 그 화면 작업 단추는 띠 오른쪽 끝에 둔다(D3-Q5 줄 1 다 · 줄 2 · UI-LAY-13 · UI-TXT-04 · UI-LAY-11).
// 글 · 값 · 판정 낱말은 모두 서버 덩이 그대로이고(결정 4) 띠는 줄을 세우기만 한다 — ⓘ 글은 받은 글을 줄로 이을 뿐 새 낱말을 짓지 않는다.
// 판정은 색 띠만이 아니라 낱말(「■ 부족」)로도 선다(UI-ACC-03). 창이 좁으면 칸이 다음 줄로 내려앉고 잘리지 않는다(UI-ACC-02).
import type { ReactNode } from 'react'
import { Chip } from './kit/Chip.tsx'
import { Help } from './Tip.tsx'
import './valueBand.css'

export type BandVerdict = { text: string; tone: string }

export type BandItem = {
  label: string
  value: string
  /** 칸 왼쪽 색 띠 — critical(부족 색) · attention(경고 색) · 그 밖은 띠 없음. */
  tone?: string | null | undefined
  /** 값 곁 판정 낱말(서버 판정 — 색 + 「■ 낱말」). */
  verdict?: BandVerdict | null | undefined
  /** 값 곁 작은 알약(그 값이 걸린 달 등 짧은 값). */
  chip?: string | null | undefined
  /** ⓘ 풍선 글(마크다운) — 비면 ⓘ 없음. */
  help?: string | null | undefined
}

/** 받은 글 조각을 ⓘ 풍선 한 덩이로 — 빈 조각은 건너뛰고 단락으로 잇는다. */
export function bandHelp(parts: readonly (string | null | undefined)[]): string | null {
  const kept = parts.map((part) => part?.trim() ?? '').filter(Boolean)
  return kept.length ? kept.join('\n\n') : null
}

export function ValueBand(props: {
  items: readonly BandItem[]
  /** 띠 접근성 이름(그 화면 요약 이름). */
  label: string
  dataKey: string
  /** 띠 오른쪽 끝 작업 단추(내려받기 ▾ · 기준선 저장 ▾ …). */
  actions?: ReactNode
  className?: string | undefined
  /** 다시 읽는 동안 값 칸만 흐림(ui/stale.ts 표지) — 띠 자체를 진하게 두는 화면(작업 단추는 계산 앞에 다시 그림)이 준다. */
  stale?: 'true' | undefined
}) {
  return (
    <section className={props.className ? `capa-band ${props.className}` : 'capa-band'} aria-label={props.label} data-key={props.dataKey}>
      {props.items.length ? (
        <dl className="capa-band-items" data-stale={props.stale}>
          {props.items.map((item) => (
            <div key={item.label} className="capa-band-item" data-tone={item.tone ?? undefined}>
              <dt className="capa-band-label">{item.label}</dt>
              <dd className="capa-band-value">
                <span className="capa-band-number">{item.value}</span>
                {item.verdict ? (
                  <span className="capa-band-verdict" data-verdict={item.verdict.tone}>
                    <span className="capa-band-verdict-mark" aria-hidden="true">
                      ■
                    </span>
                    {item.verdict.text}
                  </span>
                ) : null}
                {item.chip ? <Chip look="band" text={item.chip} /> : null}
                <Help text={item.help} label={`${item.label} 내역`} />
              </dd>
            </div>
          ))}
        </dl>
      ) : null}
      {props.actions ? <div className="capa-band-actions">{props.actions}</div> : null}
    </section>
  )
}
