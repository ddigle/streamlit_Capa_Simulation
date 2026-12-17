// Purpose: 카드 목록 대표 미리보기 받기 — 표가 그린 줄의 사진만 카드 번호 · 주소마다 한 번 받아(동시 수 · 503 다시 받기는 사진 창구 몫) 객체 주소를 쥐고,
// 못 받은 장은 빈 칸으로 두고 알리며, 닫으면(화면을 떠남 · 질의가 바뀜) 받는 줄에서 빼고 쥔 객체 주소를 놓는다.

/** 사진 하나 받기 — 객체 주소(blob:) 또는 못 받음 null(improve/api loadPhoto 꼴). */
export type PhotoLoader = (path: string, signal?: AbortSignal) => Promise<string | null>

export class ThumbShelf {
  private readonly urls = new Map<string, string>()
  private readonly asked = new Set<string>()
  private controller = new AbortController()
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
    const key = `${no}:${path}`
    const url = this.urls.get(key)
    if (url !== undefined) return url
    if (this.asked.has(key)) return null
    this.asked.add(key)
    const signal = this.controller.signal
    queueMicrotask(() => void this.fetch(key, path, signal))
    return null
  }

  /** 받기를 연다(화면이 선 뒤). */
  open(): void {
    if (!this.shut) return
    this.shut = false
    this.onChange()
  }

  /** 닫는다 — 받는 줄에서 빼고, 쥔 객체 주소를 놓고, 다음에 열면 처음부터 받는다. */
  close(): void {
    this.controller.abort()
    this.controller = new AbortController()
    for (const url of this.urls.values()) URL.revokeObjectURL(url)
    this.urls.clear()
    this.asked.clear()
    this.shut = true
    this.onChange()
  }

  private async fetch(key: string, path: string, signal: AbortSignal): Promise<void> {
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
    if (url === null) {
      this.onMiss()
      return
    }
    this.urls.set(key, url)
    this.onChange()
  }
}
