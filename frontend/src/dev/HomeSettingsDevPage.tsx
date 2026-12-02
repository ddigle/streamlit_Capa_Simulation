// Purpose: 개발용 경로 /_dev/home_settings — 「HOME 설정」 상자 · 팝업을 HOME 화면(HOME 보기 갈래) 없이 세운다.
// 사이드바 칸 하나 · 본문 칸
// 하나의 틀에 상자를 꽂고, 질의로 고른다: ?theme=dark · ?open=<탭 번호> · ?past=0|1 · ?execution=0|1 · ?stopped=1. 머리 없는 브라우저
// 확인은 window.capaHomeSettingsHide(true|false) 로 상자 · 팝업을 <Activity hidden> 으로 숨겼다 되살려(화면 탭을 옮긴 꼴) 고친 칸이
// 남는지 본다.
import { Activity, useEffect, useState } from 'react'
import { useShellStatus } from '../api/queries.ts'
import { HomeSettingsBox, openHomeSettings } from '../screens/home_settings/index.tsx'
import { appStore } from '../state/app.ts'

declare global {
  interface Window {
    capaHomeSettingsHide?: (hidden: boolean) => void
  }
}

function flag(query: URLSearchParams, name: string, fallback: boolean): boolean {
  const raw = query.get(name)
  return raw === null ? fallback : raw === '1'
}

export default function HomeSettingsDevPage() {
  const query = new URLSearchParams(window.location.search)
  const [slot, setSlot] = useState<HTMLElement | null>(null)
  const [hidden, setHidden] = useState(false)
  const status = useShellStatus({ revision: null, period: null })
  const ready = status.data?.meta.period ?? null
  useEffect(() => {
    document.documentElement.setAttribute('data-theme', query.get('theme') === 'dark' ? 'dark' : 'light')
    window.capaHomeSettingsHide = setHidden
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  useEffect(() => {
    if (status.data?.meta.period) appStore.getState().resolve(status.data.meta.revision, status.data.meta.period)
  }, [status.data])
  useEffect(() => {
    const tab = query.get('open')
    if (ready && tab !== null) openHomeSettings(Number(tab))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready])
  const toggles = { past: flag(query, 'past', true), edp: flag(query, 'edp', false), execution: flag(query, 'execution', false) }
  return (
    <div data-testid="home-settings-dev" style={{ display: 'flex', flexWrap: 'wrap', minHeight: '100%' }}>
      <aside style={{ flex: '0 1 300px', minWidth: 0, padding: 12, display: 'grid', alignContent: 'start', gap: 8, background: 'var(--capa-surface-subtle)' }}>
        <div className="capa-sidebar-page-box" ref={setSlot} />
      </aside>
      <main style={{ flex: '1 1 300px', minWidth: 0, padding: 16 }}>
        <h1 className="capa-sr-only">HOME 설정 시연</h1>
        <button type="button" className="hs-button" data-testid="home-settings-dev-outside">
          다른 칸
        </button>
        <Activity mode={hidden ? 'hidden' : 'visible'}>
          {ready ? <HomeSettingsBox slot={slot} toggles={toggles} stopped={query.get('stopped') === '1'} /> : null}
        </Activity>
      </main>
    </div>
  )
}
