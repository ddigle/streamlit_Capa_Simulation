// Purpose: 설비 시나리오 「견주기」 창구 부르기(서버 api/equipment_scenario_compare.py) — 두 리비전의 표 셋 · 요약 · 표지와 엑셀 주소.
// 글(표 머리 · 요약 · 빈 결과 · 풍선)과 견줄 쪽 기본은 서버가 정한다(결정 4).
import { useQuery } from '@tanstack/react-query'
import { ApiError, getBlob, getJson } from './client.ts'
import { equipmentPair, sourceQuery, type Source } from './scenarioMgmt.ts'
import type { TableBlock } from './types.ts'

export type RevisionPair = { scenario: string; revision: string | null }

export type EquipmentCompare = {
  /** 기준 리비전 이름표(「운영 일정 r12 · 공식 v7」). */
  base: string
  /** 견줄 다른 리비전이 하나도 없을 때의 한 줄 — 있으면 아래 값이 모두 없다. */
  empty: string | null
  texts: { base: string; scenario: string; revision: string; file: string }
  scenarios?: { id: string; name: string }[]
  revisions?: { id: string; label: string }[]
  picked?: { scenario: string; revision: string }
  /** 두 리비전이 지금 공통 대장과 합쳐지지 않는 까닭 — 있으면 표가 없다. */
  error?: string
  summary?: string
  marks?: { text: string; help: string }[]
  tables?: { key: string; label: string; empty: string; table: TableBlock }[]
  /** 엑셀 파일 이름 — 내려받기 등급 밖이면 null. */
  file?: string | null
}

function comparePath(file: string, source: Source, base: RevisionPair, other: RevisionPair | null): string {
  return `/equipment-scenarios/${file}${sourceQuery(source, { a: equipmentPair(base), b: equipmentPair(other) })}`
}

/** 엑셀을 받아 내려받는다 — 화면이 보이는 두 리비전 그대로. 주소 고리가 아니라 받아서 내려, 그 사이 리비전이 사라졌으면 서버 글을 던진다. */
export async function downloadCompareFile(source: Source, base: RevisionPair, other: RevisionPair, name: string): Promise<void> {
  const url = URL.createObjectURL(await getBlob(comparePath('compare.xlsx', source, base, other)))
  const link = document.createElement('a')
  link.href = url
  link.download = name
  document.body.append(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

/** 견주던 리비전이 그 사이 사라졌다는 거절인가(남이 보관 · 영구 삭제) — 목록을 다시 받을 때다. */
export function revisionGone(error: unknown): boolean {
  return error instanceof ApiError && (error.code === 'no_scenario' || error.code === 'no_revision')
}

/** 「견주기」 칸 값 — 칸을 편 동안만 부른다. 고르는 동안 앞 결과를 둔다. */
export function useEquipmentCompare(source: Source, base: RevisionPair, other: RevisionPair | null, enabled: boolean, version: number) {
  const path = comparePath('compare', source, base, other)
  return useQuery({
    queryKey: ['scenario_management', 'equipment-compare', path, version],
    queryFn: () => getJson<EquipmentCompare>(path),
    enabled,
    placeholderData: (previous) => previous,
  })
}
