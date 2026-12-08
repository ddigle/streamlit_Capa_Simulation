// Purpose: 새 화면이 주소 뿌리에서 선다는 약속(장부 B9 · 아침 보드 9 (가) 「뿌리 그대로」)이 놓인 자리를 못박는다 — 사내 답이 「경로 있음」 이면 고칠 곳 목록이다.
// 빌드 바탕(vite base) · 창구 앞머리 · 바깥 틀이 짓는 같은 출처 주소 뿌리(api/root.ts) · 라우터 화면 경로 · 세션 띠 경로가 모두 뿌리 절대 주소다.
// 접두 밑(사내 WebIDE /proxy/<포트>/ 등)에서는 조각 주소(/assets/…)가 앞단 뿌리로 가 빈 화면이 된다 — 그때 이 목록을 함께 고친다.
import { describe, expect, it } from 'vitest'
import viteConfigText from '../../vite.config.ts?raw'
import { SCREENS } from '../router/links.gen.ts'
import { SESSION } from '../text/gen/session.ts'
import { API_PREFIX } from './client.ts'
import { APP_ROOT, appPath } from './root.ts'

describe('주소 뿌리', () => {
  it('빌드 바탕은 뿌리다', () => {
    expect(viteConfigText).toMatch(/\bbase: '\/',/)
  })

  it('창구 앞머리 · 바깥 틀 주소 뿌리 · 화면 경로 · 세션 띠 경로가 모두 뿌리 절대 주소다', () => {
    expect(API_PREFIX).toBe('/api/v1')
    expect(APP_ROOT).toBe('')
    expect(appPath('/auth/sso/login')).toBe('/auth/sso/login')
    expect(SCREENS.filter((screen) => !screen.path.startsWith('/')).map((screen) => screen.id)).toEqual([])
    expect(Object.values(SESSION.paths).filter((path) => !path.startsWith('/'))).toEqual([])
  })
})
