// Purpose: HOME 사이드바 몫 — 조회 조건 패널 안 칸 둘(공정 필터 · 주요공정 히트맵, 지금 page_condition_slot 0 · 1)과 「LOB 표시 조건」 카드(주요 Case 칩 · 라인 그룹 줄 · 토글 여섯 · 계획 세부수량 거르기 둘 · 제품별 비중 단위).
// 글 · 잠금 · 칠함은 서버 덩이 그대로이고, 누르면 브라우저 값만
// 바꾼다(토글 · 판정 대상 · 리비전) — 화면이 그 값으로 다시 받는다. 「HOME 설정」 상자와 팝업은 설정 갈래 몫이다.
import { useEffect, useState, type ReactNode } from 'react'
import { SidebarCard, SidebarPageCondition } from '../../shell/slots.tsx'
import { homeStore, useHome } from '../../state/home.ts'
import { sharedProcessStore } from '../../state/sharedProcess.ts'
import { Icon } from '../../ui/Icon.tsx'
import { Help as TipHelp, TipBubble, Tipped, useTip } from '../../ui/Tip.tsx'
import {
  applyDialogSelection,
  SCREEN,
  type Chip,
  type ChipField,
  type LineClass,
  type PageField,
  type PlanFiltersBlock,
  type ViewCard,
} from './types.ts'

function ConditionField(props: { field: PageField; onOpen?: (() => void) | undefined; stale?: 'true' | undefined }) {
  const { field } = props
  // 값 칸 글은 말줄임 한 줄 — 전체 글은 값 글자의 브라우저 title(지금 st.button 라벨 칸의 title 과 같은 자리 · 같은 글).
  const button = (
    <button type="button" className="capa-condition-field" data-key={field.key} disabled={field.disabled || !props.onOpen} onClick={props.onOpen}>
      <Icon name={field.icon} />
      <span className="capa-condition-value" title={field.value}>
        {field.value}
      </span>
      <Icon name="unfold_more" className="capa-condition-chevron" />
    </button>
  )
  return (
    <div className="capa-condition" data-slug={field.slug} data-stale={props.stale}>
      <div className="capa-condition-name">
        <span>{field.name}</span>
        {field.status ? <span className="capa-condition-status">{field.status.text}</span> : null}
      </div>
      {props.field.help ? (
        // 잠긴 칸의 까닭(지금 condition_field help= — st.button 풍선)은 공용 풍선 부품 — 꺼진 단추는 감싼 칸이 마우스 · Tab 을 받는다.
        <Tipped text={props.field.help} className="capa-condition-tip" stretch focusable={field.disabled || !props.onOpen}>
          {button}
        </Tipped>
      ) : (
        button
      )}
    </div>
  )
}

/** HOME 화면 칸 — 다시 읽는 동안(stale) 흐린다: 지금 앱은 HOME 계산 뒤에 이 칸을 채워 회차 동안 앞 칸이 낡음으로 흐린다. */
export function HomeConditionFields(props: { fields: PageField[]; locked: boolean; stale?: 'true' | undefined }) {
  const open = (slug: PageField['slug']) => homeStore.getState().open(slug === 'process_filter' ? 'process_filter' : 'key_process')
  return (
    <SidebarPageCondition>
      {props.fields.map((field) => (
        <ConditionField key={field.slug} field={field} stale={props.stale} onOpen={props.locked ? undefined : () => open(field.slug)} />
      ))}
    </SidebarPageCondition>
  )
}

/** 칩 단추 하나 — 풍선은 공용 풍선 부품(지금 st.button(help=) 풍선 — 마우스 1초 · 초점 0.8초, 맨 글). 꺼진 칩도 마우스는 받는다. */
function Pill(props: {
  dataKey: string
  painted: boolean
  dashed?: boolean | undefined
  disabled: boolean
  help: string | null | undefined
  onClick: () => void
  children: ReactNode
}) {
  const tip = useTip('center')
  return (
    <>
      <button
        type="button"
        className="capa-pill"
        data-key={props.dataKey}
        data-kind={props.painted ? 'primary' : 'secondary'}
        data-dashed={props.dashed || undefined}
        disabled={props.disabled}
        aria-describedby={props.help ? tip.id : undefined}
        onClick={props.onClick}
        {...(props.help ? tip.handlers : {})}
      >
        {props.children}
      </button>
      {props.help ? <TipBubble tip={tip} text={props.help} /> : null}
    </>
  )
}

function Chips(props: { field: ChipField; onPress: (index: number, chip: Chip) => void }) {
  return (
    <div className="capa-pill-field" data-key="home_main_case_field">
      <div className="capa-pill-name" data-key="condition_name_main_case">
        <span>{props.field.name}</span>
        {props.field.status ? <span className="capa-pill-status">{props.field.status}</span> : null}
      </div>
      <div className="capa-pill-row" data-key="home_main_case_chips">
        {props.field.items.map((chip, index) => (
          <Pill
            key={chip.key}
            dataKey={chip.key}
            painted={chip.painted}
            dashed={chip.dashed}
            disabled={chip.disabled}
            help={chip.help}
            // 누르면 화면이 서버에 그린 짝을 다시 견주게 한다(지금 칩 콜백 — 낡은 칩 · 보관된 시나리오 · 새 공식버전 · 막힌 리비전).
            onClick={() => props.onPress(index, chip)}
          >
            {chip.text}
          </Pill>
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
          <Pill
            key={item.group}
            dataKey={`home_line_class_group_${index}`}
            painted={item.painted}
            disabled={item.disabled}
            help={item.help}
            onClick={() => press(index)}
          >
            {item.group}
          </Pill>
        ))}
      </div>
    </div>
  )
}

function Toggle(props: { label: string; checked: boolean; disabled: boolean; help: string | null; name: string; onChange: (value: boolean) => void }) {
  return (
    // 풍선은 이름 곁 ⓘ(지금 st.toggle(help=) — 잠긴 비교 토글의 까닭)의 공용 풍선 부품이다. 라벨 안 단추라 눌러도 토글이 바뀌지 않는다.
    <label className="capa-toggle" data-key={props.name} data-disabled={props.disabled || undefined}>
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
      {props.help ? <TipHelp text={props.help} /> : null}
    </label>
  )
}

/** 계획 세부수량 거르기 두 줄(개편 views-12 — 12-04 M6 (가): 줄을 거르는 조건은 사이드바 한 곳 · UI-LAY-02). 켠 토글 · 숫자가
 *  걸린 조건 표지다. 숫자 칸은 Enter(줄이 폼이라 브라우저 기본 보내기 — 키를 따로 견주지 않음) · 칸을 떠날 때 걸린다(치는 동안
 *  글자마다 다시 받지 않게). 값은 이 탭 값(결정 7). */
function PlanFilterRows(props: { block: PlanFiltersBlock }) {
  const filters = useHome((state) => state.filters)
  const { changed, over } = props.block
  // 치는 중인 글 — 걸린 문턱(base)이 바뀌면(리비전 불러오기로 풀림 등) 버리고 걸린 값을 보인다.
  const [draft, setDraft] = useState<{ base: number; text: string } | null>(null)
  const text = draft && draft.base === filters.k ? draft.text : String(filters.k)
  const commit = () => {
    const value = Number(text)
    setDraft(null)
    if (text.trim() === '' || !Number.isFinite(value) || value < 0) return
    homeStore.getState().setFilter({ k: value })
  }
  return (
    <>
      <Toggle
        name="home_plan_changed_only"
        label={changed.label}
        checked={filters.changed}
        disabled={changed.disabled}
        help={changed.help}
        onChange={(value) => homeStore.getState().setFilter({ changed: value })}
      />
      {/* noValidate — 숫자 칸 step(1)은 화살표 한 칸 몫이고 문턱은 소수도 받는다(서버 float). 브라우저 step 검증이 Enter 보내기만 막으면 떠남과
          거동이 갈리므로(영어 검증 풍선) 검증은 commit 이 한다(빈 글 · 음수 · 숫자 아님은 걸지 않음). */}
      <form
        className="capa-home-filter-over"
        data-key="home_plan_over_row"
        noValidate
        onSubmit={(event) => {
          event.preventDefault()
          commit()
        }}
      >
        <Toggle
          name="home_plan_over"
          label={over.label}
          checked={filters.over}
          disabled={over.disabled}
          help={over.help}
          onChange={(value) => homeStore.getState().setFilter({ over: value })}
        />
        <input
          type="number"
          className="capa-home-filter-k"
          data-key="home_plan_over_k"
          min={0}
          step={1}
          inputMode="decimal"
          aria-label={`${over.label} 문턱(K)`}
          value={text}
          disabled={over.disabled}
          onChange={(event) => setDraft({ base: filters.k, text: event.currentTarget.value })}
          onBlur={commit}
        />
        <span className="capa-home-filter-unit">{over.unit}</span>
      </form>
    </>
  )
}

export function HomeViewCard(props: { card: ViewCard; onCase: (index: number, chip: Chip) => void }) {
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
        {card.toggles.filters ? <PlanFilterRows block={card.toggles.filters} /> : null}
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
