// Purpose: 서버가 편집본을 잃은 때의 화면 몫 — 버린 기록은 id 로 한 번만 받아 편집본 번호를 쥔 질의를 버리고, 서버 재시작도 같은 뒷정리를 하며, 이어 쓴 설비 쌍은 쌍이 없을 때만 든다.
import { QueryClient } from '@tanstack/react-query'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { capaHeaders, setEquipmentPairHeader } from '../api/client.ts'
import { appStore } from './app.ts'
import { BOOT_MARK_KEY } from './bootMark.ts'
import { adoptEquipmentPair, forgetExpiredDrafts, noteRestart, resetExpiredForTest } from './draftExpiry.ts'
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
  appStore.setState({ revision: 'r1', period: [202601, 202612], resolved: true, equipment: null, editsGen: 0, bookGen: 0, lostGen: 0 })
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
    // 서버가 설비 편집본도 버렸다 — 기준 정보 편집 표(bookGen) · 설비 마스터(editsGen)와 두 세대를 듣지 않는 편집 표(입력 비가동 —
    // lostGen)가 함께 다시 연다.
    expect(appStore.getState()).toMatchObject({ editsGen: 1, bookGen: 1, lostGen: 1 })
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

describe('서버 재시작(GL-07)', () => {
  const NOTICE = { code: 'GL-07', kind: 'event', level: 'check', short: '서버가 다시 시작돼 화면을 처음으로 돌렸습니다.', full: '' } as const

  beforeEach(() => window.sessionStorage.setItem(BOOT_MARK_KEY, 'boot-a'))
  afterEach(() => window.sessionStorage.removeItem(BOOT_MARK_KEY))

  it('알아채면 알림을 내고 편집본 번호를 쥔 질의를 버려 열린 편집 표가 저장된 값으로 새로 연다', () => {
    const client = seeded()
    client.setQueryData(['shell-changes', 0], { items: [{ top: '시나리오 미저장' }] })
    expect(noteRestart(client, { mark: 'boot-b', notice: NOTICE })).toEqual([NOTICE])
    expect(client.getQueryData(['load_conversion', 'ws', 'r1'])).toBeUndefined()
    expect(appStore.getState().editsGen).toBe(1)
    expect(appStore.getState().lostGen).toBe(1)
    expect(draftStore.getState().mark).toBeNull()
    expect(client.getQueryState(['shell-changes', 0])?.isInvalidated).toBe(true)
    expect(client.getQueryState(['me'])?.isInvalidated).toBe(false)
    // 같은 프로세스의 다음 상태는 아무것도 하지 않는다.
    expect(noteRestart(client, { mark: 'boot-b', notice: NOTICE })).toEqual([])
    expect(appStore.getState().editsGen).toBe(1)
  })

  it('리비전을 세우기 전(재시작 뒤 새로고침 첫 상태)은 알림만 — 쥔 번호가 없다', () => {
    appStore.setState({ resolved: false })
    const client = seeded()
    expect(noteRestart(client, { mark: 'boot-b', notice: NOTICE })).toEqual([NOTICE])
    expect(client.getQueryData(['load_conversion', 'ws', 'r1'])).toEqual({ ws: 'w1' })
    expect(appStore.getState().editsGen).toBe(0)
  })

  it('표지가 없거나 같으면 알림도 뒷정리도 없다', () => {
    const client = seeded()
    expect(noteRestart(client, undefined)).toEqual([])
    expect(noteRestart(client, { mark: 'boot-a', notice: NOTICE })).toEqual([])
    expect(appStore.getState().editsGen).toBe(0)
  })
})
