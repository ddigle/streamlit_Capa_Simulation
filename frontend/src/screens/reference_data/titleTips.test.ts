// Purpose: 시험 — 지금 help= 풍선 자리(기준 정보 캡션 ⓘ 넷 · 가상 제품 팝업 빈 캡션 · DB 등록 「부대공정 판 n」 칩)가 브라우저 title 이 아니라 공용 풍선 부품이다.
import { describe, expect, it } from 'vitest'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const screens = here.slice(0, here.lastIndexOf('/reference_data/'))
const read = (path: string) => fs.readFileSync(`${screens}/${path}`, 'utf8')

describe('title 풍선 → 공용 풍선(지금 st.caption · st.badge 의 help=)', () => {
  it('기준 정보 캡션 넷(STEP 없음 · 측정률 빈 기간 · 거름 밖 편집 · 큰 표)은 캡션 끝 ⓘ 풍선', () => {
    const source = read('reference_data/index.tsx')
    expect(source).not.toMatch(/capa-caption-help" title=/)
    for (const text of ['stepsEmpty.help', 'props.ratioEmpty.help', 'texts.outsideHelp', 'texts.capHelp']) {
      expect(source).toContain(`<CaptionHelp text={${text === 'texts.outsideHelp' ? 'fill(texts.outsideHelp, { n: outside })' : text}} />`)
    }
  })

  it('가상 제품 팝업의 빈 캡션은 ⓘ 풍선', () => {
    const source = read('load_conversion/dialogs.tsx')
    expect(source).not.toContain('title={texts.virtualEmptyHelp}')
    expect(source).toContain('<Help text={texts.virtualEmptyHelp} />')
  })

  it('DB 등록 「부대공정 판 n」 칩은 칩 자체에 마크다운 풍선', () => {
    const source = read('scenario_management/RegisterTab.tsx')
    expect(source).not.toContain('title={props.chip.help}')
    expect(source).toContain('<Tipped text={props.chip.help} markdown className="smg-chip-tip">')
  })
})
