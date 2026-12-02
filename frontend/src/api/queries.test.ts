// Purpose: 공용 저장본을 쓴 뒤의 다시 받기 범위 — 계산 화면 · 껍데기 상태는 모두 낡고 나 · 화면 표 · Guide 는 그대로(D8).
import { QueryClient } from '@tanstack/react-query'
import { describe, expect, it } from 'vitest'
import { invalidateSharedData } from './queries.ts'

describe('공용 저장본 쓴 뒤 다시 받기', () => {
  it('산출 결과 · Space · 공정 Capa 상세까지 낡히고 나 · 화면 표 · Guide 는 남긴다', async () => {
    const client = new QueryClient()
    const keys = [
      ['me'],
      ['guide', 'home'],
      ['shell', 'manifest'],
      ['shell', 'status', 'r3', [202611, 202710]],
      ['calculation_result', 'tab', 'r3'],
      ['space', 'view', 'F1'],
      ['process_capa_detail', 'view'],
      ['home', 'view'],
    ]
    for (const key of keys) client.setQueryData(key, { ok: true })
    await invalidateSharedData(client)
    const stale = keys.filter((key) => client.getQueryState(key)?.isInvalidated).map((key) => key.slice(0, 2).join('/'))
    expect(stale).toEqual(['shell/status', 'calculation_result/tab', 'space/view', 'process_capa_detail/view', 'home/view'])
  })
})
