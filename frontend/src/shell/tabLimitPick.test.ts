// Purpose: 탭 상한 닫을 후보(개편 shell-01 · tab-limit (가)) — 고정 · 지금 탭 · 주황 점 탭을 뺀 가장 오래 안 본 탭을 짚고, 한 탭을 보면 후보가 바뀌며, 모두 점이면 지금 글, 긴 이름도 짧은 글 60자 안에 남는다.
import { describe, expect, it } from 'vitest'
import { HOME_SCREEN } from '../router/router.ts'
import { createAlertsStore } from '../state/alerts.ts'
import { createShellStore, limitPick, MAX_TABS } from '../state/shell.ts'
import { shortText, type TabTexts } from './PageTabs.tsx'
import type { Manifest } from '../api/types.ts'
import { limitNotice } from './tabTexts.ts'

// 지금 탭 줄 글(page_tabs_state.LIMIT_NOTICE) · React 전용 새 글(api/shell_texts.py TAB_TEXT) — 껍데기 목록이 싣는 그 글.
const LIMIT = '탭은 {max}개까지 엽니다 — 「{label}」 화면을 열려면 안 쓰는 탭을 닫아 주세요.'
const PICK = '탭은 {max}개까지 엽니다 — 오래 안 본 「{pick}」 탭을 닫고 「{label}」 화면을 열어 주세요.'
const BASE = { nav: '', close: '', pin: '', limit: LIMIT, moved: '', wip: '', dirty: '', leave: '' } satisfies TabTexts
const TEXTS: Manifest['texts']['tabs'] = { ...BASE, limit_pick: PICK }

/** HOME(고정) + 화면 아홉 = 상한 10 — 연 차례가 곧 본 차례. */
function full() {
  const store = createShellStore(HOME_SCREEN)
  for (const key of ['available_equipment_status', 'scenario_management', 'static_capa', 'production_plan', 'calculation_result', 'standard_target_capa', 'execution_management', 'process_capa_detail', 'required_shortening']) {
    store.getState().open(key)
  }
  expect(store.getState().tabs).toHaveLength(MAX_TABS)
  return store
}

const none = () => false

describe('탭 상한 닫을 후보', () => {
  it('고정 HOME · 지금 탭을 뺀 가장 오래 안 본 탭을 짚는다', () => {
    const store = full()
    expect(store.getState().open('reference_data')).toBe(false)
    expect(limitPick(store.getState(), none)).toBe('available_equipment_status')
  })

  it('한 탭을 본 뒤에는 후보가 다음으로 오래 안 본 탭으로 바뀐다', () => {
    const store = full()
    store.getState().open('available_equipment_status')
    store.getState().open('required_shortening')
    expect(limitPick(store.getState(), none)).toBe('scenario_management')
  })

  it('주황 점(저장 · 적용하지 않은 것) 탭은 건너뛰고, 모두 점이면 후보 없음 — 지금 글 그대로', () => {
    const store = full()
    const marked = new Set(['available_equipment_status'])
    expect(limitPick(store.getState(), (key) => marked.has(key))).toBe('scenario_management')
    const all = (key: string) => key !== HOME_SCREEN
    expect(limitPick(store.getState(), all)).toBeNull()
    expect(limitNotice(TEXTS, { label: '기준 정보', max: 10, pick: null })).toBe(
      '탭은 10개까지 엽니다 — 「기준 정보」 화면을 열려면 안 쓰는 탭을 닫아 주세요.',
    )
  })

  it('HOME 을 풀어 고정 탭이 없어도 지금 탭은 후보가 아니다 — 닫은 탭은 본 차례에서 걷힌다', () => {
    const store = full()
    store.getState().togglePin(HOME_SCREEN)
    // 주소로 연 첫 화면이 아니라 HOME 으로 시작했으므로 HOME 이 가장 먼저 본 탭이다.
    expect(limitPick(store.getState(), none)).toBe(HOME_SCREEN)
    store.getState().close(HOME_SCREEN)
    expect(Object.keys(store.getState().seen)).not.toContain(HOME_SCREEN)
    expect(limitPick({ ...store.getState(), active: 'available_equipment_status' }, none)).toBe('scenario_management')
  })

  it('후보 이름은 지금 탭 줄 글 표 한 곳의 새 틀로 들고, 가장 긴 화면 이름 둘로도 짧은 글(60자) 안에 이름이 남는다', () => {
    expect(limitNotice(TEXTS, { label: '기준 정보', max: 10, pick: '시나리오 관리' })).toBe(
      '탭은 10개까지 엽니다 — 오래 안 본 「시나리오 관리」 탭을 닫고 「기준 정보」 화면을 열어 주세요.',
    )
    // 지금 화면 탭 이름 가운데 가장 긴 둘(합성 표본과 무관한 화면 선언 — Dynamic Capa · Capa Chatbot, 12자).
    const short = shortText(limitNotice(TEXTS, { label: 'Dynamic Capa', max: 10, pick: 'Capa Chatbot' }), 60)
    expect(short.length).toBeLessThanOrEqual(60)
    expect(short).toContain('「Capa Chatbot」')
    // 모듈 탭처럼 여는 화면 이름이 아주 길어도 후보 이름은 앞쪽이라 잘리지 않는다.
    const long = shortText(limitNotice(TEXTS, { label: 'DEMO 모듈 화면 이름이 아주 긴 경우 서른자', max: 10, pick: '표준 대비 재공 현황' }), 60)
    expect(long).toContain('「표준 대비 재공 현황」')
    // 새 글이 없는 옛 목록이면 지금 글로 물러선다.
    expect(limitNotice(BASE, { label: '기준 정보', max: 10, pick: '시나리오 관리' })).toBe(
      '탭은 10개까지 엽니다 — 「기준 정보」 화면을 열려면 안 쓰는 탭을 닫아 주세요.',
    )
  })

  it('같은 후보로 거듭 막히면 「×2」 한 칸, 후보가 바뀐 알림은 짧은 글이 달라 새 칸이 선다', () => {
    const alerts = createAlertsStore(false)
    const note = (pick: string) => {
      const text = limitNotice(TEXTS, { label: '기준 정보', max: 10, pick })
      return { code: 'TAB-01', kind: 'event' as const, level: 'action' as const, short: shortText(text, 60), full: text }
    }
    const page = { title: '필요 단축 일정', href: 'required_shortening' }
    alerts.getState().ingest([note('가용설비 현황')], page, 1000)
    alerts.getState().ingest([note('가용설비 현황')], page, 2000)
    expect(alerts.getState().rows.map((row) => row.n)).toEqual([2])
    expect(alerts.getState().toasts).toHaveLength(1)
    alerts.getState().ingest([note('시나리오 관리')], page, 3000)
    expect(alerts.getState().rows.map((row) => row.n)).toEqual([2, 1])
    expect(alerts.getState().toasts).toHaveLength(2)
  })
})
