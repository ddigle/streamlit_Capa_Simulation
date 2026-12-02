// Purpose: 새로고침 뒤 편집본 이어 쓰기 힌트 — 이 탭의 리비전 · 조회기간을 탭 저장소에 적고, 리비전을 세우기 전 첫 상태 요청에만 싣는다.
import { beforeEach, describe, expect, it } from 'vitest'
import { appStore } from './app.ts'
import { installResumeNote, RESUME_KEY, resumeQuery } from './resume.ts'

describe('새로고침 이어 쓰기 힌트', () => {
  beforeEach(() => {
    window.sessionStorage.clear()
    appStore.setState({ revision: null, period: null, resolved: false })
    installResumeNote()
  })

  it('적어 둔 것이 없는 첫 상태는 빈 resume 으로 이어 쓰기만 청한다', () => {
    expect(resumeQuery()).toEqual({ resume: '' })
  })

  it('세운 리비전 · 조회기간 · 불러오기 · 조회기간 적용을 차례로 적고, 세운 뒤에는 싣지 않는다', () => {
    appStore.getState().resolve('r1', [202601, 202612])
    expect(JSON.parse(window.sessionStorage.getItem(RESUME_KEY) ?? 'null')).toEqual({ revision: 'r1', period: [202601, 202612] })
    expect(resumeQuery()).toEqual({})
    appStore.getState().activate('r2', [202603, 202606])
    appStore.getState().setPeriod([202604, 202605])
    expect(JSON.parse(window.sessionStorage.getItem(RESUME_KEY) ?? 'null')).toEqual({ revision: 'r2', period: [202604, 202605] })
    // 새로고침 — 새 문서는 아직 리비전을 세우지 않았다.
    appStore.setState({ revision: null, period: null, resolved: false })
    expect(resumeQuery()).toEqual({ resume: 'revision:r2', resume_from: '202604', resume_to: '202605' })
  })

  it('공식버전이 없어 리비전 없이 세운 탭은 적지 않고, 꼴이 다른 값은 없는 것으로 읽는다', () => {
    appStore.getState().resolve(null, [202601, 202612])
    expect(window.sessionStorage.getItem(RESUME_KEY)).toBeNull()
    appStore.setState({ resolved: false })
    window.sessionStorage.setItem(RESUME_KEY, '{"revision": 3}')
    expect(resumeQuery()).toEqual({ resume: '' })
    window.sessionStorage.setItem(RESUME_KEY, '{"revision": "r9", "period": [1]}')
    expect(resumeQuery()).toEqual({ resume: 'revision:r9' })
  })
})
