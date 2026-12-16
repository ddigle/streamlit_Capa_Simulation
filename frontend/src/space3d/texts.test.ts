// Purpose: 시험 — 3D 보기 풍선 글이 좁은 창(폭 360)에서도 풍선 높이 끝 안에 드는 길이인지 본다.
import { describe, expect, it } from 'vitest'
import { SPACE3D_TEXT } from './texts.ts'

// 풍선(tip.css)은 1rem 14px 에서 글 12.25px · 줄 1.6 · 문단 틈 12.25px · 안쪽 5.25/10.5px · 높이 끝 262.5px, 좁은 창 폭은 창 - 28px 이다. 풍선은 마우스를 받지
// 않아 굴려 볼 수 없으므로 넘친 줄은 읽을 길이 없다. 한글 0.86em · 그 밖 0.45em 어림은 Chrome 이 폭 360 · 390 에서 그린 줄 수와 맞다.
const FONT = 12.25
const LINE = FONT * 1.6
const MAX_HEIGHT = 262.5

function lines(paragraph: string, width: number): number {
  const shown = paragraph.replace(/[*`]/g, '')
  const em = [...shown].reduce((sum, char) => sum + (/[가-힣]/.test(char) ? 0.86 : 0.45), 0)
  return Math.ceil((em * FONT) / width)
}

function tipHeight(text: string, windowWidth: number): number {
  const paragraphs = text.split('\n\n')
  const rows = paragraphs.reduce((sum, paragraph) => sum + lines(paragraph, windowWidth - 28 - 21), 0)
  return 10.5 + rows * LINE + (paragraphs.length - 1) * FONT
}

describe('3D 보기 풍선 글', () => {
  it.each([390, 360])('폭 %i 창에서 풍선 높이 끝을 넘지 않는다(굴려 볼 수 없는 풍선 — 기준일 줄이 붙은 것까지)', (width) => {
    expect(tipHeight(`${SPACE3D_TEXT.help}\n\n${SPACE3D_TEXT.helpDay}`, width)).toBeLessThanOrEqual(MAX_HEIGHT)
  })

  it('좁은 창에서 걷는 작은 지도를 누르라고 하지 않고, 「지도」 를 여닫는 길은 말한다', () => {
    expect(SPACE3D_TEXT.help).not.toContain(SPACE3D_TEXT.minimap)
    expect(SPACE3D_TEXT.help).toContain(`**지도** — \`${SPACE3D_TEXT.map}\` · \`M\``)
  })
})
