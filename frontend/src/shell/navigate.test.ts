// Purpose: 시험 — 화면 링크는 옮기기 전에 탭 상한을 본다(지금 page_tabs — 상한이면 TAB-01 만, 주소를 쌓지 않음 · HOME 칸 → 공정 Capa 상세 · 질의를 실은 화면 안 링크 다섯).
import { afterEach, describe, expect, it } from 'vitest'
import { createShellStore, MAX_TABS } from '../state/shell.ts'
import { goToScreen } from '../screens/scenario_management/common.ts'
import { readScreenValue } from '../state/screenValues.ts'
import { mayOpen, navigateTo, openAddress, pathFor, setTabGate, targetOf } from './navigate.ts'

let release: (() => void) | null = null
afterEach(() => {
  release?.()
  release = null
  window.history.replaceState(null, '', '/')
})

function gateOn(store: ReturnType<typeof createShellStore>) {
  release = setTabGate((key) => {
    const state = store.getState()
    if (state.tabs.includes(key) || state.tabs.length < MAX_TABS) return true
    return state.open(key)
  })
}

describe('탭 상한 문', () => {
  it('상한이면 거짓 · refused 를 적고(TAB-01) 브라우저 기록을 쌓지 않는다', () => {
    const store = createShellStore('home')
    for (let index = 1; index < MAX_TABS; index += 1) store.getState().open(`screen_${index}`)
    gateOn(store)
    const before = window.history.length
    expect(mayOpen('process_capa_detail')).toBe(false)
    expect(store.getState().refused).toBe('process_capa_detail')
    navigateTo('process_capa_detail')
    expect(window.history.length).toBe(before)
    expect(window.location.pathname).toBe('/')
  })

  it('이미 연 탭 · 자리가 있으면 참 — 문이 없으면(바깥 틀 밖) 늘 참', () => {
    expect(mayOpen('process_capa_detail')).toBe(true)
    const store = createShellStore('home')
    gateOn(store)
    expect(mayOpen('process_capa_detail')).toBe(true)
    expect(store.getState().refused).toBeNull()
  })
})

describe('질의를 실은 화면 안 링크(가용설비 Gap · Space · 시나리오 관리 · 필요 단축 · Admin — 10차)', () => {
  function full() {
    const store = createShellStore('home')
    for (let index = 1; index < MAX_TABS; index += 1) store.getState().open(`screen_${index}`)
    gateOn(store)
    return store
  }

  it('주소의 탭 열쇠는 바깥 틀 탭 길과 같다(질의는 떼고 · 모르는 주소는 HOME)', () => {
    expect(targetOf('/process_capa_detail?process=Mold&month=202612&from=gap')).toBe('process_capa_detail')
    expect(targetOf('/required_shortening')).toBe('required_shortening')
    expect(targetOf('/')).toBe('home')
    expect(targetOf('/mod-demo_a-main')).toBe('mod-demo_a-main')
    expect(targetOf('/없는주소?x=1')).toBe('home')
    expect(targetOf('/community')).toBe('community')
    expect(pathFor('community')).toBe('/community')
  })

  it('상한이면 주소를 쌓지 않고 popstate 도 부르지 않는다(되돌림 없음) — TAB-01 은 refused 로', () => {
    const store = full()
    const before = window.history.length
    let pops = 0
    const onPop = () => {
      pops += 1
    }
    window.addEventListener('popstate', onPop)
    expect(openAddress('/process_capa_detail?process=Mold&month=202612&from=gap')).toBe(false)
    window.removeEventListener('popstate', onPop)
    expect(window.history.length).toBe(before)
    expect(window.location.pathname).toBe('/')
    expect(pops).toBe(0)
    expect(store.getState().refused).toBe('process_capa_detail')
  })

  it('열 수 있으면 질의째 주소를 쌓고 바깥 틀 손잡이(popstate)를 한 번 부른다', () => {
    const store = createShellStore('home')
    gateOn(store)
    let pops = 0
    const onPop = () => {
      pops += 1
    }
    window.addEventListener('popstate', onPop)
    expect(openAddress('/space_status?proc=Mold&target=1.1')).toBe(true)
    window.removeEventListener('popstate', onPop)
    expect(`${window.location.pathname}${window.location.search}`).toBe('/space_status?proc=Mold&target=1.1')
    expect(pops).toBe(1)
  })

  it('시나리오 관리 「그 화면으로」 는 상한이면 그 화면 값(open_tab)도 적지 않는다', () => {
    full()
    goToScreen('app_pages/reference_data.py', 'reference_data', { key: 'kind', value: 'UPEH', tab: true })
    expect(readScreenValue('reference_data', 'open_tab', null)).toBeNull()
    expect(window.location.pathname).toBe('/')
  })
})
