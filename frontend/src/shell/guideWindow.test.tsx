// Purpose: 따라하기 가이드 옆 창 — 지금 page_guide 툴바 Guide 와 같은 창 이름 · 모양 · 다시 읽지 않음 · 막히면 대화상자, 「설정 사전」 숨은 단추.
import { cleanup, render } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { GuideSettingsTrigger } from './GuideDialog.tsx'
import { guideWindowFeatures, openGuideWindow, type GuideHost } from './guideWindow.ts'

afterEach(cleanup)

const SPEC = { window: 'capa-guide', width: 520 }
const WIDE = { availWidth: 1440, availHeight: 900, availTop: 0, availLeft: 0 }

/** 가짜 창 하나 — 지금 주소(읽기가 막히면 다른 출처) · 바꾼 주소 · 앞으로 부름을 적는다. */
function fakeWindow(href: string | null) {
  const replaced: string[] = []
  const location = {
    get href() {
      if (href === null) throw new DOMException('다른 출처', 'SecurityError')
      return href
    },
    replace: (url: string) => replaced.push(url),
  }
  return { location, focus: vi.fn<() => void>(), replaced } as unknown as Window & { replaced: string[]; focus: ReturnType<typeof vi.fn> }
}

type FakeHost = GuideHost & { open: ReturnType<typeof vi.fn<(url?: string, name?: string, features?: string) => Window | null>> }

function fakeHost(opened: (Window | null)[], screen = WIDE): FakeHost {
  const open = vi.fn<(url?: string, name?: string, features?: string) => Window | null>(() => opened.shift() ?? null)
  return { open, document: { baseURI: 'http://127.0.0.1:8796/load_conversion' }, screen } as unknown as FakeHost
}

describe('따라하기 가이드 옆 창', () => {
  it('창 모양은 화면 오른쪽 끝 · 높이 화면 − 24 — 좁은 화면이면 왼쪽 0, 낮은 화면이면 480', () => {
    expect(guideWindowFeatures(WIDE, 520)).toBe('popup=yes,width=520,height=876,left=920,top=0')
    expect(guideWindowFeatures({ availWidth: 390, availHeight: 844 }, 520)).toBe('popup=yes,width=520,height=820,left=0,top=0')
    expect(guideWindowFeatures({ availWidth: 1920, availHeight: 400, availLeft: 1920, availTop: 10 }, 520)).toBe(
      'popup=yes,width=520,height=480,left=3320,top=10',
    )
  })

  it('새 창은 빈 주소 · 이름으로 열어 돌려받은 뒤 문서 기준으로 푼 가이드 주소로 보낸다', () => {
    const win = fakeWindow('about:blank')
    const host = fakeHost([win])
    expect(openGuideWindow('/app/static/guides/howto/lob.html', SPEC, host)).toBe(true)
    expect(host.open).toHaveBeenCalledTimes(1)
    expect(host.open).toHaveBeenCalledWith('', 'capa-guide', 'popup=yes,width=520,height=876,left=920,top=0')
    expect(win.replaced).toEqual(['http://127.0.0.1:8796/app/static/guides/howto/lob.html'])
    expect(win.focus).toHaveBeenCalled()
  })

  it('같은 가이드가 열려 있으면 다시 읽지 않는다 — 보던 단계(#과업:단계)가 남는다', () => {
    const win = fakeWindow('http://127.0.0.1:8796/app/static/guides/howto/lob.html#bn_drill:2')
    const host = fakeHost([win])
    expect(openGuideWindow('/app/static/guides/howto/lob.html', SPEC, host)).toBe(true)
    expect(win.replaced).toEqual([])
    expect(win.focus).toHaveBeenCalled()
  })

  it('다른 화면의 가이드면 같은 창을 그 가이드로 보낸다', () => {
    const win = fakeWindow('http://127.0.0.1:8796/app/static/guides/howto/lob.html#bn_drill:2')
    const host = fakeHost([win])
    expect(openGuideWindow('/app/static/guides/howto/process_capa_detail.html', SPEC, host)).toBe(true)
    expect(win.replaced).toEqual(['http://127.0.0.1:8796/app/static/guides/howto/process_capa_detail.html'])
  })

  it('주소를 읽지 못하는 창(다른 출처)이면 가이드 주소로 다시 연다', () => {
    const foreign = fakeWindow(null)
    const fresh = fakeWindow('http://127.0.0.1:8796/app/static/guides/howto/lob.html')
    const host = fakeHost([foreign, fresh])
    expect(openGuideWindow('/app/static/guides/howto/lob.html', SPEC, host)).toBe(true)
    expect(host.open).toHaveBeenLastCalledWith(
      'http://127.0.0.1:8796/app/static/guides/howto/lob.html',
      'capa-guide',
      'popup=yes,width=520,height=876,left=920,top=0',
    )
    expect(fresh.focus).toHaveBeenCalled()
  })

  it('가이드가 없거나 팝업이 막히면 false — 부르는 쪽이 md 대화상자로 간다', () => {
    const host = fakeHost([])
    expect(openGuideWindow(null, SPEC, host)).toBe(false)
    expect(openGuideWindow('', SPEC, host)).toBe(false)
    expect(host.open).not.toHaveBeenCalled()
    expect(openGuideWindow('/app/static/guides/howto/lob.html', SPEC, host)).toBe(false)
    const throwing = fakeHost([])
    throwing.open.mockImplementation(() => {
      throw new Error('막힘')
    })
    expect(openGuideWindow('/app/static/guides/howto/lob.html', SPEC, throwing)).toBe(false)
  })
})

describe('「설정 사전」 숨은 단추', () => {
  it('옆 창이 찾는 선택자로 숨어 서고, 그 창의 누름(detail 1 click)이 md 대화상자를 연다', () => {
    const onOpen = vi.fn<() => void>()
    render(<GuideSettingsTrigger onOpen={onOpen} />)
    // 가이드 틀(template.html)의 DICT_TRIGGER — 지금 page_guide.TRIGGER_SELECTOR 사본.
    const trigger = document.querySelector<HTMLButtonElement>('.st-key-page_guide_trigger button')
    expect(trigger).not.toBeNull()
    expect(trigger?.closest('[hidden]')).not.toBeNull()
    expect(trigger?.tabIndex).toBe(-1)
    // 보이는 Guide 단추(data-key=page_guide_trigger)와 겹치지 않는다.
    expect(document.querySelectorAll('[data-key=page_guide_trigger]').length).toBe(0)
    trigger?.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, detail: 1 }))
    expect(onOpen).toHaveBeenCalledTimes(1)
  })
})
