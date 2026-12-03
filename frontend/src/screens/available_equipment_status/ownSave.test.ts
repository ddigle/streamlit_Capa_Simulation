// Purpose: 설비 마스터 제 저장 뒤 — 쌍을 옮기는 저장은 쌍을 먼저 들고 다시 받는 보기가 새 쌍으로 가며, 결과 글을 다시 설 표에 넘긴다.
import { QueryClient, QueryObserver } from '@tanstack/react-query'
import { afterEach, describe, expect, it } from 'vitest'
import { appStore } from '../../state/app.ts'
import { readScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import { SCREEN } from './api.ts'
import { settleOwnSave } from './Master.tsx'

afterEach(() => {
  writeScreenValue(SCREEN, 'master.carriedResult', null)
})

/** 보기 질의 하나를 살려 두고(지켜보는 이 하나) 받을 때마다 그때 든 쌍을 적는다. */
function watchedView(client: QueryClient, seen: (string | null)[]): () => void {
  const observer = new QueryObserver(client, {
    queryKey: ['available_equipment_status', 'view'],
    queryFn: () => {
      const pair = appStore.getState().equipment
      seen.push(pair ? `${pair.scenario}:${pair.revision ?? ''}` : null)
      return Promise.resolve({ ok: true })
    },
  })
  return observer.subscribe(() => undefined)
}

describe('settleOwnSave', () => {
  it('쌍을 옮기는 저장은 쌍을 먼저 들어 다시 받는 보기가 새 쌍으로 가고 결과 글을 넘긴다', async () => {
    appStore.getState().setEquipment({ scenario: 'setup', revision: 'r3' })
    const client = new QueryClient()
    const seen: (string | null)[] = []
    const stop = watchedView(client, seen)
    await new Promise((resolve) => setTimeout(resolve, 0))
    seen.length = 0
    await settleOwnSave(client, { scenario_id: 'setup', schedule_revision_id: 'r4' }, { kind: 'success', text: '저장했습니다' })
    await new Promise((resolve) => setTimeout(resolve, 0))
    stop()
    expect(seen).toEqual(['setup:r4'])
    expect(readScreenValue(SCREEN, 'master.carriedResult', null)).toEqual({ kind: 'success', text: '저장했습니다' })
  })

  it('쌍을 옮기지 않는 저장은 공용 저장본 질의만 낡히고 결과 글을 넘기지 않는다', async () => {
    appStore.getState().setEquipment({ scenario: 'ops', revision: 'r1' })
    const client = new QueryClient()
    const seen: (string | null)[] = []
    const stop = watchedView(client, seen)
    await new Promise((resolve) => setTimeout(resolve, 0))
    seen.length = 0
    await settleOwnSave(client, null, { kind: 'success', text: '저장했습니다' })
    stop()
    expect(seen).toEqual(['ops:r1'])
    expect(readScreenValue(SCREEN, 'master.carriedResult', null)).toBeNull()
  })
})
