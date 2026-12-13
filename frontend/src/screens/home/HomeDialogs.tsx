// Purpose: HOME 팝업 둘 — 공정 필터(판정 대상 고르기 · 「선택 공정 적용」 을 눌러야 반영 · 닫으면 초안을 버림)와 주요공정 히트맵(프리셋을 고르면 곧바로 적용 · 닫힘).
// 지금 앱 팝업 호스트처럼 한 번에 하나(homeStore.openDialog). 여는 것만으로 HOME 을 다시 계산하지 않는다(UI-PRF-01).
// 공정 필터 재료는 여는 동안만 받는다(api/home_view.process_filter — 구역 · 최저 확보율 · 풍선 · 자동 갱신 · 계산 밖 · 그룹 단추).
// 주요공정 히트맵 프리셋은 열 때마다 다시 받는다(지금 팝업은 열 때 공용 프리셋을 다시 읽는다 — 남이 바꾼 이름이 옛 이름으로 남지 않게).
// 두 번째 열기부터는 받는 동안 앞서 받은 목록을 흐리게 먼저 보이고(0.3초 뒤 0.33 — 화면 낡음 흐림과 같은 표지) 받으면 갈아 끼운다
// (개편 reload-look (가)) — 흐린 목록은 aria-busy 이고 고르기를 받지 않는다(남이 바꿨을 낡은 이름을 적용하지 않게). 처음 열기는
// 앞 목록이 없어 「불러오는 중…」.
import { useId, useState, type ReactNode } from 'react'
import type { Source } from '../../api/queries.ts'
import { homeStore } from '../../state/home.ts'
import { sharedProcessStore } from '../../state/sharedProcess.ts'
import { Icon } from '../../ui/Icon.tsx'
import { Help as TipHelp, TipBubble, Tipped, useTip } from '../../ui/Tip.tsx'
import { MODAL_PROPS, useModal } from '../../ui/modal.ts'
import { staleMark } from '../../ui/stale.ts'
import { useKeyProcessPresets, useProcessFilter, type HomeView } from './api.ts'
import { applyDialogSelection, SCREEN, type PickerItem, type Presets, type ProcessFilter } from './types.ts'

function Modal(props: { open: boolean; title: string; icon: string; size: 'large' | 'small'; name: string; children: ReactNode }) {
  // 여닫기 · 초점 · 가림막 누름은 공용 팝업 거동(ui/modal.ts — 지금 st.dialog). 팝업은 HOME 뿌리의 낡음 흐림(data-stale='parts')을
  // 받지 않고(capa-stale-keep — 맏칸 팝업은 흐리지 않음 그대로), 안의 제 표지 칸(다시 여는 프리셋 목록)만 제대로 흐린다.
  const dialog = useModal(props.open)
  // 팝업 이름은 보이는 제목(h2)에서 읽는다(aria-labelledby — 팝업 이름 한 길).
  const titleId = useId()
  return (
    <dialog
      ref={dialog}
      className="capa-dialog capa-home-dialog capa-stale-keep"
      data-size={props.size}
      data-key={props.name}
      aria-labelledby={titleId}
      onClose={() => homeStore.getState().close()}
      {...MODAL_PROPS}
    >
      <header className="capa-dialog-head">
        <h2 id={titleId}>
          <Icon name={props.icon} /> {props.title}
        </h2>
        <button type="button" className="capa-button" aria-label="닫기" onClick={() => homeStore.getState().close()}>
          <Icon name="close" />
        </button>
      </header>
      <div className="capa-dialog-body">{props.open ? props.children : null}</div>
    </dialog>
  )
}

function tileIcon(enabled: boolean, marked: boolean): string {
  if (enabled) return 'check'
  return marked ? 'auto_mode' : 'remove'
}

/** 공정 타일 하나 — 누르면 켬 · 끔. 풍선은 지금 process_picker 제 풍선 꼴(타일 폭 · 위 6px · 여러 줄)이고 시계는 공용 풍선 부품
 *  'tile' 갈래(마우스만 — 앱 전체 지연 뒤 · 떼면 곧바로 닫힘 · 초점 · Esc 와 무관, 다시 그려도 마우스가 남으면 그대로). 닫힌 동안
 *  풍선 글은 그리지 않는다(지금 :hover::after 와 같음). */
function ProcessTile(props: { item: PickerItem; enabled: boolean; onToggle: () => void }) {
  const { item, enabled } = props
  const tip = useTip('start', { kind: 'tile' })
  return (
    <button
      type="button"
      className="capa-home-tile"
      data-kind={enabled ? 'primary' : 'secondary'}
      data-key={`home_bn_process_tile_${item.process}`}
      aria-pressed={enabled}
      onClick={props.onToggle}
      onPointerEnter={tip.handlers.onPointerEnter}
      onPointerLeave={tip.handlers.onPointerLeave}
    >
      <Icon name={tileIcon(enabled, item.mark !== null)} />
      <span className="capa-home-tile-label">{item.label}</span>
      {item.rate ? <span className="capa-home-tile-rate">{item.rate}</span> : null}
      {tip.open ? <TipBubble tip={tip} text={enabled ? item.tip_on : item.tip_off} className="capa-home-tile-tip" /> : null}
    </button>
  )
}

function ProcessPicker(props: { data: ProcessFilter; onApplied: () => void }) {
  const { data } = props
  const [draft, setDraft] = useState<string[]>(() => [...data.included])
  const options = new Set(data.options)
  const selected = new Set(draft.filter((process) => options.has(process)))
  const toggle = (process: string) =>
    setDraft((before) => (before.includes(process) ? before.filter((item) => item !== process) : [...before, process]))
  // 자동 갱신이 뺀 공정 가운데 지금 꺼져 있는 것(사람이 다시 켠 공정은 세지 않는다).
  const marked = data.items.filter((item) => item.mark && !selected.has(item.process))
  return (
    <div className="capa-home-picker" data-key="home_process_filter_body">
      {/* 지금 st.markdown(「**선택 n / m**」, help=…) — 글 뒤 물음표 ⓘ 에 Streamlit 풍선(공용 풍선 부품). */}
      <p className="capa-home-picker-head">
        <strong>
          선택 {selected.size} / {data.options.length}
        </strong>
        <TipHelp text={data.help} buttonClassName="capa-home-tip-mark capa-home-help" />
      </p>
      <div className="capa-home-picker-actions">
        {/* 지금 st.button(help=…) — 단추 풍선은 공용 풍선 부품. */}
        <Tipped text={data.apply_help} className="capa-home-tipped">
        <button
          type="button"
          className="capa-button capa-button-primary"
          data-key="dashboard_bottleneck_process_apply"
          onClick={() => {
            const next = applyDialogSelection(selected, data.options, data.applied)
            homeStore.getState().applyProcesses(next)
            // 좁힌 공정을 다른 화면 공용 공정 칸으로 복사만 한다(지금 publish_from_home — HOME 은 보내기만, 모두 켰으면 지움).
            sharedProcessStore.getState().publishFromHome(selected, data.options, data.labels)
            props.onApplied()
          }}
        >
          <Icon name="check" /> 선택 공정 적용
        </button>
        </Tipped>
        <button type="button" className="capa-button" data-key="dashboard_bottleneck_process_all_on" onClick={() => setDraft([...data.options])}>
          <Icon name="select_all" /> 전체 ON
        </button>
        <button type="button" className="capa-button" data-key="dashboard_bottleneck_process_all_off" onClick={() => setDraft([])}>
          <Icon name="deselect" /> 전체 OFF
        </button>
        <button type="button" className="capa-button" data-key="dashboard_bottleneck_process_restore" onClick={() => setDraft([...data.applied])}>
          <Icon name="undo" /> 적용값 복원
        </button>
      </div>
      {data.group_buttons.length ? (
        <div className="capa-home-picker-actions">
          {data.group_buttons.map((group, index) => {
            const button = (
              <button
                key={group.group}
                type="button"
                className="capa-button"
                data-key={`dashboard_bottleneck_process_group_${index}`}
                disabled={group.disabled}
                onClick={() => setDraft([...group.members])}
              >
                {group.group}
              </button>
            )
            // 잠긴 그룹 단추의 까닭(지금 st.button(disabled, help=…)) — 꺼진 단추는 감싼 칸이 마우스 · Tab 을 받는다(UI-INP-07).
            return group.help ? (
              <Tipped key={group.group} text={group.help} className="capa-home-tipped" focusable={group.disabled}>
                {button}
              </Tipped>
            ) : (
              button
            )
          })}
        </div>
      ) : null}
      {marked.length ? (
        <p className="capa-caption">
          공식버전 자동 갱신이 뺀 공정 {marked.length}개 · {marked.map((item) => `${item.label} ${item.mark ?? ''}`).join(' · ')}
        </p>
      ) : null}
      {data.no_shortfall ? <p className="capa-caption">{data.no_shortfall}</p> : null}
      {data.sections.map((section) => {
        const members = data.items.filter((item) => item.group === section.group)
        if (!members.length) return null
        return (
          <div key={section.group} className="capa-home-picker-group" data-group={section.group}>
            <p className="capa-home-picker-title">
              <strong>
                {section.title} · {members.length}
              </strong>
            </p>
            <div className="capa-home-tiles">
              {members.map((item: PickerItem) => (
                <ProcessTile key={item.process} item={item} enabled={selected.has(item.process)} onToggle={() => toggle(item.process)} />
              ))}
            </div>
          </div>
        )
      })}
    </div>
  )
}

export function ProcessFilterDialog(props: { open: boolean; source: Source; view: HomeView }) {
  const query = useProcessFilter(props.source, props.view, props.open)
  const data = query.data?.blocks[`${SCREEN}/process_filter`] as ProcessFilter | undefined
  return (
    <Modal open={props.open} title="공정 필터" icon="filter_alt" size="large" name="home_process_filter_dialog">
      {data ? (
        <ProcessPicker data={data} onApplied={() => homeStore.getState().close()} />
      ) : query.isError ? (
        <p className="capa-caption">공정 목록을 받지 못했습니다.</p>
      ) : (
        <p className="capa-caption">불러오는 중…</p>
      )}
    </Modal>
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
    <Modal open={props.open} title={presets?.title ?? '주요공정 히트맵'} icon="dataset" size="small" name="home_key_process_dialog">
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
    </Modal>
  )
}
