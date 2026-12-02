// HOME 사이드바 몫 — 조회 조건 패널 안 칸 둘(공정 필터 · 주요공정 히트맵, 지금 page_condition_slot 0 · 1)과 「LOB 표시 조건」
// 카드(주요 Case 칩 · 라인 그룹 줄 · 토글 일곱 · 제품별 비중 단위). 글 · 잠금 · 칠함은 서버 덩이 그대로이고, 누르면 브라우저 값만
// 바꾼다(토글 · 판정 대상 · 리비전) — 화면이 그 값으로 다시 받는다. 「HOME 설정」 상자와 팝업은 설정 갈래 몫이다.
import { useEffect } from 'react'
import { SidebarCard, SidebarPageCondition } from '../../shell/slots.tsx'
import { homeStore, useHome } from '../../state/home.ts'
import { sharedProcessStore } from '../../state/sharedProcess.ts'
import { CASES_TAB, openHomeSettings } from '../home_settings/state.ts'
import { Icon } from '../../ui/Icon.tsx'
import { applyDialogSelection, SCREEN, type ChipField, type LineClass, type PageField, type ViewCard } from './types.ts'

function ConditionField(props: { field: PageField; onOpen?: (() => void) | undefined }) {
  const { field } = props
  return (
    <div className="capa-condition" data-slug={field.slug}>
      <div className="capa-condition-name">
        <span>{field.name}</span>
        {field.status ? <span className="capa-condition-status">{field.status.text}</span> : null}
      </div>
      <button
        type="button"
        className="capa-condition-field"
        data-key={field.key}
        disabled={field.disabled || !props.onOpen}
        title={field.help ?? field.value}
        onClick={props.onOpen}
      >
        <Icon name={field.icon} />
        <span className="capa-condition-value">{field.value}</span>
        <Icon name="unfold_more" className="capa-condition-chevron" />
      </button>
    </div>
  )
}

export function HomeConditionFields(props: { fields: PageField[]; locked: boolean }) {
  const open = (slug: PageField['slug']) => homeStore.getState().open(slug === 'process_filter' ? 'process_filter' : 'key_process')
  return (
    <SidebarPageCondition>
      {props.fields.map((field) => (
        <ConditionField key={field.slug} field={field} onOpen={props.locked ? undefined : () => open(field.slug)} />
      ))}
    </SidebarPageCondition>
  )
}

function Chips(props: { field: ChipField; onPress: (target: [string, string]) => void }) {
  return (
    <div className="capa-pill-field" data-key="home_main_case_field">
      <div className="capa-pill-name" data-key="condition_name_main_case">
        <span>{props.field.name}</span>
        {props.field.status ? <span className="capa-pill-status">{props.field.status}</span> : null}
      </div>
      <div className="capa-pill-row" data-key="home_main_case_chips">
        {props.field.items.map((chip) => (
          <button
            key={chip.key}
            type="button"
            className="capa-pill"
            data-key={chip.key}
            data-kind={chip.painted ? 'primary' : 'secondary'}
            data-dashed={chip.dashed || undefined}
            disabled={chip.disabled}
            title={chip.help}
            onClick={() => {
              if (chip.target) {
                // 칠한 칩(이미 보는 Case)을 다시 눌러도 편집이 없으면 아무것도 하지 않는다 — 다시 불러오면 조회기간 · 공정 필터가
                // 리비전 프리셋으로 돌아간다.
                if (!chip.painted) props.onPress(chip.target)
              } else if (chip.dashed) {
                // 미지정 칩 — 「HOME 설정」 팝업의 비교 · 주요 Case 탭을 그 Case 칸 강조로 연다(설정 갈래 이음매).
                const caseNo = /case(\d+)$/.exec(chip.key)?.[1]
                openHomeSettings(CASES_TAB, caseNo ? Number(caseNo) : undefined)
              }
            }}
          >
            {chip.text}
          </button>
        ))}
      </div>
    </div>
  )
}

function LineClassRow(props: { row: LineClass }) {
  const { row } = props
  const base = useHome((state) => state.lineClassBase)
  const include = useHome((state) => state.include)
  const painted = row.items.some((item) => item.painted)
  // 칠한 단추가 없는 회차는 기준값을 지운다(팝업으로 다른 공정을 적용했거나 시나리오 · 조회기간이 바뀌어 맞지 않으면 낡은
  // 기준값으로 돌아가지 않게). 멈춘 회차는 이번 선택지를 몰라 건드리지 않는다.
  // 새 응답(row)이 올 때만 본다 — 누른 직후 앞 응답이 남아 있는 동안 막 적은 기준값을 지우지 않게.
  useEffect(() => {
    const held = homeStore.getState().lineClassBase
    if (!row.items.some((item) => item.painted) && !row.stopped && held) homeStore.getState().setLineClassBase(null)
  }, [row])
  const press = (index: number) => {
    const item = row.items[index]
    if (!item || row.stopped) return
    const store = homeStore.getState()
    const current = include ?? row.applied
    if (item.painted) {
      // 칠한 단추를 다시 누르면 기준값을 이번 선택지와 맞대 적용하고 기준값을 지운다(없거나 비면 전체 공정).
      const held = new Set(base ?? [])
      const restored = row.options.filter((process) => held.has(process))
      const chosen = restored.length ? restored : row.options
      store.setLineClassBase(null)
      store.applyProcesses(applyDialogSelection(chosen, row.options, current))
      sharedProcessStore.getState().publishFromHome(chosen, row.options)
      return
    }
    // 칠한 단추가 없을 때 누르면 그 순간의 판정 대상을 기준값으로 기억한다 — 칠한 채 다른 그룹을 누르면 처음 것 그대로.
    store.setLineClassBase(painted && base ? base : row.applied)
    store.applyProcesses(applyDialogSelection(item.members, row.options, current))
    // 라인 그룹 단추도 「선택 공정 적용」 과 한 길이다 — 좁힌 공정을 공용 공정 칸으로 복사만 한다(지금 apply_process_selection).
    sharedProcessStore.getState().publishFromHome(item.members, row.options)
  }
  return (
    <div className="capa-pill-field" data-key="home_line_class_field">
      <div className="capa-pill-name" data-key="condition_name_line_class">
        <span>{row.name}</span>
      </div>
      <div className="capa-pill-row" data-key="home_line_class_row" data-columns={row.columns ?? undefined}>
        {row.items.map((item, index) => (
          <button
            key={item.group}
            type="button"
            className="capa-pill"
            data-key={`home_line_class_group_${index}`}
            data-kind={item.painted ? 'primary' : 'secondary'}
            disabled={item.disabled}
            title={item.help ?? undefined}
            onClick={() => press(index)}
          >
            {item.group}
          </button>
        ))}
      </div>
    </div>
  )
}

function Toggle(props: { label: string; checked: boolean; disabled: boolean; help: string | null; name: string; onChange: (value: boolean) => void }) {
  return (
    <label className="capa-toggle" data-key={props.name} data-disabled={props.disabled || undefined} title={props.help ?? undefined}>
      <input
        type="checkbox"
        role="switch"
        aria-checked={props.checked}
        checked={props.checked}
        disabled={props.disabled}
        onChange={(event) => props.onChange(event.currentTarget.checked)}
      />
      <span className="capa-toggle-track" aria-hidden="true">
        <span className="capa-toggle-thumb" />
      </span>
      <span className="capa-toggle-label">{props.label}</span>
    </label>
  )
}

export function HomeViewCard(props: { card: ViewCard; onCase: (target: [string, string]) => void }) {
  const { card } = props
  const toggles = useHome((state) => state.toggles)
  const basis = useHome((state) => state.basis)
  const chosen = basis ?? card.toggles.basis.value
  return (
    <SidebarCard screen={SCREEN} name="home" label={card.label} icon={card.icon} defaultOpen>
      <div className="capa-home-card" data-key="condition_card_body_home">
        {card.chips ? <Chips field={card.chips} onPress={props.onCase} /> : null}
        {card.line_class ? <LineClassRow row={card.line_class} /> : null}
        {card.toggles.items.map((item) => (
          <Toggle
            key={item.key}
            name={item.key}
            label={item.label}
            // 켠 값은 이 탭의 값이 먼저다(서버 값은 그 값으로 지은 결과).
            checked={toggles[item.key]}
            disabled={item.disabled}
            help={item.help}
            onChange={(value) => homeStore.getState().setToggle(item.key, value)}
          />
        ))}
        <fieldset className="capa-segmented-field" data-key="home_product_share_basis">
          <legend className="capa-segmented-label">{card.toggles.basis.label}</legend>
          <div className="capa-segmented">
            {card.toggles.basis.options.map((option) => (
              <button
                key={option}
                type="button"
                aria-pressed={option === chosen}
                className="capa-segment"
                data-active={option === chosen || undefined}
                onClick={() => homeStore.getState().setBasis(option)}
              >
                {option}
              </button>
            ))}
          </div>
        </fieldset>
      </div>
    </SidebarCard>
  )
}
