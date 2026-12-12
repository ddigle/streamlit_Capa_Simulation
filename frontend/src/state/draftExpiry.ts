// Purpose: 서버 편집본 수명(끝 검토 R3 — api/draft_life.py) 화면 몫.
// 서버는 이 탭이 오래 고치지 않은 저장 안 한 편집본을 버리고, 다음 껍데기 상태가
// data.drafts.expired(버린 기록 — 같은 id 가 잠시 다시 실린다)와 shell/alerts 의 GL-08 사건 알림을 싣는다. 이 모듈은 화면이 쥔 편집본
// 번호(생산 계획 ws · 기준 정보 편집 표 · 설비 마스터 · Space 대기분)를 버려 새로 열게 한다 — 버리기 창구 뒤 뒷정리와 같은 길. 또 새로고침
// 뒤 서버가 이어 쓴 설비 시나리오 쌍(data.drafts.equipment_pair — 저장 안 한 설비 편집이 그 쌍에 있음)을 이 탭의 쌍으로 든다.
import type { QueryClient } from '@tanstack/react-query'
import { noteEquipmentEdits } from '../api/equipmentScenario.ts'
import { forgetEditCopies } from '../api/scenarioEdits.ts'
import { appStore } from './app.ts'
import { forgetDraft } from './draftSource.ts'

/** 버린 기록 — drafts 는 버린 편집본 번호들(오래 둔 탭 첫 쓰기 문 api/writeWatch 가 그 번호를 실은 쓰기만 막는다). */
export type ExpiredDrafts = { id: string; families: string[]; span: string; drafts?: string[] }
export type EquipmentPair = { scenario: string; revision: string | null }
export type ShellDrafts = { expired: ExpiredDrafts | null; equipment_pair: EquipmentPair | null }

// 다시 받지 않는 질의(신원 · Guide) — 화면 목록은 따로 거른다.
const STABLE_KEYS = new Set(['me', 'guide'])
const handled = new Set<string>()

/** 버린 기록 하나를 한 번만 받는다 — 이 문서가 리비전을 세우기 전이면(새로고침 첫 상태) 쥔 번호가 없어 기록만 적는다. 뒷정리를 했으면 참. */
export function forgetExpiredDrafts(client: QueryClient, expired: ExpiredDrafts | null | undefined): boolean {
  if (!expired || handled.has(expired.id)) return false
  handled.add(expired.id)
  if (!appStore.getState().resolved) return false
  forgetDraft()
  // 편집본 번호를 쥔 질의를 버리고 편집 표(bookGen) · 설비 마스터(editsGen — 서버가 설비 편집본도 버렸다)가 새 번호로 다시 열게 한다.
  forgetEditCopies(client)
  appStore.getState().bumpEdits()
  noteEquipmentEdits(client)
  void client.invalidateQueries({
    predicate: (query) => {
      const head = String(query.queryKey[0])
      if (STABLE_KEYS.has(head)) return false
      return !(head === 'shell' && query.queryKey[1] === 'manifest')
    },
  })
  return true
}

/** 서버가 이어 쓴 설비 쌍을 든다 — 이 탭이 아직 쌍을 고르지 않았을 때만(고른 쌍은 브라우저 값 그대로). 들었으면 참. */
export function adoptEquipmentPair(drafts: ShellDrafts | null | undefined): boolean {
  const pair = drafts?.equipment_pair
  if (!pair || appStore.getState().equipment) return false
  appStore.getState().setEquipment({ scenario: pair.scenario, revision: pair.revision })
  return true
}

/** 시험 — 받은 기록을 잊는다. */
export function resetExpiredForTest(): void {
  handled.clear()
}
