// Purpose: 설비 마스터 제 저장 뒤 — 쌍을 옮기는 저장은 쌍을 먼저 들고 결과 글을 다시 설 표에 넘기며, 저장 답의 편집본이 싣는 결과 글은 알림창에 선다.
import { QueryClient, QueryObserver } from '@tanstack/react-query'
import { afterEach, describe, expect, it } from 'vitest'
import { alertsStore } from '../../state/alerts.ts'
import { appStore } from '../../state/app.ts'
import { readScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import { SCREEN } from './api.ts'
import { adoptWithResult, settleOwnSave, type Opened } from './Master.tsx'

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

describe('adoptWithResult', () => {
  it('저장 거절 답의 편집본이 싣는 결과 글(표 밖이 되돌리기를 비움)을 들인 뒤 알림창에 넣는다 — 저장 거절 글을 덮지 않는다', () => {
    const adopted: unknown[] = []
    const text = '표 밖에서 편집본을 바꿔 표의 되돌리기를 비웠습니다 — 고친 값은 그대로입니다'
    alertsStore.getState().ingest([{ id: 'refused-1', code: 'FL-02', kind: 'event', level: 'error', short: '오류 1개를 고쳐야 저장됩니다', full: '오류 1개를 고쳐야 저장됩니다' }], { title: '', href: '' })
    adoptWithResult({ result: { kind: 'info', text } } as unknown as Opened, (payload) => adopted.push(payload))
    expect(adopted).toHaveLength(1)
    const shorts = alertsStore.getState().rows.map((row) => row.short)
    expect(shorts).toContain(text)
    expect(shorts).toContain('오류 1개를 고쳐야 저장됩니다')
  })
})
