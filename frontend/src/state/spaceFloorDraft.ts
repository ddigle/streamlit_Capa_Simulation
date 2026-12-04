// Purpose: Space 층 사용 초안의 바깥 표지 — 사이드바 설비 시나리오 팝업이 가정 시나리오를 불러오기 전에 묻고(지금
// `floor_state_draft_pending`) 확인한 불러오기 뒤 말없이 버린다(지금 `discard_floor_state_draft`).
// 초안은 Space 화면 값 칸(`space_status::floorState.*`)이라 서버가 모른다 — Space 화면이 「저장본과 다른 층이 있나」 를
// 여기 적고, 팝업은 그 값만 읽는다(화면이 내려가 있어도 초안과 함께 남는다 — 지금 세션 칸과 같이).
import { useScreenValue, writeScreenValue } from './screenValues.ts'

const SCREEN = 'space_status'
const PENDING = 'floorState.pending'

/** 저장하지 않은 층 사용 편집이 있나(Space 가 적은 값). */
export function useFloorDraftPending(): boolean {
  const [pending] = useScreenValue(SCREEN, PENDING, false)
  return pending
}

/** Space 화면이 초안의 있고 없음을 적는다. */
export function noteFloorDraftPending(pending: boolean): void {
  writeScreenValue(SCREEN, PENDING, pending)
}

/** 층 사용 편집을 끄고 초안을 버린다 — 버린 층 수는 알리지 않는다(물은 뒤 버림 — 지금 팝업 회차). */
export function dropFloorDraft(): void {
  writeScreenValue(SCREEN, 'floorState.draft', null)
  writeScreenValue(SCREEN, 'floorState.editing', false)
  writeScreenValue(SCREEN, PENDING, false)
}
