// Purpose: 편집 표 바닥 — 화면이 들이는 입구.
// 순수 계산(core/)은 화면 규칙을 지을 때 모듈별로 바로 들인다.
export { EditGrid, type EditGridProps } from './view/EditGrid.tsx'
export { GridStore, type DraftCells, type GridShell, type GridTexts, type LocalCell, type PatchCell } from './model/store.ts'
export { OpSender, type Counts, type OpsReply, type SenderStatus, type Transport } from './history/sender.ts'
export {
  applyDraft,
  closeDraft,
  discardDraft,
  draftTransport,
  GridServerError,
  openDraft,
  readDraft,
  type DraftState,
} from './model/server.ts'
export { composingKey, remembersEnter } from './core/list/ime.ts'
