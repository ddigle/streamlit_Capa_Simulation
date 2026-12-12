// Purpose: 원천 CSV 올림(inspectCsv)이 파일 이름과 함께 파일 수정 시각(File.lastModified)을 질의에 싣는지 본다 — 리비전 메모의 원천 파일 기록.
import { afterEach, describe, expect, it, vi } from 'vitest'
import { inspectCsv } from './registerApi.ts'

function answering() {
  const fetcher = vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>(
    async () =>
      new Response(JSON.stringify({ data: { file_id: 'demo', file_name: 'DEMO_원천.csv', size: 3 } }), {
        status: 200,
        headers: { 'Content-Type': 'application/json', 'X-Capa-Api': '1' },
      }),
  )
  vi.stubGlobal('fetch', fetcher)
  return fetcher
}

function sentQuery(fetcher: ReturnType<typeof answering>): URLSearchParams {
  const target = String(fetcher.mock.calls[0]?.[0])
  return new URL(target, 'http://demo.invalid').searchParams
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('inspectCsv', () => {
  it('파일 이름과 수정 시각(밀리초)을 질의에 싣고 본문은 파일 그대로다', async () => {
    const fetcher = answering()
    // 2026-12-01 09:30:15 KST(합성 값).
    const file = new File(['a,b\n'], 'DEMO 원천 (1).csv', { type: 'text/csv', lastModified: 1796085015000 })

    await inspectCsv(file)

    const query = sentQuery(fetcher)
    expect(query.get('name')).toBe('DEMO 원천 (1).csv')
    expect(query.get('modified')).toBe('1796085015000')
    expect(fetcher.mock.calls[0]?.[1]?.body).toBe(file)
  })

  it('브라우저가 수정 시각을 주지 않으면(0 · 수 아님) 싣지 않는다 — 서버가 「모름」 으로 적는다', async () => {
    for (const lastModified of [0, Number.NaN]) {
      const fetcher = answering()
      const file = new File(['a,b\n'], 'DEMO.csv', { type: 'text/csv' })
      Object.defineProperty(file, 'lastModified', { value: lastModified })

      await inspectCsv(file)

      expect(sentQuery(fetcher).has('modified')).toBe(false)
      vi.unstubAllGlobals()
    }
  })
})
