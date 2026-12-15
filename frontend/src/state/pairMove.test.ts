// Purpose: 서버가 합쳐지지 않는 설비 쌍을 옮긴 응답 머리를 읽어 같은 옮김은 한 번만 사건으로 내는지 · 이 탭의 쌍 · 알림으로 넘기는지 본다.
import { QueryClient } from '@tanstack/react-query'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { adoptPair } from '../api/equipmentScenario.ts'
import { capaHeaders, setEquipmentPairHeader } from '../api/client.ts'
import { appStore } from './app.ts'
import { notePairMove, PAIR_MOVED_EVENT, parsePairMoved, resetPairMovesForTest, type PairMoved } from './pairMove.ts'

const NOTE = {
  id: 'move-0123456789abcdef',
  code: 'SB-14',
  kind: 'event',
  level: 'action',
  short: '「운영 일정」 r1을 지금 공통 대장과 합칠 수 없어 「운영 일정」 r2로 열었습니다',
  full: '「운영 일정」 r1을 지금 공통 대장과 합칠 수 없어 「운영 일정」 r2로 열었습니다 — 까닭 저장하지 않은 설비 편집은 버렸습니다.',
}

function moved(pair: string, note: unknown = NOTE): Response {
  const headers = new Headers({ 'X-Capa-Api': '1', 'X-Capa-Eq-Moved': pair })
  if (note) headers.set('X-Capa-Eq-Moved-Note', encodeURIComponent(JSON.stringify(note)))
  return new Response('{}', { headers })
}

let seen: PairMoved[] = []
const listen = (event: Event) => seen.push((event as CustomEvent<PairMoved>).detail)

beforeEach(() => {
  resetPairMovesForTest()
  seen = []
  window.addEventListener(PAIR_MOVED_EVENT, listen)
  appStore.setState({ equipment: { scenario: 'operations', revision: 'r1' } })
})

afterEach(() => {
  window.removeEventListener(PAIR_MOVED_EVENT, listen)
  setEquipmentPairHeader(null)
})

describe('쌍 옮김 머리', () => {
  it('「시나리오:리비전」 과 퍼센트 부호 표지를 읽는다 — 리비전이 비면 null, 꼴 밖이면 null', () => {
    expect(parsePairMoved('operations:r2', encodeURIComponent(JSON.stringify(NOTE)))).toEqual({
      scenario: 'operations',
      revision: 'r2',
      note: NOTE,
    })
    expect(parsePairMoved('operations:', null)).toEqual({ scenario: 'operations', revision: null, note: null })
    expect(parsePairMoved('', null)).toBeNull()
    expect(parsePairMoved('operations:r2', '%E0%A4%A')?.note).toBeNull()
  })

  it('같은 옮김(같은 쌍 · 같은 표지 id)은 한 번만 사건으로 내고, 머리가 없으면 아무것도 하지 않는다', () => {
    notePairMove(moved('operations:r2'))
    notePairMove(moved('operations:r2'))
    notePairMove(new Response('{}', { headers: { 'X-Capa-Api': '1' } }))
    expect(seen).toHaveLength(1)
    expect(seen[0]).toMatchObject({ scenario: 'operations', revision: 'r2' })
    expect(seen[0]?.note?.full).toContain('저장하지 않은 설비 편집은 버렸습니다')
  })

  it('같은 쌍으로 또 옮긴 것(다른 표지 id)은 다시 사건으로 내어 이 탭의 쌍을 다시 옮긴다', () => {
    const client = new QueryClient()
    const follow = () => {
      const last = seen[seen.length - 1]
      if (last) adoptPair(client, { scenario: last.scenario, revision: last.revision })
    }
    notePairMove(moved('operations:r2'))
    follow()
    // 그 시나리오를 되살려 같은 리비전을 다시 불러온 뒤 남이 또 보관했다.
    adoptPair(client, { scenario: 'setup', revision: 'r1' })
    notePairMove(moved('operations:r2', { ...NOTE, id: 'move-fedcba9876543210' }))
    follow()
    expect(seen.map((item) => item.note?.id)).toEqual([NOTE.id, 'move-fedcba9876543210'])
    expect(capaHeaders()['X-Capa-Eq']).toBe('operations:r2')
  })

  it('받은 쌍을 이 탭의 쌍으로 들고(다음 요청 머리) 쌍을 읽는 질의를 낡힌다 — 신원 · Guide 는 그대로', () => {
    const client = new QueryClient()
    client.setQueryData(['me'], {})
    client.setQueryData(['available_equipment_status', 'view'], {})
    adoptPair(client, { scenario: 'operations', revision: 'r2' })
    expect(appStore.getState().equipment).toEqual({ scenario: 'operations', revision: 'r2' })
    expect(capaHeaders()['X-Capa-Eq']).toBe('operations:r2')
    expect(client.getQueryState(['available_equipment_status', 'view'])?.isInvalidated).toBe(true)
    expect(client.getQueryState(['me'])?.isInvalidated).toBe(false)
  })
})
