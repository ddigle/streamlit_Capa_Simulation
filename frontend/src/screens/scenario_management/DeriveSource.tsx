// Purpose: 파생 저장(월 머지 · 부대공정 얹기)의 원본 고르기 — 역할(베이스 · 덧붙일 · 바탕)마다 시나리오 · 리비전 상자 둘과 지금 render_source_selector 의 씨앗 규칙(올라와 있는 리비전을 따라 다시 섬).
// 목록 · 리비전 · 씨앗은 연도 Shift 원본 창구(`/scenario-mgmt/shift/sources`)를 역할마다 같이 쓴다 — 지금 화면도 역할 이름만 다른 한 상자다.
import { useEffect } from 'react'
import { useShiftSources } from '../../api/scenarioMgmt.ts'
import { useApp } from '../../state/app.ts'
import { useScreenValue } from '../../state/screenValues.ts'
import { Select } from '../../ui/stlike/stlike.tsx'
import { SCREEN } from './common.ts'

/** 역할 · 시나리오마다 적어 두는 고름 — 고른 리비전(`picked` — 아직 없으면 null)과 마지막으로 씨앗으로 넣은 올라와 있는 리비전(`mark`). */
export type SeedState = { picked: string | null; mark: string | null }
export const EMPTY_SEED: SeedState = { picked: null, mark: null }

/** 지금 render_source_selector 의 씨앗 규칙. 올라와 있는 리비전(`active` — 이 시나리오의 리비전일 때만)이 있으면, 아직 고르지 않았거나
 *  적어 둔 씨앗과 다르면(사이드바 불러오기 · 저장으로 바뀜) 그 리비전으로 다시 선다 — 일부러 고른 리비전은 활성이 그대로인 동안 남는다.
 *  다른 시나리오가 올라와 있으면 씨앗 표지만 버린다(고른 것은 그대로). */
export function followSeed(state: SeedState, active: string | null): SeedState {
  if (active === null) return state.mark === null ? state : { picked: state.picked, mark: null }
  if (state.picked === null || state.mark !== active) return { picked: active, mark: active }
  return state
}

/** 상자에 설 리비전 — 고른 것이 목록에 있으면 그것, 아니면 첫 리비전(지금 prune_choice 기본값). */
export function chosenRevision(state: SeedState, ids: readonly string[]): string | null {
  if (state.picked !== null && ids.includes(state.picked)) return state.picked
  return ids[0] ?? null
}

export type DeriveSource = {
  role: string
  scenario: string | null
  revision: string | null
  scenarios: { id: string; name: string }[]
  revisions: { id: string; label: string }[]
  setScenario: (value: string) => void
  setRevision: (value: string) => void
}

/** 한 역할의 원본 고름(화면 값 칸 `<역할>_scenario` · `<역할>_seed_<시나리오>`). */
export function useDeriveSource(role: string): DeriveSource {
  const loaded = useApp((state) => state.revision)
  const [picked, setScenario] = useScreenValue<string | null>(SCREEN, `${role}_scenario`, null)
  const listed = useShiftSources({ revision: loaded, period: null }, picked, true)
  const scenarios = listed.data?.scenarios ?? []
  // 그 사이 보관 · 삭제된 시나리오는 비운다(지금 prune_choice).
  const scenario = picked !== null && scenarios.some((item) => item.id === picked) ? picked : null
  const fresh = Boolean(listed.data) && !listed.isPlaceholderData && scenario !== null
  const revisions = fresh ? (listed.data?.revisions ?? []) : []
  const [seed, setSeed] = useScreenValue<SeedState>(SCREEN, `${role}_seed_${scenario ?? ''}`, EMPTY_SEED)
  const ids = revisions.map((item) => item.id)
  const active = loaded !== null && ids.includes(loaded) ? loaded : null
  useEffect(() => {
    if (!fresh) return
    const next = followSeed(seed, active)
    if (next !== seed) setSeed(next)
  }, [fresh, seed, active, setSeed])
  const settled = fresh ? followSeed(seed, active) : seed
  return {
    role,
    scenario,
    revision: fresh ? chosenRevision(settled, ids) : null,
    scenarios,
    revisions,
    setScenario,
    setRevision: (value: string) => setSeed({ picked: value, mark: settled.mark }),
  }
}

/** 시나리오 · 리비전 상자 둘(지금 「{역할} 시나리오」 · 「{역할} 리비전」). */
export function SourceBoxes(props: { source: DeriveSource; texts: Record<string, string>; textKey: string }) {
  const { source, texts, textKey } = props
  return (
    <div className="smg-derive-source" data-key={`${source.role}_source`}>
      <Select
        label={texts[`${textKey}_scenario`] ?? ''}
        options={source.scenarios.map((item) => ({ value: item.id, label: item.name }))}
        value={source.scenario}
        placeholder={texts.source_placeholder}
        onChange={source.setScenario}
        name={`${source.role}_scenario`}
      />
      {source.scenario ? (
        <Select
          label={texts[`${textKey}_revision`] ?? ''}
          options={source.revisions.map((item) => ({ value: item.id, label: item.label }))}
          value={source.revision}
          help={texts.source_revision_help}
          onChange={source.setRevision}
          name={`${source.role}_revision`}
        />
      ) : null}
    </div>
  )
}
