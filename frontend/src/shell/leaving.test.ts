// Purpose: 시험 — 바깥 틀 떠나기 신호(announceLeaving)가 지금 leave.js 와 같은 이름(capa-leaving)의 창 사건을 쏘고, 지금 편집기 듣기(joinLeaving 꼴)가 그 자리에서 묶음을 곧바로 보낸다(12차 a03).
import { describe, expect, it, vi } from 'vitest'
import { LEAVING_EVENT, announceLeaving } from './navigate.ts'

const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as { readFileSync(path: string, encoding: 'utf8'): string }
const here = ((import.meta as { filename?: string }).filename ?? '').replace(/\\/g, '/')
const LEAVE_JS = `${here.slice(0, here.lastIndexOf('/frontend/src/'))}/src/capa_simulation/components/grid_shared_assets/leave.js`

describe('떠나기 신호(capa-leaving)', () => {
  it('이름은 지금 leave.js LEAVING_EVENT 글 그대로', () => {
    const source = fs.readFileSync(LEAVE_JS, 'utf8')
    expect(source).toContain(`const LEAVING_EVENT = '${LEAVING_EVENT}'`)
  })

  it('창 사건을 동기로 쏜다 — 듣는 편집기가 처리기 안에서 묶어 둔 칸 확인을 곧바로 보낸다(Space editor.js joinLeaving 꼴)', () => {
    const flush = vi.fn<() => void>()
    const onLeave = () => flush()
    window.addEventListener(LEAVING_EVENT, onLeave)
    announceLeaving()
    expect(flush).toHaveBeenCalledTimes(1)
    window.removeEventListener(LEAVING_EVENT, onLeave)
    announceLeaving()
    expect(flush).toHaveBeenCalledTimes(1)
  })
})
