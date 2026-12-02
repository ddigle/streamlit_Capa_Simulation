// Purpose: 머리 띠 두 줄 — 설비 시나리오를 읽는 화면(가용설비 현황 · 필요 단축 일정 · 공정 Capa 상세 · 제약 시뮬레이션 · Space 현황)은 아래 줄 끝에 설비 시나리오 꼬리를 붙인다(지금 render_app_header 「{아래 줄} · {꼬리}」 — 꼬리 글은 서버가 짓는다).
export type HeaderLines = { top: string; bottom: string }

export function headerLines(lines: HeaderLines | undefined, equipment: string | null | undefined): HeaderLines | undefined {
  if (!lines || !equipment) return lines
  return { top: lines.top, bottom: lines.bottom ? `${lines.bottom} · ${equipment}` : equipment }
}
