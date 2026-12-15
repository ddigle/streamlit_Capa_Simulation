// Purpose: 붙는 머리 줄 색 — 그림 머리 위에 다시 세운 줄(HOME · 생산 계획 환산 · 공정 Capa 상세)이 서버가 그림 머리에 굽는 바탕 · 글 · 선 값을 그대로 입게 CSS 이름 넷으로 싣는다.
import { useMemo, type CSSProperties } from 'react'
import { TOKENS } from '../tokens/gen/tokens.ts'
import { useDocumentTheme } from './theme.ts'
import type { Theme } from './types.ts'

/** 그림을 구운 테마의 파이썬 팔레트 값 — 바탕 HEADER_BACKGROUND · 글 TEXT · 바깥 선 BORDER_STRONG · 칸 사이 선 BORDER(그림 머리 줄과 같은
 *  이름). 겉 층(iX — styles/skin-ix.css)이 잇는 표 머리 · 글 · 선 이름은 HTML 표 몫이라 그림 머리와 다른 값이 되므로, 붙는 머리 줄은 이
 *  넷(--capa-figure-head-*)을 읽는다 — 판을 굴려 줄이 붙는 순간 바탕 · 글 · 선이 바뀌지 않는다(보드 NB-FIT-PCD 곁글 결함). */
export function figureHeadStyle(theme: Theme): CSSProperties {
  const palette = TOKENS.palettes[theme]
  return {
    '--capa-figure-head-bg': palette.HEADER_BACKGROUND,
    '--capa-figure-head-ink': palette.TEXT,
    '--capa-figure-head-line': palette.BORDER_STRONG,
    '--capa-figure-head-grid': palette.BORDER,
  } as CSSProperties
}

/** 지금 그림 테마(<html data-theme> — 그림을 다시 받는 열쇠와 같은 값)의 붙는 머리 줄 색. */
export function useFigureHeadStyle(): CSSProperties {
  const theme = useDocumentTheme()
  return useMemo(() => figureHeadStyle(theme), [theme])
}
