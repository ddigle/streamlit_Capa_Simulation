// Purpose: 따라하기 가이드 옆 창 — 지금 page_guide 툴바 버튼처럼 이름 · 폭 · 오른쪽 끝 자리로 열고, 있는 창은 다시 읽지 않으며, 막히면 거짓.
import { describe, expect, it, vi } from 'vitest'
import { openGuideWindow } from './guideWindow.ts'

const RULE = { window: 'capa-guide', width: 520 }

function host(opened: Partial<Window> | null) {
  const open = vi.fn<(url?: string, target?: string, features?: string) => Window | null>(() => opened as Window | null)
  const fake = {
    open,
    document: { baseURI: 'http://127.0.0.1:8759/available_equipment_status' },
    screen: { availWidth: 1920, availHeight: 1080, availLeft: 0, availTop: 0 },
  } as unknown as Window
  return { fake, open }
}

describe('openGuideWindow', () => {
  it('새 빈 창을 같은 이름 · 폭 · 화면 오른쪽 끝으로 열어 가이드 주소로 보낸다', () => {
    const replace = vi.fn<(url: string) => void>()
    const focus = vi.fn<() => void>()
    const { fake, open } = host({ location: { href: 'about:blank', replace } as unknown as Location, focus })
    expect(openGuideWindow('/app/static/guides/howto/lob.html', RULE, fake)).toBe(true)
    expect(open).toHaveBeenCalledWith('', 'capa-guide', 'popup=yes,width=520,height=1056,left=1400,top=0')
    expect(replace).toHaveBeenCalledWith('http://127.0.0.1:8759/app/static/guides/howto/lob.html')
    expect(focus).toHaveBeenCalled()
  })

  it('같은 가이드가 이미 열린 창이면 다시 읽지 않고 앞으로 부른다(보던 단계가 남는다)', () => {
    const replace = vi.fn<(url: string) => void>()
    const { fake } = host({
      location: { href: 'http://127.0.0.1:8759/app/static/guides/howto/lob.html#t3', replace } as unknown as Location,
      focus: vi.fn<() => void>(),
    })
    expect(openGuideWindow('/app/static/guides/howto/lob.html', RULE, fake)).toBe(true)
    expect(replace).not.toHaveBeenCalled()
  })

  it('가이드가 없거나 팝업이 막히면 거짓 — 부르는 쪽이 md 대화상자를 연다', () => {
    const { fake, open } = host(null)
    expect(openGuideWindow(null, RULE, fake)).toBe(false)
    expect(open).not.toHaveBeenCalled()
    expect(openGuideWindow('/app/static/guides/howto/lob.html', undefined, fake)).toBe(false)
    expect(openGuideWindow('/app/static/guides/howto/lob.html', RULE, fake)).toBe(false)
  })
})
