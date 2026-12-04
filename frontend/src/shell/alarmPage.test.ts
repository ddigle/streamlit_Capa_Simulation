// Purpose: 시험 — 바깥 틀이 넣는 알림(쌍 옮김 · 껍데기 상태 · 사이드바 팝업 · 표 도구 막대 · 없는 화면)이 지금 보는 화면 이름 · 주소를 달아 Alarm 화면 거르기에 남는다(지금 alerts.note_page · current_page — D3).
import { afterEach, describe, expect, it } from 'vitest'
import { alarmPages, createAlertsStore, currentPage, NO_FILTER, notePage, visibleRows } from '../state/alerts.ts'
import { alarmPage } from './AppShell.tsx'

const MANIFEST = {
  screens: [
    { id: 'home', href: '', tab_label: 'HOME' },
    { id: 'available_equipment_status', href: 'available_equipment_status', tab_label: '가용설비 현황' },
  ],
} as unknown as Parameters<typeof alarmPage>[0]

afterEach(() => notePage({ title: '', href: '' }))

describe('알림 줄의 화면 칸 — 바깥 틀 알림(D3)', () => {
  it('화면은 탭 이름 · 주소, 모듈 화면은 그 탭 이름 · 주소다(지금 note_page(tab_label, url_path))', () => {
    expect(alarmPage(MANIFEST, 'available_equipment_status')).toEqual({ title: '가용설비 현황', href: 'available_equipment_status' })
    expect(alarmPage(MANIFEST, 'home')).toEqual({ title: 'HOME', href: '' })
    expect(alarmPage(MANIFEST, 'mod-demo_ok-main', '데모 화면')).toEqual({ title: '데모 화면', href: 'mod-demo_ok-main' })
    // 껍데기 목록의 첫 화면(href 'home' · default)도 알림 주소는 빈 글 — 지금 HOME 의 url_path.
    const real = { screens: [{ id: 'home', href: 'home', default: true, tab_label: 'HOME' }] } as unknown as Parameters<typeof alarmPage>[0]
    expect(alarmPage(real, 'home')).toEqual({ title: 'HOME', href: '' })
  })

  it('지금 화면을 적은 뒤 바깥 틀이 넣은 알림은 그 화면에 달려 화면 거르기에 남고, 서버가 실은 화면 칸은 그대로 이긴다', () => {
    const store = createAlertsStore(false)
    notePage({ title: '가용설비 현황', href: 'available_equipment_status' })
    store.getState().ingest(
      [
        { id: 'sb14', code: 'SB-14', kind: 'event', level: 'action', short: '설비 일정을 옮겼습니다', full: '설비 일정을 옮겼습니다' },
        { id: 'fl01', code: 'FL-01', kind: 'event', level: 'info', short: '불러왔습니다', full: '불러왔습니다', page: 'HOME', href: '' },
      ],
      currentPage(),
      1000,
    )
    const rows = store.getState().rows
    expect(rows.map((row) => [row.code, row.page, row.href])).toEqual([
      ['SB-14', '가용설비 현황', 'available_equipment_status'],
      ['FL-01', 'HOME', ''],
    ])
    expect(alarmPages(rows)).toEqual(['HOME', '가용설비 현황'])
    expect(visibleRows(rows, { ...NO_FILTER, page: '가용설비 현황' }).map((row) => row.code)).toEqual(['SB-14'])
  })
})
