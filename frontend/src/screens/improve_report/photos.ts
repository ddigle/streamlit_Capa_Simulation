// Purpose: 개선 보고 대표 사진 책 — 완료 카드의 전 · 후 미리보기를 받아(동시 2 장 · 503 한 번 다시 — fetchPhoto) 그림으로 풀리는지까지 보고 칸 상태(받음 · 없음 · 일시 · 받는 중)로 쥔다.
// 없음 = 404 등 4xx · 받았는데 그림으로 풀리지 않음(꼴 어긋남), 일시 = 그 밖 실패(503 다시 뒤 · 연결). 인쇄 전에는 일시 장만 한 번 더 받고 모두 끝나기를 기다린다.
// 받은 blob 주소는 책이 놓는다(빠진 장 · 닫을 때).
import type { PhotoGot } from '../../improve/api.ts'
import type { PhotoCell } from './sheet.ts'

export type PhotoFetch = (path: string, signal?: AbortSignal) => Promise<PhotoGot>
export type PhotoDecode = (url: string) => Promise<boolean>

/** 받은 blob 이 그림으로 풀리나(꼴 어긋남이면 거짓). */
export async function decodes(url: string): Promise<boolean> {
  const image = new Image()
  image.src = url
  try {
    await image.decode()
    return image.naturalWidth > 0
  } catch {
    return false
  }
}

export class PhotoBook {
  private cells = new Map<string, PhotoCell>()
  private jobs = new Map<string, Promise<void>>()
  private control = new AbortController()

  constructor(
    private readonly fetchPhoto: PhotoFetch,
    private readonly decode: PhotoDecode,
    private readonly changed: () => void,
  ) {}

  /** 화면에 다시 붙을 때(살려 둔 탭 · 두 번 그리기) — 걷은 책을 다시 연다. */
  open(): void {
    if (this.control.signal.aborted) this.control = new AbortController()
  }

  /** 지금 칸 상태(사본). */
  snapshot(): ReadonlyMap<string, PhotoCell> {
    return new Map(this.cells)
  }

  /** 이 장들만 둔다 — 새 장은 받기 시작하고 빠진 장은 놓는다. 바뀐 것이 있으면 알린다. */
  keep(paths: readonly string[]): void {
    const wanted = new Set(paths)
    let moved = false
    for (const [path, cell] of this.cells) {
      if (wanted.has(path)) continue
      release(cell)
      this.cells.delete(path)
      this.jobs.delete(path)
      moved = true
    }
    for (const path of paths) {
      if (this.cells.has(path)) continue
      this.load(path)
      moved = true
    }
    if (moved) this.changed()
  }

  /** 받는 중인 장이 모두 끝나기를 기다린다 — retry 면 일시 실패 장을 먼저 한 번 더 받는다. */
  async settle(retry: boolean): Promise<void> {
    if (retry) for (const [path, cell] of this.cells) if (cell.kind === 'later') this.load(path)
    while (this.jobs.size) await Promise.all([...this.jobs.values()])
  }

  /** 받기를 멈추고 받은 주소를 모두 놓는다. */
  close(): void {
    this.control.abort()
    for (const cell of this.cells.values()) release(cell)
    this.cells.clear()
    this.jobs.clear()
  }

  private load(path: string): void {
    this.cells.set(path, { kind: 'wait' })
    const signal = this.control.signal
    const job = this.receive(path, signal)
      .catch((): PhotoCell => ({ kind: 'later' }))
      .then((cell) => {
        if (this.jobs.get(path) !== job) {
          release(cell)
          return
        }
        this.jobs.delete(path)
        if (signal.aborted || !this.cells.has(path)) {
          release(cell)
          return
        }
        this.cells.set(path, cell)
        this.changed()
      })
    this.jobs.set(path, job)
  }

  private async receive(path: string, signal: AbortSignal): Promise<PhotoCell> {
    const got = await this.fetchPhoto(path, signal)
    if (got.kind === 'aborted') return { kind: 'later' }
    if (got.kind !== 'got') return { kind: got.kind }
    if (await this.decode(got.url)) return { kind: 'got', url: got.url }
    URL.revokeObjectURL(got.url)
    return { kind: 'missing' }
  }
}

function release(cell: PhotoCell): void {
  if (cell.kind === 'got') URL.revokeObjectURL(cell.url)
}

/** 칸 상태 수 — 경로들 가운데 그 상태인 장 수. */
export function countCells(cells: ReadonlyMap<string, PhotoCell>, paths: readonly string[], kind: PhotoCell['kind']): number {
  return paths.filter((path) => cells.get(path)?.kind === kind).length
}
