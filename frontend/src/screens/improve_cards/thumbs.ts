// Purpose: 카드 목록 대표 미리보기 받기 — 표가 그린 줄의 사진만 카드 번호 · 주소마다 한 번 받아(동시 수 · 503 다시 받기는 사진 창구 몫) 객체 주소를 쥐고,
// 못 받은 장은 빈 칸으로 두고 알리며(새 표를 받으면 다시 받음), 새 표에서 빠진 줄은 받는 줄에서 빼고 놓고, 닫으면(화면을 떠남) 모두 걷고 쥔 객체 주소를 놓는다.

/** 사진 하나 받기 — 객체 주소(blob:) 또는 못 받음 null(improve/api loadPhoto 꼴). */
export type PhotoLoader = (path: string, signal?: AbortSignal) => Promise<string | null>

const keyOf = (no: number, path: string) => `${no}:${path}`

export class ThumbShelf {
  private readonly urls = new Map<string, string>()
  /** 받는 중인 장의 걷기 손잡이 — 못 받은 장도 열쇠는 남아(값 null) 다시 걸지 않는다. */
  private readonly asked = new Map<string, AbortController | null>()
  private shut = true

  constructor(
    private readonly load: PhotoLoader,
    /** 받은 장이 생겼거나 열고 닫혀 다시 그릴 때. */
    private readonly onChange: () => void,
    /** 한 장을 못 받았을 때. */
    private readonly onMiss: () => void,
  ) {}

  /** 그 카드 미리보기의 객체 주소 — 아직이면 받기를 걸고 null(그리는 중에 불려도 받기는 그 뒤에 시작한다). 닫힌 동안은 걸지 않는다. */
  picture(no: number, path: string | null): string | null {
    if (path === null || this.shut) return null
    const key = keyOf(no, path)
    const url = this.urls.get(key)
    if (url !== undefined) return url
    if (this.asked.has(key)) return null
    const controller = new AbortController()
    this.asked.set(key, controller)
    queueMicrotask(() => void this.fetch(key, path, controller))
    return null
  }

  /** 받기를 연다(화면이 선 뒤). */
  open(): void {
    if (!this.shut) return
    this.shut = false
    this.onChange()
  }

  /** 새 표를 받았을 때 — 빠진 줄의 받기는 걷고 쥔 객체 주소는 놓는다. 남은 줄 가운데 받은 장 · 받는 중인 장은 그대로, 못 받은 장은
   *  잊어 다시 그릴 때 다시 받는다(조건을 바꾸거나 다시 읽으면 다시 받음). */
  keep(rows: Iterable<{ no: number; thumb: string | null }>): void {
    const kept = new Set<string>()
    for (const row of rows) if (row.thumb !== null) kept.add(keyOf(row.no, row.thumb))
    let retry = false
    for (const key of [...this.asked.keys()]) {
      const missed = this.asked.get(key) === null && !this.urls.has(key)
      if (kept.has(key) && !missed) continue
      this.forget(key)
      if (missed && kept.has(key)) retry = true
    }
    // 남은 줄의 못 받은 장을 잊었으면 한 번 다시 그려 다시 받게 한다(같은 줄로 다시 읽은 때도).
    if (retry) this.onChange()
  }

  /** 닫는다 — 받는 줄에서 빼고, 쥔 객체 주소를 놓고, 다음에 열면 처음부터 받는다. */
  close(): void {
    for (const key of [...this.asked.keys()]) this.forget(key)
    this.shut = true
    this.onChange()
  }

  private forget(key: string): void {
    this.asked.get(key)?.abort()
    this.asked.delete(key)
    const url = this.urls.get(key)
    if (url !== undefined) URL.revokeObjectURL(url)
    this.urls.delete(key)
  }

  private async fetch(key: string, path: string, controller: AbortController): Promise<void> {
    const signal = controller.signal
    if (signal.aborted) return
    let url: string | null
    try {
      url = await this.load(path, signal)
    } catch {
      url = null
    }
    if (signal.aborted) {
      if (url !== null) URL.revokeObjectURL(url)
      return
    }
    this.asked.set(key, null)
    if (url === null) {
      this.onMiss()
      return
    }
    this.urls.set(key, url)
    this.onChange()
  }
}
