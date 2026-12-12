// Purpose: 서버 편집본 수명 화면 몫 — 버린 기록은 id 로 한 번만 받아 편집본 번호를 쥔 질의를 버리고, 이어 쓴 설비 쌍은 쌍이 없을 때만 든다.
import { QueryClient } from '@tanstack/react-query'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { capaHeaders, setEquipmentPairHeader } from '../api/client.ts'
import { appStore } from './app.ts'
import { adoptEquipmentPair, forgetExpiredDrafts, resetExpiredForTest } from './draftExpiry.ts'
import { draftStore } from './draftSource.ts'

const EXPIRED = { id: 'drafts-expired-1', families: ['scenario', 'equipment'], span: '24시간' }

function seeded(): QueryClient {
  const client = new QueryClient()
  client.setQueryData(['load_conversion', 'ws', 'r1'], { ws: 'w1' })
  client.setQueryData(['load_conversion', 'conversion', 'w1'], {})
  client.setQueryData(['shell', 'manifest'], {})
  client.setQueryData(['me'], {})
  client.setQueryData(['space', 'draft'], {})
  return client
}

beforeEach(() => {
  resetExpiredForTest()
  appStore.setState({ revision: 'r1', period: [202601, 202612], resolved: true, equipment: null, editsGen: 0, bookGen: 0 })
  draftStore.setState({ mark: { id: 'w1', epoch: 2, revision: 'r1' }, seq: 1 })
})

afterEach(() => {
  setEquipmentPairHeader(null)
  draftStore.setState({ mark: null, seq: 0 })
})

describe('버린 편집본 기록', () => {
  it('처음 받은 기록은 편집본 번호를 쥔 질의를 버리고 다시 열게 하며, 같은 id 는 다시 받지 않는다', () => {
    const client = seeded()
    expect(forgetExpiredDrafts(client, EXPIRED)).toBe(true)
    expect(client.getQueryData(['load_conversion', 'ws', 'r1'])).toBeUndefined()
    expect(client.getQueryData(['load_conversion', 'conversion', 'w1'])).toBeUndefined()
    // 서버가 설비 편집본도 버렸다 — 기준 정보 편집 표(bookGen)와 설비 마스터(editsGen)가 함께 다시 연다.
    expect(appStore.getState()).toMatchObject({ editsGen: 1, bookGen: 1 })
    expect(draftStore.getState().mark).toBeNull()
    expect(client.getQueryState(['space', 'draft'])?.isInvalidated).toBe(true)
    expect(client.getQueryState(['me'])?.isInvalidated).toBe(false)
    expect(client.getQueryState(['shell', 'manifest'])?.isInvalidated).toBe(false)
    // 잠시 다시 실려 온 같은 기록 · 없는 기록은 아무것도 하지 않는다.
    expect(forgetExpiredDrafts(client, EXPIRED)).toBe(false)
    expect(forgetExpiredDrafts(client, null)).toBe(false)
    expect(appStore.getState().editsGen).toBe(1)
  })

  it('리비전을 세우기 전(새로고침 첫 상태)에는 쥔 번호가 없어 기록만 적는다', () => {
    appStore.setState({ resolved: false })
    const client = seeded()
    expect(forgetExpiredDrafts(client, EXPIRED)).toBe(false)
    expect(client.getQueryData(['load_conversion', 'ws', 'r1'])).toEqual({ ws: 'w1' })
    appStore.setState({ resolved: true })
    expect(forgetExpiredDrafts(client, EXPIRED)).toBe(false)
  })
})

describe('이어 쓴 설비 쌍', () => {
  it('쌍을 고르지 않은 탭만 서버가 이어 쓴 쌍을 들고, 그 뒤 모든 요청이 쌍 머리를 싣는다', () => {
    expect(adoptEquipmentPair({ expired: null, equipment_pair: null })).toBe(false)
    expect(adoptEquipmentPair({ expired: null, equipment_pair: { scenario: 'scn-a', revision: 'rev-1' } })).toBe(true)
    expect(appStore.getState().equipment).toEqual({ scenario: 'scn-a', revision: 'rev-1' })
    expect(capaHeaders()['X-Capa-Eq']).toBe('scn-a:rev-1')
    // 이미 고른 쌍은 그대로다.
    expect(adoptEquipmentPair({ expired: null, equipment_pair: { scenario: 'scn-b', revision: null } })).toBe(false)
    expect(appStore.getState().equipment).toEqual({ scenario: 'scn-a', revision: 'rev-1' })
  })
})
