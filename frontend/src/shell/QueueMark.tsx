// Purpose: 줄 차례 표지 — 보이는 화면 몫 받기가 길어지는 동안 무거운 계산 문 줄에서 이 탭의 차례(「줄 n번째」 — 글은 서버)를 머리 띠 회차 표지 자리 앞에 세운다(보드 7 (가)).
// 지금 앱에는 계산 줄이 없다(회차마다 바로 돈다) — 새 서버만 무거운 계산을 동시 상한 뒤 줄로 세우므로(api heavy_gate) 기다리는 사람에게 차례를 보인다.
// 받기가 RUN_DELAY_MS(회차 표지가 서는 때와 같은 0.5초)를 넘으면 그때부터 LINE_POLL_MS 마다 문에 묻고(`GET /gate/line` — 문이 스스로 답하는 가벼운 읽기),
// 받기가 끝나면 걷는다. 줄에 없거나(자리를 얻음 · 문이 열림) 묻기가 막히면 서지 않는다 — 문이 없는 서버(404)면 이 문서에서는 더 묻지 않는다.
import { useIsFetching } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { ApiError, getJson } from '../api/client.ts'
import { RUN_DELAY_MS } from './RunStatus.tsx'
import { screenOwns } from './ScreenHost.tsx'

/** 줄 차례를 다시 묻는 간격(ms). */
export const LINE_POLL_MS = 1_000

export type LineAnswer = { position: number; text: string | null }

let lineMissing = false

/** 시험 몫 — 「문 없는 서버」 기억을 지운다. */
export function forgetLineMissing(): void {
  lineMissing = false
}

export function QueueMark(props: { active: string }) {
  const reading = useIsFetching({ predicate: (query) => screenOwns(query.queryKey, props.active) }) > 0
  const [text, setText] = useState<string | null>(null)
  useEffect(() => {
    if (!reading || lineMissing) return
    let live = true
    let timer = 0
    const ask = async () => {
      try {
        const answer = await getJson<LineAnswer>('/gate/line')
        if (live) setText(answer.position > 0 ? answer.text : null)
      } catch (error) {
        if (error instanceof ApiError && error.status === 404) lineMissing = true
        if (live) setText(null)
      }
      if (live && !lineMissing) timer = window.setTimeout(() => void ask(), LINE_POLL_MS)
    }
    timer = window.setTimeout(() => void ask(), RUN_DELAY_MS)
    return () => {
      live = false
      window.clearTimeout(timer)
      setText(null)
    }
  }, [reading])
  if (!reading || !text) return null
  return (
    <output className="capa-queue-mark" data-testid="capa-queue-mark">
      {text}
    </output>
  )
}
