// Purpose: 개발용 경로 — /_dev/ 주소만 가르고, 모르는 이름은 목록을 그린다(화면 목록 · 라우터와 섞이지 않는다).
import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it } from 'vitest'
import { DEV_PAGES, devPageName, DevRoutes, isDevPath } from './DevRoutes.tsx'

afterEach(cleanup)

describe('개발용 경로', () => {
  it('/_dev/ 로 시작하는 주소만 가른다', () => {
    expect(isDevPath('/_dev/grid')).toBe(true)
    expect(isDevPath('/_dev/')).toBe(true)
    expect(isDevPath('/static_capa')).toBe(false)
    expect(isDevPath('/_devx')).toBe(false)
    expect(devPageName('/_dev/chart/')).toBe('chart')
  })

  it('편집 표 · 그림 · HOME 설정 시연과 공통 부품 견본이 있다', () => {
    expect(Object.keys(DEV_PAGES)).toEqual(expect.arrayContaining(['chart', 'grid', 'home_settings', 'kit']))
  })

  it('모르는 이름은 시연 목록을 그린다', () => {
    render(<DevRoutes pathname="/_dev/nope" />)
    const links = screen.getByTestId('capa-dev-index').querySelectorAll('a')
    expect([...links].map((link) => link.getAttribute('href'))).toEqual(Object.keys(DEV_PAGES).map((name) => `/_dev/${name}`))
  })
})
