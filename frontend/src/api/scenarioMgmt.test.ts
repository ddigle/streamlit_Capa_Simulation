// Purpose: 동작 결과 한 줄 → 알림 — 경고 줄이 「그 화면으로」 의 화면 주소와 대상(시나리오 · 리비전)을 들고 다닌다(지금 queue_flash goto · target).
// 알림 칸이 그 대상을 줄에 남기는지까지 본다. 확인한 불러오기의 버리기 요청이 옮길 설비 시나리오를 싣는지도 본다.
import { afterEach, describe, expect, it, vi } from 'vitest'
import { createAlertsStore } from '../state/alerts.ts'
import { CHECK_TARGET_KIND, discardEquipmentEdits, noticeAlert } from './scenarioMgmt.ts'

afterEach(() => vi.unstubAllGlobals())

describe('discardEquipmentEdits', () => {
  it('names the scenario the tab moves to — the server drops the typed manual downtime only when it differs', async () => {
    const calls: string[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        calls.push(`${init?.method ?? 'GET'} ${String(input)}`)
        return new Response(JSON.stringify({ data: { discarded: true }, versions: {}, alerts: [] }), {
          status: 200,
          headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
        })
      }),
    )
    await expect(discardEquipmentEdits('a b')).resolves.toEqual({ discarded: true })
    expect(calls).toHaveLength(1)
    const [method, url] = (calls[0] ?? '').split(' ')
    const target = new URL(url ?? '', 'http://x')
    expect([method, target.pathname.endsWith('/equipment-scenarios/edits/discard')]).toEqual(['POST', true])
    expect(target.searchParams.get('scenario')).toBe('a b')
  })
})

describe('noticeAlert', () => {
  it('keeps the goto screen and the check target of a warning row', () => {
    const note = noticeAlert({
      kind: 'warning',
      text: '소요대수에 들지 않은 수요가 있습니다',
      goto: ['시나리오 관리', 'scenario_management', 'Capa 시나리오 › 목록 관리 › 점검'],
      target: ['s1', 'r1'],
    })
    expect(note.code).toBe('FL-03')
    expect(note.href).toBe('scenario_management')
    expect(note.target).toEqual({ kind: CHECK_TARGET_KIND, scenario: 's1', revision: 'r1' })
    const store = createAlertsStore(false)
    store.getState().ingest([note], { title: '시나리오 관리', href: 'scenario_management' })
    expect(store.getState().rows[0]?.target).toEqual({ kind: 'check', scenario: 's1', revision: 'r1' })
  })

  it('carries no target without a goto and takes the registry code when given', () => {
    expect(noticeAlert({ kind: 'warning', text: 'x', target: ['s1', 'r1'] }).target).toBeUndefined()
    expect(noticeAlert({ kind: 'warning', text: '충돌', code: 'SC-04' }).code).toBe('SC-04')
  })
})
