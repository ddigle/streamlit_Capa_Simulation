// Purpose: 이 탭의 서버 시나리오 편집본 표지 — 계산 화면이 실을 계산 대상(draft:<번호> · revision:<id>)을 고른다.
// 지금 앱은 기준 정보 · 생산 계획에서 적용한 편집이 세션 칸 하나(active_scenario)에 쌓이고, HOME · 산출 결과 등 모든 계산 화면이
// 저장 전에도 그 표로 계산한다. 새 앱은 그 편집본을 서버가 탭마다 하나 든다(api/scenario_edits.py). 서버는 탭 머리를 실은 응답마다
// 머리 X-Capa-Draft 에 그 편집본의 「번호.판.리비전」(적용한 편집이 없으면 「-」)을 단다(api/draft_mark.py) — 이 모듈이 그 값을
// 들고, 바뀌면(적용 · 버리기 · 저장) 계산 질의를 낡혀 다시 받게 한다(살려 둔 화면은 돌아올 때).
import type { QueryClient } from '@tanstack/react-query'
import { createStore, useStore } from 'zustand'

export const DRAFT_HEADER = 'X-Capa-Draft'

export type DraftMark = { id: string; epoch: number; revision: string }

type DraftState = {
  mark: DraftMark | null
  /** 표지를 마지막으로 고친 응답의 요청 차례 — 늦게 온 옛 응답이 다른 편집본 표지로 되돌리지 않게. */
  seq: number
  /** 응답 머리로 마지막에 받은 편집본 표지 — 「-」 뒤에도 남는다. 적용을 되돌려 편집본이 리비전과 같아지면 판은 오르고 표지는 「-」 라,
   *  살려 둔 화면(생산 계획)은 이 값으로 그 사이 판이 오른 것을 안다. */
  held: DraftMark | null
}

export const draftStore = createStore<DraftState>()(() => ({ mark: null, seq: 0, held: null }))

let sent = 0

/** 요청을 보낼 때 받는 차례 번호(응답 머리를 읽을 때 함께 넘긴다). */
export function draftTicket(): number {
  sent += 1
  return sent
}

/** 머리 글을 읽는다 — 없거나 꼴 밖이면 undefined(모름 — 표지를 그대로 둔다), 「-」 이면 null(편집 없음). */
export function parseDraftMark(text: string | null): DraftMark | null | undefined {
  if (text === null) return undefined
  if (text === '-' || text === '') return null
  const [id, epoch, ...rest] = text.split('.')
  const revision = rest.join('.')
  const number = Number(epoch)
  if (!id || !revision || !Number.isInteger(number)) return undefined
  return { id, epoch: number, revision }
}

function sameMark(a: DraftMark | null, b: DraftMark | null): boolean {
  if (a === null || b === null) return a === b
  return a.id === b.id && a.epoch === b.epoch && a.revision === b.revision
}

/** 응답 머리로 표지를 고친다. 같은 편집본의 옛 판, 또는 더 늦게 보낸 요청의 답이 이미 고친 뒤에 온 다른 편집본 표지는 버린다. */
export function noteDraftHeader(response: Response, ticket: number): void {
  const next = parseDraftMark(response.headers.get(DRAFT_HEADER))
  if (next === undefined) return
  const { mark, seq } = draftStore.getState()
  if (sameMark(mark, next)) {
    if (ticket > seq) draftStore.setState({ seq: ticket })
    return
  }
  if (mark && next && mark.id === next.id) {
    if (next.epoch < mark.epoch) return
    draftStore.setState({ mark: next, seq: Math.max(seq, ticket), held: next })
    return
  }
  if (ticket < seq) return
  draftStore.setState(next ? { mark: next, seq: ticket, held: next } : { mark: next, seq: ticket })
}

/** 서버가 그 번호를 모른다(다시 섬 · 버림) — 표지를 비워 저장된 리비전으로 다시 묻는다. */
export function forgetDraft(): void {
  if (draftStore.getState().mark !== null) draftStore.setState({ mark: null })
}

/** 계산 대상 글 — 이 탭이 그 리비전 위에 적용한 편집을 쥐었으면 draft:<번호>, 아니면 revision:<id>(지금 앱: 계산 화면은 세션 활성
 *  시나리오로 계산한다). 요청을 지을 때 부른다(질의 함수 안) — 키에는 싣지 않고 표지가 바뀌면 질의를 낡힌다(watchDraftSource). */
export function sourceText(revision: string): string {
  const mark = draftStore.getState().mark
  return mark && mark.revision === revision ? `draft:${mark.id}` : `revision:${revision}`
}

/** 표지 글(「번호.판」 — 없으면 빈 글). 질의 글을 그리는 동안 미리 지어 메모하는 화면이 메모 조건에 싣는다 — 표지가 바뀌면 다시
 *  지어 계산 대상이 따라간다. */
export function useDraftMarkText(): string {
  return useStore(draftStore, (state) => (state.mark ? `${state.mark.id}.${state.mark.epoch}` : ''))
}

/** 표지가 바뀌어도 다시 받지 않는 편집 화면 질의 — 서버 편집본을 여는 질의(생산 계획 `ws` · 기준 정보 화면 값 `view` — 그 리비전
 *  편집본을 열고, 탭마다 편집본 하나라 다른 리비전을 열면 쥔 편집본을 버린다)와 사라진 편집본 번호를 키에 든 생산 계획 질의(그 번호로
 *  물으면 404). 저장 · 버리기로 편집본이 사라지면(표지 「-」) 화면 쪽 뒷정리(forgetEditCopies · 리비전 바꿈)가 새 리비전으로 다시 연다 —
 *  여기서 다시 받으면 아직 옛 리비전 키로 나가 저장이 새로 연 편집본을 버린다. 같은 편집본의 새 판(다른 화면 적용)이면 그 리비전
 *  화면 값 · 그 번호 질의는 다시 받는다. */
function keepsEditQuery(key: readonly unknown[], mark: DraftMark | null): boolean {
  if (key[0] === 'load_conversion') {
    if (key[1] === 'ws') return true
    return typeof key[2] === 'string' && (mark === null || mark.id !== key[2])
  }
  if (key[0] === 'reference_data' && key[1] === 'view') return mark === null || mark.revision !== key[2]
  return false
}

/** 표지가 바뀌면 계산 질의를 모두 낡힌다(나 · Guide · 화면 목록 · 편집본을 여는 질의 말고). 보이는 화면은 곧바로, 숨은 화면은 돌아올
 *  때 다시 받는다. */
export function watchDraftSource(client: QueryClient): () => void {
  return draftStore.subscribe((state, previous) => {
    if (sameMark(state.mark, previous.mark)) return
    void client.invalidateQueries({
      predicate: (cached) => {
        const head = cached.queryKey[0]
        if (head === 'me' || head === 'guide') return false
        if (keepsEditQuery(cached.queryKey, state.mark)) return false
        return !(head === 'shell' && cached.queryKey[1] === 'manifest')
      },
    })
  })
}
