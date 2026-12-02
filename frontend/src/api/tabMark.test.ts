// Purpose: 「탭 복제」 가르기 — 같은 탭 표지를 쥔 살아 있는 창이 있으면 이 창이 새 표지를 짓는다(D4).
// 머리 X-Capa-Eq 도 본다(D1).
import { afterEach, describe, expect, it } from 'vitest'
import { capaHeaders, setEquipmentPairHeader, settleTabMark, tabMark } from './client.ts'

afterEach(() => {
  window.sessionStorage.clear()
  setEquipmentPairHeader(null)
})

describe('탭 표지', () => {
  it('같은 표지를 쥔 다른 창이 답하면 새 표지를 짓는다', async () => {
    window.sessionStorage.setItem('capa-tab-id', 'dup0000')
    const other = new BroadcastChannel('capa-tab-mark')
    other.onmessage = (event: MessageEvent<{ kind: string; mark: string; from: string }>) => {
      if (event.data.kind === 'who' && event.data.mark === 'dup0000') other.postMessage({ kind: 'mine', mark: 'dup0000', from: 'other' })
    }
    await settleTabMark(60)
    other.close()
    expect(tabMark()).not.toBe('dup0000')
    expect(tabMark()).toHaveLength(32)
  })

  it('답이 없으면(새로고침 · 혼자) 표지를 지킨다', async () => {
    window.sessionStorage.setItem('capa-tab-id', 'solo0000')
    await settleTabMark(30)
    expect(tabMark()).toBe('solo0000')
  })

  it('고른 설비 시나리오 쌍은 요청 머리에 실린다', () => {
    expect(capaHeaders()['X-Capa-Eq']).toBeUndefined()
    setEquipmentPairHeader({ scenario: 'scn', revision: null })
    expect(capaHeaders()['X-Capa-Eq']).toBe('scn:')
    expect(capaHeaders()['X-Capa-Tab']).toBe(tabMark())
  })
})
