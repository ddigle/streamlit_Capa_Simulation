// Purpose: Space 편집기 섬 — 지금 editor.js 를 그대로 얹는 덮개.
// React 는 칸(div) 하나만 그리고 그 안(그림자 뿌리)은 손대지 않는다.
// 열쇠(key)가 바뀌면(층 · FAB · 보기 ↔ 편집) 부모가 새 섬을 세운다 — 지금 화면의 부품 열쇠와 같은 경계다.
// 숨길 때(<Activity hidden>) · StrictMode 가 다시 세울 때는 마지막 정리 함수를 부르고, 다시 보일 때 같은 칸에 기본 내보내기를
// 다시 부른다 — 편집기 상태(host.__sle: 배율 · 고른 것 · 편집)는 그 칸 DOM 에 매달려 있어 그대로 이어진다.
// React 판 켬 깃발(`reactFlags` — bridge.ts `IslandFlags`)은 기본 모듈 부르기(`loadEditorModule`)가 창구에서 한 번 받아 섬 data 에 얹는다.
// 저장 줄 깃발(`saveRow`)이 켜진 섬에는 두 길을 더 둔다 — `lead` 는 칸(div)의 그림자 밖 아이(`slot="lead"`)로 그려 섬 보기 첫 줄
// 왼쪽 끝 칸에 비치고(그 키는 섬 도면 단축키가 받지 않는다), `commandRef` 는 저장 줄이 섬의 숨은 「적용」 · 「처음 상태로」 를
// 누르는 함수(그림자 뿌리 사건)를 받는다. 그 깃발은 `saveRow` 를 준 주인(저장 줄이 있는 화면)에게만 닿는다 — 주지 않은 주인의
// 섬은 깃발을 걷어 「적용」 · 「처음 상태로」 가 제자리에 서고, 준 주인의 섬은 창구 답과 상관없이(못 받았거나 빼고 줘도) 그 깃발을 얹는다(`withSaveRow`).
// `extra` 는 서버 부품 data 에 없는 칸을 주인이 섬 data 에 덧얹는 길이다 — 층 보기 「설비 찾기」 후보(`floorFind.ts`).
import { useEffect, useMemo, useRef, useState, type MutableRefObject, type ReactNode } from 'react'
import {
  ISLAND_COMMAND,
  IslandBridge,
  loadEditorModule,
  mountShell,
  withoutSaveRow,
  withSaveRow,
  type EditorAssets,
  type EditorData,
  type EditorModule,
  type IslandCommand,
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
  /** 섬 보기 첫 줄 왼쪽 끝 칸(`<slot name="lead">`)에 비칠 것 — 그림자 밖 아이라 화면 서식 · 사건이 그대로다. */
  lead?: ReactNode
  /** 저장 줄이 섬에 누름을 보내는 함수를 받는 자리(섬이 서 있는 동안만 채운다). */
  commandRef?: MutableRefObject<((act: IslandCommand) => void) | null>
  /** 저장 줄이 있는 주인인가 — 아니면 켬 깃발에서 `saveRow` 를 걷는다(기본 아님). */
  saveRow?: boolean
  /** 섬 data 에 덧얹을 칸(층 보기 「설비 찾기」 후보 등 — 서버 부품 data 에는 없는 것). 주는 쪽이 같은 값이면 같은 객체를 쥔다. */
  extra?: Readonly<Record<string, unknown>> | null
}

export function SpaceIsland(props: SpaceIslandProps) {
  const { islandKey, assets, onEvent, extra } = props
  const given = props.data
  const data = useMemo(() => (extra ? { ...given, ...extra } : given), [given, extra])
  const loadModule = props.loadModule ?? loadEditorModule
  const hostRef = useRef<HTMLDivElement>(null)
  const rootRef = useRef<ShadowRoot | null>(null)
  const [bridge] = useState(() => new IslandBridge(islandKey))
  const [loaded, setLoaded] = useState<EditorModule | null>(null)
  const [failed, setFailed] = useState<string | null>(null)
  const { commandRef } = props
  const hasRow = props.saveRow === true
  const module = useMemo(() => (loaded ? (hasRow ? withSaveRow(loaded) : withoutSaveRow(loaded)) : loaded), [loaded, hasRow])

  useEffect(() => {
    bridge.listen(onEvent)
  }, [bridge, onEvent])

  useEffect(() => {
    let live = true
    loadModule(assets).then(
      (got) => {
        if (live) setLoaded(() => got)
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
    if (!commandRef) return
    const send = (act: IslandCommand) => {
      rootRef.current?.dispatchEvent(new CustomEvent(ISLAND_COMMAND, { detail: { act } }))
    }
    commandRef.current = send
    return () => {
      if (commandRef.current === send) commandRef.current = null
    }
  }, [commandRef])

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
      <div ref={hostRef} className="capa-space-island-host">
        {props.lead ? (
          <span slot="lead" className="capa-space-lead st-widgets">
            {props.lead}
          </span>
        ) : null}
      </div>
      {failed !== null && (
        <div className="capa-space-island-error" role="alert">
          {failed}
        </div>
      )}
    </div>
  )
}
