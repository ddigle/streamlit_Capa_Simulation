// Purpose: 시험 — 개선 보고 사진 책: 받음 · 없음(4xx · 그림으로 안 풀림) · 일시로 가르고, 인쇄 전 일시 장만 한 번 더 받으며, 빠진 장 · 닫을 때 받은 주소를 놓는다.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { PhotoGot } from '../../improve/api.ts'
import { PhotoBook, countCells, type PhotoFetch } from './photos.ts'

let revoked: string[] = []
beforeEach(() => {
  revoked = []
  vi.spyOn(URL, 'revokeObjectURL').mockImplementation((url: string) => {
    revoked.push(url)
  })
})
afterEach(() => vi.restoreAllMocks())

function book(answers: Record<string, PhotoGot[]>, bad: ReadonlySet<string> = new Set()) {
  const asked: string[] = []
  const fetchPhoto = vi.fn<PhotoFetch>(async (path) => {
    asked.push(path)
    const queue = answers[path] ?? []
    const missing: PhotoGot = { kind: 'missing' }
    return queue.length > 1 ? (queue.shift() ?? missing) : (queue[0] ?? missing)
  })
  const changed = vi.fn<() => void>()
  const made = new PhotoBook(fetchPhoto, async (url) => !bad.has(url), changed)
  return { made, asked, changed }
}

describe('사진 책', () => {
  it('받음 · 없음 · 일시 · 그림으로 안 풀림(없음 — 주소를 놓는다)', async () => {
    const { made, changed } = book(
      {
        '/a': [{ kind: 'got', url: 'blob:a' }],
        '/b': [{ kind: 'missing' }],
        '/c': [{ kind: 'later' }],
        '/d': [{ kind: 'got', url: 'blob:d' }],
      },
      new Set(['blob:d']),
    )
    made.keep(['/a', '/b', '/c', '/d'])
    expect([...made.snapshot().values()].every((cell) => cell.kind === 'wait')).toBe(true)
    await made.settle(false)
    const cells = made.snapshot()
    expect(['/a', '/b', '/c', '/d'].map((path) => cells.get(path)?.kind)).toEqual(['got', 'missing', 'later', 'missing'])
    expect(revoked).toEqual(['blob:d'])
    expect(countCells(cells, ['/a', '/b', '/c', '/d'], 'missing')).toBe(2)
    expect(changed).toHaveBeenCalled()
  })

  it('인쇄 전 settle(true) — 일시 장만 한 번 더 받는다', async () => {
    const { made, asked } = book({ '/a': [{ kind: 'got', url: 'blob:a' }], '/c': [{ kind: 'later' }, { kind: 'got', url: 'blob:c' }] })
    made.keep(['/a', '/c'])
    await made.settle(false)
    expect(made.snapshot().get('/c')?.kind).toBe('later')
    await made.settle(true)
    expect(made.snapshot().get('/c')).toEqual({ kind: 'got', url: 'blob:c' })
    expect(asked).toEqual(['/a', '/c', '/c'])
  })

  it('빠진 장 · 닫으면 받은 주소를 놓고, 닫은 뒤 온 답도 놓는다', async () => {
    let finish: (got: PhotoGot) => void = () => undefined
    const late = new Promise<PhotoGot>((resolve) => {
      finish = resolve
    })
    const fetchPhoto = vi.fn<PhotoFetch>(async (path) => (path === '/slow' ? late : { kind: 'got', url: `blob:${path}` }))
    const made = new PhotoBook(fetchPhoto, async () => true, () => undefined)
    made.keep(['/a', '/b', '/slow'])
    await Promise.resolve()
    await new Promise((resolve) => setTimeout(resolve, 0))
    made.keep(['/b', '/slow'])
    expect(revoked).toEqual(['blob:/a'])
    made.close()
    expect(revoked).toEqual(['blob:/a', 'blob:/b'])
    finish({ kind: 'got', url: 'blob:/slow' })
    await new Promise((resolve) => setTimeout(resolve, 0))
    expect(revoked).toEqual(['blob:/a', 'blob:/b', 'blob:/slow'])
    expect(made.snapshot().size).toBe(0)
    made.open()
    made.keep(['/a'])
    await made.settle(false)
    expect(made.snapshot().get('/a')?.kind).toBe('got')
  })

  it('받다 예외 · 걷힘은 일시', async () => {
    const made = new PhotoBook(
      vi.fn<PhotoFetch>(async (path) => {
        if (path === '/x') throw new Error('net')
        return { kind: 'aborted' }
      }),
      async () => true,
      () => undefined,
    )
    made.keep(['/x', '/y'])
    await made.settle(false)
    expect([made.snapshot().get('/x')?.kind, made.snapshot().get('/y')?.kind]).toEqual(['later', 'later'])
  })
})
