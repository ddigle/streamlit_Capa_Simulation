// Purpose: 서버가 이 탭 편집본을 잃은 때(수명 — 끝 검토 R3 api/draft_life.py · 서버 재시작 GL-07)의 화면 몫.
// 서버는 이 탭이 오래 고치지 않은 저장 안 한 편집본을 버리고, 다음 껍데기 상태가
// data.drafts.expired(버린 기록 — 같은 id 가 잠시 다시 실린다)와 shell/alerts 의 GL-08 사건 알림을 싣는다. 서버가 다시 서면 메모리의
// 편집본이 모두 비고, 껍데기 상태의 부트 표지(data.boot)가 이 탭이 앞서 받은 것과 달라진다(state/bootMark — GL-07). 두 때 모두 이 모듈이
// 화면이 쥔 편집본 번호(생산 계획 ws · 기준 정보 편집 표 · 설비 마스터 · 입력 비가동 · Space 대기분)를 버려 열린 편집 표를 저장된 값으로
// 새로 열게 한다 — 버리기 창구 뒤 뒷정리와 같은 길(알림 · 머리 · 표가 같은 말). 또 새로고침 뒤 서버가 이어 쓴 설비 시나리오 쌍
// (data.drafts.equipment_pair — 저장 안 한 설비 편집이 그 쌍에 있음)을 이 탭의 쌍으로 든다.
import type { QueryClient } from '@tanstack/react-query'
import { noteEquipmentEdits } from '../api/equipmentScenario.ts'
import { forgetEditCopies } from '../api/scenarioEdits.ts'
import type { AlertNote } from '../api/types.ts'
import { appStore } from './app.ts'
import { bootChanged } from './bootMark.ts'
import { forgetDraft } from './draftSource.ts'

/** 버린 기록 — drafts 는 버린 편집본 번호들(오래 둔 탭 첫 쓰기 문 api/writeWatch 가 그 번호를 실은 쓰기만 막는다). */
export type ExpiredDrafts = { id: string; families: string[]; span: string; drafts?: string[] }
export type EquipmentPair = { scenario: string; revision: string | null }
export type ShellDrafts = { expired: ExpiredDrafts | null; equipment_pair: EquipmentPair | null }

// 다시 받지 않는 질의(신원 · Guide) — 화면 목록은 따로 거른다.
const STABLE_KEYS = new Set(['me', 'guide'])
const handled = new Set<string>()

/** 서버가 이 탭 편집본을 모두 잃었다 — 쥔 번호를 버리고 그 번호를 쥔 질의를 버려 열린 편집 표가 저장된 값으로 새로 연다. */
function forgetHeldDrafts(client: QueryClient): void {
  forgetDraft()
  // 편집본 번호를 쥔 질의를 버리고 편집 표(bookGen) · 설비 마스터(editsGen — 서버가 설비 편집본도 버렸다)가 새 번호로 다시 열게
  // 한다. 두 세대를 듣지 않는 입력 비가동 표는 lostGen 을 듣는다.
  forgetEditCopies(client)
  appStore.getState().bumpEdits()
  appStore.getState().bumpLost()
  noteEquipmentEdits(client)
  void client.invalidateQueries({
    predicate: (query) => {
      const head = String(query.queryKey[0])
      if (STABLE_KEYS.has(head)) return false
      return !(head === 'shell' && query.queryKey[1] === 'manifest')
    },
  })
}

/** 버린 기록 하나를 한 번만 받는다 — 이 문서가 리비전을 세우기 전이면(새로고침 첫 상태) 쥔 번호가 없어 기록만 적는다. 뒷정리를 했으면 참. */
export function forgetExpiredDrafts(client: QueryClient, expired: ExpiredDrafts | null | undefined): boolean {
  if (!expired || handled.has(expired.id)) return false
  handled.add(expired.id)
  if (!appStore.getState().resolved) return false
  forgetHeldDrafts(client)
  return true
}

/** 껍데기 상태의 부트 표지 — 이 탭이 앞서 받은 표지와 다르면(서버가 다시 섬) 그 알림(GL-07)을 돌려주고, 이 문서가 리비전을 세운
 *  뒤면 수명 몫과 같은 뒷정리를 한다(재시작 뒤 새로고침한 첫 상태는 쥔 번호가 없어 알림만). 리비전을 세우기 앞에서 부른다. */
export function noteRestart(client: QueryClient, boot: { mark: string; notice: AlertNote } | null | undefined): AlertNote[] {
  if (!boot || !bootChanged(boot.mark)) return []
  if (appStore.getState().resolved) forgetHeldDrafts(client)
  return [boot.notice]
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
