// Purpose: 서버 재시작 알림 판정(bootMark)이 지금 알림 칸 JS 의 bootChanged 와 같은 뜻인지 본다.
import { afterEach, describe, expect, it } from 'vitest'
import { BOOT_MARK_KEY, bootChanged } from './bootMark.ts'

afterEach(() => window.sessionStorage.removeItem(BOOT_MARK_KEY))

describe('bootChanged', () => {
  it('첫 표지는 적기만 하고 알리지 않는다', () => {
    expect(bootChanged('a')).toBe(false)
    expect(window.sessionStorage.getItem(BOOT_MARK_KEY)).toBe('a')
  })

  it('같은 프로세스의 표지는 알리지 않는다', () => {
    bootChanged('a')
    expect(bootChanged('a')).toBe(false)
  })

  it('앞 표지가 있고 다르면 한 번 알리고 새 표지를 적는다', () => {
    bootChanged('a')
    expect(bootChanged('b')).toBe(true)
    expect(bootChanged('b')).toBe(false)
    expect(window.sessionStorage.getItem(BOOT_MARK_KEY)).toBe('b')
  })

  it('표지가 없으면 거짓이고 적지 않는다', () => {
    expect(bootChanged(undefined)).toBe(false)
    expect(bootChanged('')).toBe(false)
    expect(window.sessionStorage.getItem(BOOT_MARK_KEY)).toBeNull()
  })
})
