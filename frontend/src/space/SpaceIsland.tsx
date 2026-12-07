// Purpose: Space 편집기 섬 — 지금 editor.js 를 그대로 얹는 덮개.
// React 는 칸(div) 하나만 그리고 그 안(그림자 뿌리)은 손대지 않는다.
// 열쇠(key)가 바뀌면(층 · FAB · 보기 ↔ 편집) 부모가 새 섬을 세운다 — 지금 화면의 부품 열쇠와 같은 경계다.
// 숨길 때(<Activity hidden>) · StrictMode 가 다시 세울 때는 마지막 정리 함수를 부르고, 다시 보일 때 같은 칸에 기본 내보내기를
// 다시 부른다 — 편집기 상태(host.__sle: 배율 · 고른 것 · 편집)는 그 칸 DOM 에 매달려 있어 그대로 이어진다.
// React 판 켬 깃발(`reactFlags` — bridge.ts `IslandFlags`)은 기본 모듈 부르기(`loadEditorModule`)가 창구에서 한 번 받아 섬 data 에 얹는다.
import { useEffect, useRef, useState } from 'react'
import {
  IslandBridge,
  loadEditorModule,
  mountShell,
  type EditorAssets,
  type EditorData,
  type EditorModule,
  type IslandEvent,
  type ModuleLoader,
} from './bridge.ts'
import './island.css'

export type SpaceIslandProps = {
  islandKey: string
  assets: EditorAssets
  data: EditorData
  onEvent: (event: IslandEvent) => void
  /** 시험 · 다른 실행 환경이 모듈 부르기를 바꾼다(기본: 같은 출처 파일 모듈). */
  loadModule?: ModuleLoader
}

export function SpaceIsland(props: SpaceIslandProps) {
  const { islandKey, assets, data, onEvent } = props
  const loadModule = props.loadModule ?? loadEditorModule
  const hostRef = useRef<HTMLDivElement>(null)
  const rootRef = useRef<ShadowRoot | null>(null)
  const [bridge] = useState(() => new IslandBridge(islandKey))
  const [module, setModule] = useState<EditorModule | null>(null)
  const [failed, setFailed] = useState<string | null>(null)

  useEffect(() => {
    bridge.listen(onEvent)
  }, [bridge, onEvent])

  useEffect(() => {
    let live = true
    loadModule(assets).then(
      (loaded) => {
        if (live) setModule(() => loaded)
      },
      (error: unknown) => {
        console.error('BidiComponent Error', error)
        if (live) setFailed(error instanceof Error ? error.message : String(error))
      },
    )
    return () => {
      live = false
    }
  }, [assets, loadModule])

  useEffect(() => {
    const host = hostRef.current
    if (!host) return
    rootRef.current = mountShell(host, assets)
    bridge.revive()
    return () => bridge.dispose()
  }, [assets, bridge])

  useEffect(() => {
    const root = rootRef.current
    if (!module || !root) return
    bridge.run(module, root, data).catch((error: unknown) => {
      console.error('BidiComponent Error', error)
      setFailed(error instanceof Error ? error.message : String(error))
    })
  }, [bridge, module, data])

  return (
    <div className="capa-space-island" data-testid="capa-space-island" data-island-key={islandKey}>
      <div ref={hostRef} className="capa-space-island-host" />
      {failed !== null && (
        <div className="capa-space-island-error" role="alert">
          {failed}
        </div>
      )}
    </div>
  )
}
