// Purpose: 시험 — 카드 목록 대표 미리보기 받기: 열기 전 · 닫힌 동안은 받지 않고, 카드 번호 · 주소마다 한 번만 받으며, 못 받은 장은 알리고 빈 칸, 새 표에서 빠진 줄 · 닫으면 받는 줄에서 빼고 객체 주소를 놓는다.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ThumbShelf, type PhotoLoader } from './thumbs.ts'

const settle = () => new Promise((resolve) => setTimeout(resolve, 0))

describe('대표 미리보기 받기', () => {
  const revoked: string[] = []
  beforeEach(() => {
    revoked.length = 0
    vi.stubGlobal('URL', Object.assign(Object.create(URL) as typeof URL, { revokeObjectURL: (url: string) => revoked.push(url) }))
  })
  afterEach(() => vi.unstubAllGlobals())

  it('열기 전에는 받지 않고, 연 뒤 그린 줄의 사진만 한 번씩 받아 객체 주소를 준다', async () => {
    const load = vi.fn<PhotoLoader>(async (path: string) => `blob:${path}`)
    const change = vi.fn<() => void>()
    const shelf = new ThumbShelf(load, change, vi.fn<() => void>())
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

  it('못 받은 장은 빈 칸으로 두고 알린다 — 같은 표에서는 다시 받지 않고, 새 표를 받으면 다시 받는다', async () => {
    const miss = vi.fn<() => void>()
    const change = vi.fn<() => void>()
    const load = vi.fn<PhotoLoader>(async () => null)
    const shelf = new ThumbShelf(load, change, miss)
    shelf.open()
    shelf.picture(5, '/improve/photos/5/2.t.jpg')
    await settle()
    expect(miss).toHaveBeenCalledTimes(1)
    expect(shelf.picture(5, '/improve/photos/5/2.t.jpg')).toBeNull()
    await settle()
    expect(load).toHaveBeenCalledTimes(1)
    // 새 표를 받으면(조건을 바꾸거나 같은 줄로 다시 읽음) 못 받은 장을 잊고 한 번 다시 그려 다시 받는다.
    const drawn = change.mock.calls.length
    shelf.keep([{ no: 5, thumb: '/improve/photos/5/2.t.jpg' }])
    expect(change.mock.calls.length).toBe(drawn + 1)
    expect(shelf.picture(5, '/improve/photos/5/2.t.jpg')).toBeNull()
    await settle()
    expect(load).toHaveBeenCalledTimes(2)
  })

  it('닫으면 받는 줄에서 빼고(걷기 신호) 쥔 객체 주소를 놓는다 — 닫은 뒤 온 답도 놓는다', async () => {
    let release: (url: string) => void = () => undefined
    const signals: AbortSignal[] = []
    const load = vi.fn<PhotoLoader>(
      (path: string, signal?: AbortSignal) =>
        new Promise<string | null>((resolve) => {
          if (signal) signals.push(signal)
          if (path.includes('/7/')) resolve('blob:seven')
          else release = resolve
        }),
    )
    const shelf = new ThumbShelf(load, vi.fn<() => void>(), vi.fn<() => void>())
    shelf.open()
    shelf.picture(7, '/improve/photos/7/1.t.jpg')
    shelf.picture(8, '/improve/photos/8/1.t.jpg')
    await settle()
    expect(shelf.picture(7, '/improve/photos/7/1.t.jpg')).toBe('blob:seven')
    shelf.close()
    expect(signals.map((signal) => signal.aborted)).toEqual([false, true])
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

  it('새 표에서 빠진 줄은 받기를 걷고 객체 주소를 놓는다 — 남은 줄은 다시 받지 않는다', async () => {
    const signals = new Map<string, AbortSignal>()
    const load = vi.fn<PhotoLoader>((path: string, signal?: AbortSignal) => {
      if (signal) signals.set(path, signal)
      return path.includes('/1/') ? Promise.resolve(`blob:${path}`) : new Promise<string | null>(() => undefined)
    })
    const shelf = new ThumbShelf(load, vi.fn<() => void>(), vi.fn<() => void>())
    shelf.open()
    shelf.picture(1, '/improve/photos/1/1.t.jpg')
    shelf.picture(2, '/improve/photos/2/1.t.jpg')
    shelf.picture(3, '/improve/photos/3/1.t.jpg')
    await settle()
    shelf.keep([
      { no: 1, thumb: '/improve/photos/1/1.t.jpg' },
      { no: 3, thumb: '/improve/photos/3/1.t.jpg' },
    ])
    expect(signals.get('/improve/photos/2/1.t.jpg')?.aborted).toBe(true)
    expect(signals.get('/improve/photos/3/1.t.jpg')?.aborted).toBe(false)
    shelf.keep([{ no: 3, thumb: '/improve/photos/3/1.t.jpg' }])
    expect(revoked).toEqual(['blob:/improve/photos/1/1.t.jpg'])
    expect(shelf.picture(3, '/improve/photos/3/1.t.jpg')).toBeNull()
    await settle()
    expect(load).toHaveBeenCalledTimes(3)
  })
})
