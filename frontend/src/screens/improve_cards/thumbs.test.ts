// Purpose: 시험 — 카드 목록 대표 미리보기 받기: 열기 전 · 닫힌 동안은 받지 않고, 카드 번호 · 주소마다 한 번만 받으며, 못 받은 장은 알리고 빈 칸, 닫으면 받는 줄에서 빼고 객체 주소를 놓는다.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ThumbShelf } from './thumbs.ts'

const settle = () => new Promise((resolve) => setTimeout(resolve, 0))

describe('대표 미리보기 받기', () => {
  const revoked: string[] = []
  beforeEach(() => {
    revoked.length = 0
    vi.stubGlobal('URL', Object.assign(Object.create(URL) as typeof URL, { revokeObjectURL: (url: string) => revoked.push(url) }))
  })
  afterEach(() => vi.unstubAllGlobals())

  it('열기 전에는 받지 않고, 연 뒤 그린 줄의 사진만 한 번씩 받아 객체 주소를 준다', async () => {
    const load = vi.fn(async (path: string) => `blob:${path}`)
    const change = vi.fn()
    const shelf = new ThumbShelf(load, change, vi.fn())
    expect(shelf.picture(3, '/improve/photos/3/1.t.jpg')).toBeNull()
    await settle()
    expect(load).not.toHaveBeenCalled()
    shelf.open()
    expect(change).toHaveBeenCalledTimes(1)
    expect(shelf.picture(3, '/improve/photos/3/1.t.jpg')).toBeNull()
    expect(shelf.picture(3, '/improve/photos/3/1.t.jpg')).toBeNull()
    expect(shelf.picture(4, null)).toBeNull()
    await settle()
    expect(load).toHaveBeenCalledTimes(1)
    expect(change).toHaveBeenCalledTimes(2)
    expect(shelf.picture(3, '/improve/photos/3/1.t.jpg')).toBe('blob:/improve/photos/3/1.t.jpg')
  })

  it('못 받은 장은 빈 칸으로 두고 알린다 — 같은 장을 다시 받지 않는다', async () => {
    const miss = vi.fn()
    const load = vi.fn(async () => null)
    const shelf = new ThumbShelf(load, vi.fn(), miss)
    shelf.open()
    shelf.picture(5, '/improve/photos/5/2.t.jpg')
    await settle()
    expect(miss).toHaveBeenCalledTimes(1)
    expect(shelf.picture(5, '/improve/photos/5/2.t.jpg')).toBeNull()
    await settle()
    expect(load).toHaveBeenCalledTimes(1)
  })

  it('닫으면 받는 줄에서 빼고(걷기 신호) 쥔 객체 주소를 놓는다 — 닫은 뒤 온 답도 놓는다', async () => {
    let release: (url: string) => void = () => undefined
    const signals: AbortSignal[] = []
    const load = vi.fn(
      (path: string, signal?: AbortSignal) =>
        new Promise<string | null>((resolve) => {
          if (signal) signals.push(signal)
          if (path.includes('/7/')) resolve('blob:seven')
          else release = resolve
        }),
    )
    const shelf = new ThumbShelf(load, vi.fn(), vi.fn())
    shelf.open()
    shelf.picture(7, '/improve/photos/7/1.t.jpg')
    shelf.picture(8, '/improve/photos/8/1.t.jpg')
    await settle()
    expect(shelf.picture(7, '/improve/photos/7/1.t.jpg')).toBe('blob:seven')
    shelf.close()
    expect(signals.every((signal) => signal.aborted)).toBe(true)
    expect(revoked).toEqual(['blob:seven'])
    release('blob:late')
    await settle()
    expect(revoked).toEqual(['blob:seven', 'blob:late'])
    // 닫힌 동안은 걸지 않고, 다시 열면 처음부터 받는다.
    expect(shelf.picture(7, '/improve/photos/7/1.t.jpg')).toBeNull()
    shelf.open()
    shelf.picture(7, '/improve/photos/7/1.t.jpg')
    await settle()
    expect(load).toHaveBeenCalledTimes(3)
  })
})
