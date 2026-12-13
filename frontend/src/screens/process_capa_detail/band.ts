// Purpose: 공정 Capa 상세 지표 넷 → 한 줄 값 띠 칸(D3-Q5 줄 1 다) — 이름 · 값 · tone · 판정 낱말은 그대로, 최저 확보율 칸(비교 셋을 실은 칸)의 회색 줄(그 달)은 알약, 그 밖 회색 줄 · 비교 셋 · 설명은 ⓘ 풍선 글.
// 글은 모두 서버 덩이 그대로이고(결정 4) 여기서는 받은 조각을 줄로 이을 뿐이다. 옅은 꺾은선은 띠에 두지 않는다(값 띠 — 이름 · 값만).
import { bandHelp, type BandItem } from '../../ui/ValueBand.tsx'
import type { KpiItem } from './api.ts'

export function kpiBandItem(item: KpiItem): BandItem {
  const compare = item.compare ?? []
  const rate = compare.length > 0
  const lines = compare.map((line) => `- ${line.label} ${line.mark ? `${line.mark} ` : ''}${line.value}`).join('\n')
  return {
    label: item.label,
    value: item.value,
    tone: item.tone,
    verdict: item.verdict ?? null,
    chip: rate ? item.note : null,
    help: bandHelp([rate ? null : item.note, lines, item.help]),
  }
}
