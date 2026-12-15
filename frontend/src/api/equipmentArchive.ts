// Purpose: 설비 시나리오 「보관…」 · 「보관함」 재료 창구 부르기(서버 api/equipment_scenario_archive.py). 쓰기는 api/equipmentScenario.ts sendEquipmentWrite 다.
import { useQuery } from '@tanstack/react-query'
import type { IconLine, Pair } from './equipmentScenario.ts'
import { getJson } from './client.ts'

export type ArchiveTool =
  | { kind: 'locked'; mark: IconLine; button: string; help: string }
  | { kind: 'ready'; confirm: string; button: string; help: string; help_locked: string }

/** 고른 보관본 — `scope` 는 영구 삭제가 지울 양 한 줄, `seen` 은 그 수(누를 때 돌려보내 지금 양과 맞댄다). */
export type ArchivedPick = { id: string; name: string; scope: string; seen: Record<string, number>; confirm: string }

export type ArchiveView = {
  can_change: boolean
  scenario: string | null
  archive: ArchiveTool | null
  box: { items: { id: string; name: string }[]; picked: ArchivedPick | null } | null
  texts: Record<string, string>
}

export const ARCHIVE_KEY = ['scenario_management', 'equipment-archive'] as const

export function useEquipmentArchive(pair: Pair, scenario: string | null, archived: string | null, enabled: boolean, version: number) {
  return useQuery({
    queryKey: [...ARCHIVE_KEY, pair ? `${pair.scenario}:${pair.revision ?? ''}` : null, scenario, archived, version],
    queryFn: () => {
      const params = new URLSearchParams()
      if (scenario) params.set('scenario', scenario)
      if (archived) params.set('archived', archived)
      return getJson<ArchiveView>(`/equipment-scenarios/archived?${params.toString()}`)
    },
    enabled,
    staleTime: 0,
    // 보관본을 바꿔 고르는 동안 「보관함」 이 비었다 다시 서지 않게 앞 답을 쥔다.
    placeholderData: (previous) => previous,
  })
}
