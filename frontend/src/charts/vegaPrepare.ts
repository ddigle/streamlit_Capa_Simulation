// Purpose: Altair 그림 명세의 브라우저 쪽 손질 — Streamlit 1.63 ArrowVegaLiteChart(useVegaElementPreprocessor)가 vega-embed 에 넘기기 전에 하는 일 그대로.
// 0 이하 폭 · 높이 지우기 → 테마 설정을 명세 설정 밑에 깔기(배열은 통째로 바꿈) → 제목 길이 한도 → 폭 맞춤이면 폭을
// 그림 칸 폭으로(세로로 쌓은 단순 그림은 칸마다) → 아래 여백이 없으면 20. 이름 붙은 색(Streamlit 색 이름)을 테마 색으로 바꾸는
// 일은 하지 않는다 — 서버 그림은 색을 값으로 싣는다.
import type { VegaPayload, VegaSpec } from './vegaTypes.ts'

type Plain = Record<string, unknown>

function isPlain(value: unknown): value is Plain {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

/** lodash mergeWith({}, base, over, 배열은 over 그대로) 와 같은 깊은 합침 — over 가 이긴다. */
export function mergeConfig(base: unknown, over: unknown): Plain {
  const out: Plain = {}
  for (const source of [base, over]) {
    if (!isPlain(source)) continue
    for (const [key, value] of Object.entries(source)) {
      if (value === undefined) continue
      const held = out[key]
      out[key] = isPlain(value) && isPlain(held) ? mergeConfig(held, value) : isPlain(value) ? mergeConfig({}, value) : value
    }
  }
  return out
}

const NESTED = ['hconcat', 'vconcat', 'concat', 'facet', 'repeat'] as const

/** 그릴 명세 — `width` 는 그림 칸 폭(0 이면 아직 모름 — 폭을 넣지 않는다). */
export function prepareVegaSpec(payload: VegaPayload, width: number): VegaSpec {
  const spec = JSON.parse(JSON.stringify(payload.spec)) as VegaSpec
  if (typeof spec.height === 'number' && spec.height <= 0) delete spec.height
  if (typeof spec.width === 'number' && spec.width <= 0) delete spec.width
  spec.config = mergeConfig(payload.config, spec.config)
  if (spec.title) {
    const title: Plain = typeof spec.title === 'string' ? { text: spec.title } : (spec.title as Plain)
    title.limit ??= Math.max(width - 40, 0)
    spec.title = title
  }
  if (width > 0) {
    spec.width = width
    if (Array.isArray(spec.vconcat)) {
      for (const child of spec.vconcat) {
        if (isPlain(child) && !NESTED.some((key) => key in child)) child.width = width
      }
    }
  }
  spec.padding ??= {}
  if (isPlain(spec.padding) && (spec.padding.bottom === undefined || spec.padding.bottom === null)) {
    spec.padding.bottom = payload.chart.padding_bottom
  }
  if (spec.datasets) throw new Error('자료는 명세 밖(datasets)으로 온다')
  return spec
}

/** 그림 상자가 그리기 전에 잡아 둘 높이 — 명세 높이(autosize fit · padding 이라 그린 그림 전체 높이와 같다). */
export function vegaHeight(payload: VegaPayload | null): number | undefined {
  const height = payload?.spec.height
  return typeof height === 'number' && height > 0 ? height : undefined
}
