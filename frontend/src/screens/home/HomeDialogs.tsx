// Purpose: HOME 팝업 둘 — 공정 필터(판정 대상 고르기 — 공용 공정 고르기 판, 「적용」 을 눌러야 반영 · 닫으면 초안을 버림)와 주요공정 히트맵(프리셋을 고르면 곧바로 적용 · 닫힘).
// 지금 앱 팝업 호스트처럼 한 번에 하나(homeStore.openDialog). 여는 것만으로 HOME 을 다시 계산하지 않는다(UI-PRF-01).
// 공정 필터 재료는 여는 동안만 받는다(api/home_view.process_filter — 구역 · 최저 확보율 · 풍선 · 자동 갱신 · 계산 밖 · 그룹 단추).
// 주요공정 히트맵 프리셋은 열 때마다 다시 받는다(지금 팝업은 열 때 공용 프리셋을 다시 읽는다 — 남이 바꾼 이름이 옛 이름으로 남지 않게).
// 두 번째 열기부터는 받는 동안 앞서 받은 목록을 흐리게 먼저 보이고(0.3초 뒤 0.33 — 화면 낡음 흐림과 같은 표지) 받으면 갈아 끼운다
// (개편 reload-look (가)) — 흐린 목록은 aria-busy 이고 고르기를 받지 않는다(남이 바꿨을 낡은 이름을 적용하지 않게). 처음 열기는
// 앞 목록이 없어 「불러오는 중…」.
import { useState } from 'react'
import type { Source } from '../../api/queries.ts'
import { homeStore } from '../../state/home.ts'
import { sharedProcessStore } from '../../state/sharedProcess.ts'
import { Dialog } from '../../ui/kit/Dialog.tsx'
import { ProcessPicker } from '../../ui/kit/ProcessPicker.tsx'
import { staleMark } from '../../ui/stale.ts'
import { useKeyProcessPresets, useProcessFilter, type HomeView } from './api.ts'
import { applyDialogSelection, SCREEN, type Presets, type ProcessFilter } from './types.ts'

// 팝업은 공용 팝업 부품(옛 겉 home) — HOME 뿌리의 낡음 흐림(data-stale='parts')을 받지 않고(capa-stale-keep — 맏칸 팝업은 흐리지 않음 그대로),
// 안의 제 표지 칸(다시 여는 프리셋 목록)만 제대로 흐린다.
const close = () => homeStore.getState().close()

/** 공정 필터 — B/N · 확보율 판정에 넣을 공정. 공용 공정 고르기 판(ui/kit/ProcessPicker)의 HOME 변형: 구역(확보 기준 미달 · 충족 · 확보율 없음) ·
 *  최저 확보율 · 타일 풍선 · 자동 갱신이 뺀 공정 표식 · 「전체 ON · OFF」 · 「적용값 복원」 · 라인 그룹 단추. */
export function ProcessFilterDialog(props: { open: boolean; source: Source; view: HomeView }) {
  const query = useProcessFilter(props.source, props.view, props.open)
  const data = query.data?.blocks[`${SCREEN}/process_filter`] as ProcessFilter | undefined
  const apply = (chosen: readonly string[]) => {
    if (!data) return
    const known = new Set(data.options)
    const selected = new Set(chosen.filter((process) => known.has(process)))
    homeStore.getState().applyProcesses(applyDialogSelection(selected, data.options, data.applied))
    // 좁힌 공정을 다른 화면 공용 공정 칸으로 복사만 한다(지금 publish_from_home — HOME 은 보내기만, 모두 켰으면 지움).
    sharedProcessStore.getState().publishFromHome(selected, data.options, data.labels)
  }
  return (
    <ProcessPicker
      open={props.open}
      waiting={data ? null : query.isError ? '공정 목록을 받지 못했습니다.' : '불러오는 중…'}
      options={(data?.items ?? []).map((item) => ({
        value: item.process,
        label: item.label,
        note: item.rate,
        marked: item.mark !== null,
        tips: { on: item.tip_on, off: item.tip_off },
      }))}
      selected={data?.included ?? []}
      // 「전체」 는 판정 대상을 모든 공정으로 되돌리고 닫는다 — 이미 모두면 잠긴다.
      clear={{ kind: 'outer', ready: data?.options.some((process) => !data.applied.includes(process)) ?? false, run: () => apply(data?.options ?? []) }}
      bulk={{ applied: data?.applied ?? [] }}
      presets={data?.group_buttons.map((group, index) => ({ key: String(index), label: group.group, values: group.members, why: group.disabled ? (group.help ?? '') : null }))}
      groups={data?.sections.map((section) => ({
        key: section.group,
        title: section.title,
        values: data.items.filter((item) => item.group === section.group).map((item) => item.process),
      }))}
      notes={(draft) => {
        // 자동 갱신이 뺀 공정 가운데 지금 꺼져 있는 것(사람이 다시 켠 공정은 세지 않는다).
        const marked = data?.items.filter((item) => item.mark && !draft.includes(item.process)) ?? []
        return [
          ...(marked.length ? [`공식버전 자동 갱신이 뺀 공정 ${marked.length}개 · ${marked.map((item) => `${item.label} ${item.mark ?? ''}`).join(' · ')}`] : []),
          ...(data?.no_shortfall ? [data.no_shortfall] : []),
        ]
      }}
      help={data?.help}
      applyHelp={data?.apply_help}
      resend
      onApply={apply}
      onClose={close}
      name="home_process_filter"
    />
  )
}

/** 열 때마다 하나씩 느는 수 — 프리셋 질의 키에 실어 여는 순간 새로 받게 한다(앞서 받은 목록을 다시 쓰지 않는다). 앞 그림의
 *  열림과 견줘 그리는 동안 바로 고친다(효과 안 setState 를 피하는 React 「앞 값 견줌」 꼴). */
function useOpenCount(open: boolean): number {
  const [held, setHeld] = useState({ open, count: open ? 1 : 0 })
  if (held.open !== open) {
    const next = { open, count: open ? held.count + 1 : held.count }
    setHeld(next)
    return next.count
  }
  return held.count
}

export function KeyProcessDialog(props: { open: boolean; source: Source; view: HomeView }) {
  const opened = useOpenCount(props.open)
  const query = useKeyProcessPresets(props.source, props.view, opened, props.open)
  const presets = query.data?.blocks[`${SCREEN}/key_process.presets`] as Presets | undefined
  // 앞서 받은 목록을 둔 채 다시 받는 중(두 번째 열기부터).
  const stale = staleMark(query)
  return (
    <Dialog
      look="home"
      size="sm"
      open={props.open}
      title={presets?.title ?? '주요공정 히트맵'}
      icon="dataset"
      onClose={close}
      name="home_key_process_dialog"
    >
      {query.isError ? (
        <p className="capa-caption">프리셋 목록을 받지 못했습니다.</p>
      ) : !presets ? (
        <p className="capa-caption">불러오는 중…</p>
      ) : (
        <div
          className="capa-home-radio"
          role="radiogroup"
          aria-label="프리셋"
          aria-busy={stale ? true : undefined}
          data-key="home_key_process_preset_pick"
          data-stale={stale}
        >
          {presets.items.map((item) => (
            <label key={item.name} className="capa-home-radio-item">
              <input
                type="radio"
                name="home_key_process_preset_pick"
                aria-label={item.name}
                checked={item.name === presets.applied}
                onChange={() => {
                  // 고르면 곧바로 적용하고 닫힌다 — 흐린 앞 목록은 받지 않는다(받은 뒤 새 이름으로).
                  if (stale) return
                  if (item.name !== presets.applied) homeStore.getState().setPreset(item.name)
                  homeStore.getState().close()
                }}
              />
              <span className="capa-home-radio-text">
                <span>{item.name}</span>
                <span className="capa-caption">{item.preview}</span>
              </span>
            </label>
          ))}
        </div>
      )}
    </Dialog>
  )
}
