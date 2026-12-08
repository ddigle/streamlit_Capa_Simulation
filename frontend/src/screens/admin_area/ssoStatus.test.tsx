// Purpose: 시험 — Admin 「통합인증 점검」 펼침이 서버 값 차례 그대로(복사 → 결론 → 환경변수 표 → 사실 줄 → 누계 → 사건 고리)이고, 캡션 마크다운을
// 글자로만 그리며, 「그 화면으로」 대상(sso_status)이 펼침을 여는지 본다.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { readScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import type { SsoSection } from './api.ts'
import { CaptionText, SsoPanel } from './SsoStatus.tsx'

const TABLE = (columns: string[], rows: (string | number | null)[][]) => ({
  columns: columns.map((name) => ({ name, label: name })),
  rows,
})

const SECTION: Extract<SsoSection, { visible: true }> = {
  visible: true,
  title: '통합인증 점검 · 켜짐',
  copy: '통합인증 점검 · 켜짐\n복사 글',
  conclusion: { kind: 'caption', text: '통합인증이 켜져 있습니다 — 로그인하고 접속 명단에 있는 사람만 앱에 들어옵니다.' },
  readiness: null,
  environment: { ...TABLE(['환경변수', '상태', '까닭'], [['DEMO_ENV', '있음', '']]), columns: [{ name: '환경변수', label: '환경변수', px: 220 }, { name: '상태', label: '상태', px: 70 }, { name: '까닭', label: '까닭', px: 620 }] },
  redirect: { text: '**redirect\\_uri** · https://capa.example.invalid/auth/callback', help: 'redirect\\_uri 는 포털 Endpoint URL 과 한 글자도 같아야 합니다.' },
  facts: ['`DEMO_ISSUER` · 있음', '**문지기** · 있음 · 잠금(`CAPA_SSO=required`) 아니오'],
  flow: { text: '**로그인 시작 · 돌아옴(기동 뒤 누계)** · 시작 0 · 돌아옴 0', help: '누계 풍선' },
  refresh: { text: '**로그인 갱신(기동 뒤 누계)** · 다시 발급 0', help: '갱신 풍선' },
  claims: '**마지막 로그인의 클레임 이름** · 아직 없음',
  events: { empty: null, caption: '최근 사건(새것 먼저)', table: TABLE(['시각', '사건', '사유 코드', '계정'], [['2026-12-09 08:00:00', 'login_fail', 'aud_mismatch', 'de***']]) },
  boot: null,
  denied: null,
  anonymous: null,
}

function mount(section = SECTION) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <SsoPanel section={section} />
    </QueryClientProvider>,
  )
}

afterEach(() => {
  cleanup()
  writeScreenValue('admin_area', 'expander.sso_status', false)
})

describe('통합인증 점검 펼침', () => {
  it('닫힌 펼침은 제목만 — 열면 지금 차례(복사 → 결론 → 표 → redirect → 사실 → 누계 → 클레임 → 사건)', () => {
    const view = mount()
    const head = view.container.querySelector('[data-key="sso_status"] .adm-expander-head') as HTMLButtonElement
    expect(head.textContent).toContain('통합인증 점검 · 켜짐')
    expect(view.container.querySelector('.adm-expander-body')).toBeNull()
    fireEvent.click(head)
    const body = view.container.querySelector('.adm-expander-body') as HTMLElement
    const keys = [...body.querySelectorAll('[data-key]')].map((node) => node.getAttribute('data-key'))
    expect(keys.filter((key) => key?.startsWith('sso_status_') || key?.startsWith('capa_diagnostic_copy'))).toEqual([
      'capa_diagnostic_copy_sso_status',
      'sso_status_conclusion',
      'sso_status_redirect',
      'sso_status_facts',
      'sso_status_flow',
      'sso_status_refresh',
      'sso_status_claims',
      'sso_status_events_caption',
    ])
    expect(body.textContent).toContain('aud_mismatch')
    expect(readScreenValue('admin_area', 'expander.sso_status', false)).toBe(true)
  })

  it('캡션 마크다운 — 굵게 · 코드 · 막은 구두점은 글자로, 「  \\n」 은 줄', () => {
    const view = render(<CaptionText text={'**redirect\\_uri** · a\\_b  \n`CAPA_SSO=required` 아니오'} />)
    expect(view.container.querySelector('strong')?.textContent).toBe('redirect_uri')
    expect(view.container.querySelector('code')?.textContent).toBe('CAPA_SSO=required')
    expect(view.container.querySelectorAll('.adm-caption-line')).toHaveLength(2)
    expect(view.container.textContent).toBe('redirect_uri · a_bCAPA_SSO=required 아니오')
  })

  it('막힘은 빨간 상자, 꺼짐(운영)은 열린 자물쇠 캡션 + 「켜면 막힐 문제」', () => {
    writeScreenValue('admin_area', 'expander.sso_status', true)
    const broken = mount({ ...SECTION, title: '통합인증 점검 · 막힘', conclusion: { kind: 'error', icon: 'gpp_bad', text: '통합인증 설정을 마치지 못했습니다' } })
    expect(broken.container.querySelector('.adm-notice[data-kind="error"]')?.textContent).toContain('통합인증 설정을 마치지 못했습니다')
    cleanup()
    const off = mount({
      ...SECTION,
      title: '통합인증 점검 · 꺼짐(운영)',
      conclusion: { kind: 'caption', icon: 'lock_open', text: '운영 서버인데 통합인증이 꺼져 있습니다', help: '켜는 법' },
      readiness: '**켜면 막힐 문제** · 없음',
      flow: null,
      refresh: null,
      claims: null,
    })
    const conclusion = off.container.querySelector('[data-key="sso_status_conclusion"]') as HTMLElement
    expect(conclusion.querySelector('.capa-icon')?.textContent).toBe('lock_open')
    expect(off.container.querySelector('[data-key="sso_status_readiness"]')?.textContent).toBe('켜면 막힐 문제 · 없음')
    expect(off.container.querySelector('[data-key="sso_status_flow"]')).toBeNull()
  })
})
