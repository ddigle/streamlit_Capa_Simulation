// Purpose: 입장 화면 섬 다리 — 지금 intro_summary 받은 값 JS 와 같은 규칙(같은 요약은 다시 넘기지 않음 · 받은 티저 본문은 창에 남김)과 모듈 부르기(같은 출처 주소 · 한 번만)를 본다.
// intro.js 장면 자체는 머리 없는 브라우저 확인(worklog entry_check.py) 몫이다.
import { afterEach, describe, expect, it, vi } from 'vitest'
import { deliverSummary, deliverTeaser, installRequests, introApi, startIntro, type IntroShell } from './intro.ts'

type Globals = Record<string, unknown>
const g = window as unknown as Globals

afterEach(() => {
  for (const name of ['__capaIntro', '__capaSummary', '__capaSummaryJson', '__capaTeaser', '__capaTeaserRequest', '__capaSummaryRefresh']) delete g[name]
})

const SHELL: IntroShell = {
  digest: 'abcd',
  module: '/intro/module/abcd.js',
  data: { brand: 'S.PKG CAPA' },
  label: { id: 'capa-brand-label', brand: '', subtitle: '', aria: '', waiting: '', icon: '', hint: '', css: { light: '', dark: '' } },
}

describe('입장 화면 섬 다리', () => {
  it('요약은 같은 글이면 다시 넘기지 않는다(워커 준비를 되풀이하지 않게)', () => {
    const setSummary = vi.fn<(payload: unknown) => void>()
    g['__capaIntro'] = { setSummary }
    expect(deliverSummary({ available: true, months: [1] })).toBe(true)
    expect(deliverSummary({ available: true, months: [1] })).toBe(false)
    expect(deliverSummary({ available: true, months: [2] })).toBe(true)
    expect(setSummary).toHaveBeenCalledTimes(2)
    expect(g['__capaSummary']).toEqual({ available: true, months: [2] })
  })

  it('intro.js 가 서기 전에 온 요약은 창에 두어 intro.js 가 시작할 때 읽게 한다', () => {
    expect(deliverSummary({ available: false, reason: '공식버전이 아직 없습니다.' })).toBe(true)
    expect(introApi()).toBeUndefined()
    expect(g['__capaSummary']).toEqual({ available: false, reason: '공식버전이 아직 없습니다.' })
  })

  it('티저 칸 — 한 번 받은 본문은 남기고 칸만 고친다', () => {
    const setTeaser = vi.fn<(state: unknown) => void>()
    g['__capaIntro'] = { setTeaser }
    deliverTeaser({ available: true })
    deliverTeaser({ available: true, html: '<html></html>' })
    deliverTeaser({ available: true })
    expect(g['__capaTeaser']).toEqual({ available: true, html: '<html></html>' })
    expect(setTeaser).toHaveBeenLastCalledWith({ available: true, html: '<html></html>' })
  })

  it('창 전역 부름 둘을 걸고 정리 때 걷는다', () => {
    const teaser = vi.fn<() => void>()
    const refresh = vi.fn<() => void>()
    const off = installRequests({ teaser, refresh })
    ;(g['__capaTeaserRequest'] as () => void)()
    ;(g['__capaSummaryRefresh'] as () => void)()
    expect(teaser).toHaveBeenCalledOnce()
    expect(refresh).toHaveBeenCalledOnce()
    off()
    expect(g['__capaTeaserRequest']).toBeUndefined()
  })

  it('모듈은 같은 출처 주소로 한 번 — 기본 내보내기를 data 로 부르고, 이미 선 탭에서는 다시 부르지 않는다', async () => {
    const run = vi.fn<(component: { data: Record<string, unknown> }) => void>((component) => {
      g['__capaIntro'] = { done: false, data: component.data }
    })
    const importer = vi.fn<(url: string) => Promise<unknown>>(async () => ({ default: run }))
    await startIntro(SHELL, importer)
    expect(importer).toHaveBeenCalledWith('/api/v1/intro/module/abcd.js')
    expect(run).toHaveBeenCalledWith({ data: { brand: 'S.PKG CAPA' } })
    await startIntro(SHELL, importer)
    expect(importer).toHaveBeenCalledOnce()
  })

  it('기본 내보내기가 없으면 실패를 돌려준다(앱은 덮개 없이 선다)', async () => {
    await expect(startIntro(SHELL, async () => ({}))).rejects.toThrow('default export')
  })
})
