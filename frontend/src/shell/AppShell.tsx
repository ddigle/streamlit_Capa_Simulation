// 바깥 틀 — 머리 띠 · 사이드바 · 탭 줄은 한 번만 서고, 본문에는 열린 탭마다 ScreenHost 하나를 둔다(지금 탭만 보임).
// 주소는 지금 앱 주소 그대로: 탭을 고르면 pushState, 뒤로 · 앞으로는 그 주소의 탭을 다시 고른다(상한 거름 뒤).
import { useCallback, useEffect, useState } from 'react'
import { useMe } from '../api/client.ts'
import { cleanSearch, HOME_SCREEN, parseLocation, screenOf, type Route } from '../router/router.ts'
import type { ScreenId } from '../router/links.gen.ts'
import { createShellStore, useShell, type ShellStore, type TabKey } from '../state/shell.ts'
import { HeaderBand } from './HeaderBand.tsx'
import { PageTabs } from './PageTabs.tsx'
import { ScreenHost } from './ScreenHost.tsx'
import { Sidebar } from './Sidebar.tsx'

function tabOf(route: Route): TabKey {
  if (route.kind === 'screen') return route.screen
  if (route.kind === 'module') return route.address
  return HOME_SCREEN
}

function isScreen(key: TabKey): key is ScreenId {
  return !key.startsWith('mod-')
}

function pathOf(key: TabKey): string {
  return isScreen(key) ? screenOf(key).path : `/${key}`
}

function labelOf(key: TabKey): string {
  return isScreen(key) ? screenOf(key).title : key
}

function firstTab(): TabKey {
  return tabOf(parseLocation(window.location.pathname, window.location.search))
}

export function AppShell(props: { store?: ShellStore }) {
  const [store] = useState(() => props.store ?? createShellStore(firstTab()))
  const tabs = useShell(store, (state) => state.tabs)
  const pinned = useShell(store, (state) => state.pinned)
  const active = useShell(store, (state) => state.active)
  const me = useMe()

  useEffect(() => {
    const { pathname, search, hash } = window.location
    const route = parseLocation(pathname, search)
    const cleaned = route.kind === 'unknown' ? '/' : `${pathname}${cleanSearch(search)}${hash}`
    if (cleaned !== `${pathname}${search}${hash}`) window.history.replaceState(null, '', cleaned)
    const onPop = () => {
      const key = tabOf(parseLocation(window.location.pathname, window.location.search))
      if (!store.getState().open(key)) window.history.replaceState(null, '', pathOf(store.getState().active))
    }
    window.addEventListener('popstate', onPop)
    return () => window.removeEventListener('popstate', onPop)
  }, [store])

  const go = useCallback(
    (key: TabKey) => {
      const before = store.getState().active
      if (!store.getState().open(key)) return
      if (key !== before) window.history.pushState(null, '', pathOf(key))
    },
    [store],
  )

  const close = useCallback(
    (key: TabKey) => {
      const before = store.getState().active
      store.getState().close(key)
      const after = store.getState().active
      if (after !== before) window.history.replaceState(null, '', pathOf(after))
    },
    [store],
  )

  const views = tabs.map((key) => ({ key, label: labelOf(key), pinned: pinned.includes(key) }))
  return (
    <div className="capa-shell" data-testid="capa-shell" data-grade={me.data?.grade}>
      <Sidebar active={active} onGo={go} />
      <div className="capa-shell-main">
        <HeaderBand />
        <PageTabs tabs={views} active={active} onGo={go} onClose={close} />
        <main className="capa-shell-body">
          {views.map((view) => (
            <ScreenHost key={view.key} tabKey={view.key} label={view.label} active={view.key === active}>
              {null}
            </ScreenHost>
          ))}
        </main>
      </div>
    </div>
  )
}
