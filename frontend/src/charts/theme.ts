// Purpose: 그림 테마 = <html data-theme>. 바깥 틀이 테마를 바꾸면(새로고침 없이) 이 값을 따라 그림을 다시 받는다 — 서버가 색을 구우므로.
import { useSyncExternalStore } from 'react'
import type { Theme } from './types.ts'

export function documentTheme(): Theme {
  return document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light'
}

function subscribe(onChange: () => void): () => void {
  const observer = new MutationObserver(onChange)
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] })
  return () => observer.disconnect()
}

export function useDocumentTheme(): Theme {
  return useSyncExternalStore(subscribe, documentTheme, () => 'light')
}
