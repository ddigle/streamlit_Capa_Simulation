// Purpose: 시험 — 클립보드 쓰기 한 곳(보안 연결 아님 · writeText 없음 · 거절 · 예외는 fallback, 됨은 done 한 번).
import { afterEach, describe, expect, it } from 'vitest'
import { clipboardAvailable, writeClipboard } from './clipboard.ts'

function setClipboard(secure: boolean, clip: unknown) {
  Object.defineProperty(window, 'isSecureContext', { value: secure, configurable: true })
  Object.defineProperty(window.navigator, 'clipboard', { value: clip, configurable: true })
}

/** 부르고 done · fallback 가운데 처음 닿은 이름을 돌려준다(둘 다 한 번만 닿는지도 본다). */
async function run(text: string): Promise<string[]> {
  const seen: string[] = []
  await new Promise<void>((resolve) => {
    const mark = (name: string) => () => {
      seen.push(name)
      resolve()
    }
    writeClipboard(text, mark('done'), mark('fallback'))
  })
  await Promise.resolve()
  return seen
}

afterEach(() => {
  setClipboard(false, undefined)
})

describe('clipboardAvailable', () => {
  it('보안 연결이고 writeText 가 있을 때만 참', () => {
    setClipboard(true, { writeText: () => Promise.resolve() })
    expect(clipboardAvailable()).toBe(true)
    setClipboard(false, { writeText: () => Promise.resolve() })
    expect(clipboardAvailable()).toBe(false)
    setClipboard(true, undefined)
    expect(clipboardAvailable()).toBe(false)
    setClipboard(true, { writeText: 'x' })
    expect(clipboardAvailable()).toBe(false)
  })

  it('clipboard 를 읽다가 예외면 거짓', () => {
    Object.defineProperty(window, 'isSecureContext', { value: true, configurable: true })
    Object.defineProperty(window.navigator, 'clipboard', {
      get() {
        throw new Error('막힘')
      },
      configurable: true,
    })
    expect(clipboardAvailable()).toBe(false)
  })
})

describe('writeClipboard', () => {
  it('됨 → done, 넣은 글은 그대로', async () => {
    const wrote: string[] = []
    setClipboard(true, { writeText: (text: string) => (wrote.push(text), Promise.resolve()) })
    expect(await run('한 줄\n둘째 줄')).toEqual(['done'])
    expect(wrote).toEqual(['한 줄\n둘째 줄'])
  })

  it('보안 연결 아님 → fallback, writeText 를 부르지 않는다', async () => {
    const wrote: string[] = []
    setClipboard(false, { writeText: (text: string) => (wrote.push(text), Promise.resolve()) })
    expect(await run('글')).toEqual(['fallback'])
    expect(wrote).toEqual([])
  })

  it('writeText 없음 → fallback', async () => {
    setClipboard(true, {})
    expect(await run('글')).toEqual(['fallback'])
  })

  it('거절(약속이 깨짐) → fallback', async () => {
    setClipboard(true, { writeText: () => Promise.reject(new Error('거절')) })
    expect(await run('글')).toEqual(['fallback'])
  })

  it('writeText 가 곧바로 예외 → fallback', async () => {
    setClipboard(true, {
      writeText: () => {
        throw new Error('예외')
      },
    })
    expect(await run('글')).toEqual(['fallback'])
  })
})
