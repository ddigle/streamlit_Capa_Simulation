// Purpose: 시험 — 화면 오류 멈춤 판.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ScreenHost } from './ScreenHost.tsx'
import { StopPanelView, failureOf, type StopPanelText } from './StopPanel.tsx'

const TEXT: StopPanelText = {
  headline: '이 화면에 오류가 났습니다 — 다른 화면은 그대로 쓸 수 있습니다',
  icon: 'error',
  retry: '다시 시도',
  contact: { prefix: '문의', email: 'demo@example.com' },
  reference: '참고 ABCD1234 · 2026-12-02 07:00 UTC · TypeError',
  ref: 'ABCD1234',
  fold: {
    label: '개발자용 진단',
    copy: '복사',
    copyTitle: '이 펼침의 글을 통째로 복사',
    copied: '복사했습니다',
    manual: 'Ctrl+C 로 복사하세요',
    text: '머리\n\n참고 ABCD1234',
    body: '참고 ABCD1234\n\n화면 · 데모',
  },
}

/** 판의 차례 — 띠 · 주 단추 · 문의 줄 · 참고 줄 · 접힌 진단(지금 test_stop_panel 의 _shape 와 같은 낱말). */
function shape(root: HTMLElement): string[] {
  const out: string[] = []
  root.querySelectorAll('.st-alert, .st-button, .st-caption, .st-expander').forEach((node) => {
    if (node.classList.contains('st-alert')) out.push('band')
    else if (node.classList.contains('st-button')) out.push('primary')
    else if (node.classList.contains('st-expander')) out.push('fold')
    else if ((node.textContent ?? '').startsWith('문의 ')) out.push('contact')
    else if ((node.textContent ?? '').startsWith('참고 ')) out.push('reference')
  })
  return out
}

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('화면 오류 멈춤 판', () => {
  it('띠 → 주 단추 → 문의 줄 → 참고 줄 → 접힌 진단 차례이고 메일은 링크다', () => {
    const view = render(<StopPanelView text={TEXT} onRetry={() => undefined} />)
    expect(shape(view.container)).toEqual(['band', 'primary', 'contact', 'reference', 'fold'])
    const mail = view.container.querySelector('a.capa-stop-contact')
    expect(mail?.getAttribute('href')).toBe('mailto:demo@example.com')
    // 접힌 진단은 접힌 채 선다.
    expect(view.container.querySelector('.st-expander-body')?.hasAttribute('hidden')).toBe(true)
  })

  it('개발자 몫이 아니면 접힌 진단 · 메일이 없으면 문의 줄이 없다', () => {
    const view = render(<StopPanelView text={{ ...TEXT, fold: null, contact: null }} onRetry={() => undefined} />)
    expect(shape(view.container)).toEqual(['band', 'primary', 'reference'])
  })

  it('부품 차례는 「in 부품」 줄로 가까운 것부터 12줄', () => {
    const stack = Array.from({ length: 15 }, (_, i) => `    at Part${i} (http://x/assets/a.js:1:${i})`).join('\n')
    const failure = failureOf('home', new TypeError('DEMO 값 없음\n둘째 줄'), stack)
    expect(failure).toMatchObject({ screen: 'home', kind: 'TypeError', message: 'DEMO 값 없음' })
    expect(failure.frames).toHaveLength(12)
    expect(failure.frames[0]).toBe('in Part0')
  })
})

function Boom(props: { armed: boolean }) {
  if (props.armed) throw new TypeError('DEMO 넘어짐')
  return <p>다시 섰다</p>
}

function Host() {
  const [armed, setArmed] = useState(true)
  const [client] = useState(() => new QueryClient())
  return (
    <QueryClientProvider client={client}>
      <button type="button" onClick={() => setArmed(false)}>
        고침
      </button>
      <ScreenHost tabKey="demo_screen" label="데모" active>
        <Boom armed={armed} />
      </ScreenHost>
    </QueryClientProvider>
  )
}

describe('오류 울타리', () => {
  it('넘어진 화면은 서버에 한 번 적고 판을 세우며, 「다시 시도」 가 그 화면만 다시 그린다', async () => {
    const calls: unknown[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn(async (_url: string, init: RequestInit) => {
        calls.push(JSON.parse(String(init.body)))
        return new Response(JSON.stringify({ data: TEXT, alerts: [], versions: {} }), {
          status: 200,
          headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
        })
      }),
    )
    const quiet = vi.spyOn(console, 'error').mockImplementation(() => undefined)
    render(<Host />)
    await waitFor(() => expect(screen.getByText(TEXT.reference)).toBeTruthy())
    expect(calls).toHaveLength(1)
    expect(calls[0]).toMatchObject({ screen: 'demo_screen', kind: 'TypeError', message: 'DEMO 넘어짐' })
    fireEvent.click(screen.getByText('고침'))
    fireEvent.click(screen.getByText('다시 시도'))
    expect(screen.getByText('다시 섰다')).toBeTruthy()
    quiet.mockRestore()
  })
})
