// Purpose: 사이드바 「공정 상세 조건」 카드 — 제품 거르기(펼친 제품 행에만) · 「이 세션만」 UPEH 가정(% · 적용 구간 · 100% 로) · 역산 두 줄(「이 값으로」).
// 값은 브라우저 값이고(결정 7) 요청마다 서버에 싣는다. 글 · 선택지는 서버가 준다.
import { useEffect, useRef, useState } from 'react'
import { SidebarCard } from '../../shell/slots.tsx'
import { Icon } from '../../ui/Icon.tsx'
import type { CardBlock } from './api.ts'
import { Caption, Help, TertiaryButton } from './Controls.tsx'
import { clampPercent, SCREEN, type Upeh } from './state.ts'

function ProductFilter(props: { block: NonNullable<CardBlock['products']>; chosen: readonly string[]; onChange: (next: string[]) => void }) {
  const { block } = props
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  const disabled = block.options.length === 0
  useEffect(() => {
    if (!open) return
    const onDown = (event: MouseEvent) => {
      if (box.current && !box.current.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', onDown)
    return () => document.removeEventListener('mousedown', onDown)
  }, [open])
  const toggle = (value: string) => {
    const next = props.chosen.includes(value) ? props.chosen.filter((item) => item !== value) : [...props.chosen, value]
    props.onChange(block.options.map(([name]) => name).filter((name) => next.includes(name)))
  }
  return (
    <div className="pcd-field" ref={box} data-key="process_detail_product_filter">
      <div className="pcd-field-label">
        <span>{block.label}</span>
        <Help text={block.help} />
      </div>
      <div className="pcd-multiselect" data-disabled={disabled || undefined}>
        <div className="pcd-multiselect-box">
          {props.chosen.length ? (
            props.chosen.map((name) => (
              <span key={name} className="pcd-chip">
                {name}
                <button type="button" aria-label={`${name} 빼기`} className="pcd-chip-x" onClick={() => toggle(name)}>
                  <Icon name="close" />
                </button>
              </span>
            ))
          ) : (
            <span className="pcd-placeholder">{block.placeholder}</span>
          )}
          <button
            type="button"
            className="pcd-multiselect-open"
            disabled={disabled}
            aria-expanded={open}
            aria-label={`${block.label} 선택지`}
            onClick={() => setOpen(!open)}
          >
            <Icon name="expand_more" />
          </button>
        </div>
        {open ? (
          <ul className="pcd-options" aria-label={block.label}>
            {block.options.map(([value, text]) => (
              <li key={value}>
                <label>
                  <input type="checkbox" checked={props.chosen.includes(value)} onChange={() => toggle(value)} />
                  <span>{text}</span>
                </label>
              </li>
            ))}
          </ul>
        ) : null}
      </div>
    </div>
  )
}

function UpehControls(props: { block: CardBlock; upeh: Upeh; setUpeh: (next: Upeh) => void }) {
  const upehBlock = props.block.upeh
  const group = props.block.group
  // 고치는 동안만 글을 쥔다 — 끝나면(밖으로 · Enter) 값으로 다지고 놓는다(쥐지 않으면 앱 값 그대로 보인다).
  const [draft, setDraft] = useState<string | null>(null)
  if (!upehBlock) return null
  const commit = () => {
    if (draft === null) return
    // 지금 칸(_settle_percent) — 빈 칸은 100%, 범위 밖 값은 가까운 끝.
    const value = draft.trim() === '' ? 100 : clampPercent(Number(draft))
    setDraft(null)
    if (value !== props.upeh.percent) props.setUpeh({ ...props.upeh, percent: value })
  }
  const options = upehBlock.options ?? []
  const off = props.upeh.percent === 100
  const start = upehBlock.start ?? options[0]?.[0] ?? null
  const end = upehBlock.end ?? options[options.length - 1]?.[0] ?? null
  return (
    <div className="pcd-upeh" data-key="process_detail_upeh">
      {group ? <Caption icon={group.icon} strong={group.strong} text={group.text} help={group.help} /> : null}
      <div className="pcd-field">
        <div className="pcd-field-label">
          <label htmlFor="pcd-upeh-percent">{upehBlock.label}</label>
          <Help text={upehBlock.help} />
        </div>
        <input
          id="pcd-upeh-percent"
          className="pcd-input"
          inputMode="numeric"
          value={draft ?? String(props.upeh.percent)}
          data-key="upeh_assumption_percent"
          onChange={(event) => setDraft(event.target.value.replace(/[^\d-]/g, ''))}
          onBlur={commit}
          onKeyDown={(event) => {
            if (event.key === 'Enter') commit()
          }}
        />
      </div>
      {upehBlock.none ? <Caption text={upehBlock.none} /> : null}
      {options.length ? (
        <div className="pcd-columns">
          {(
            [
              ['UPEH 적용 시작', start, 'upeh_assumption_start_month', 'start'],
              ['UPEH 적용 끝', end, 'upeh_assumption_end_month', 'end'],
            ] as const
          ).map(([label, value, key, slot]) => (
            <div className="pcd-field" key={key}>
              <div className="pcd-field-label">
                <label htmlFor={`pcd-${key}`}>{label}</label>
              </div>
              <select
                id={`pcd-${key}`}
                className="pcd-select"
                data-key={key}
                disabled={off}
                value={value ?? ''}
                onChange={(event) => props.setUpeh({ ...props.upeh, [slot]: Number(event.target.value) })}
              >
                {options.map(([month, text]) => (
                  <option key={month} value={month}>
                    {text}
                  </option>
                ))}
              </select>
            </div>
          ))}
        </div>
      ) : null}
      {upehBlock.swapped ? <Caption text={upehBlock.swapped} /> : null}
      {!off ? (
        <TertiaryButton
          label="100% 로"
          icon="restart_alt"
          dataKey="upeh_assumption_reset"
          help="UPEH 가정을 끕니다(기준정보 그대로). 적용 구간은 그대로 둡니다."
          onClick={() => props.setUpeh({ ...props.upeh, percent: 100 })}
        />
      ) : null}
      {(props.block.inverse ?? []).map((line) => (
        <div className="pcd-row" key={line.key} data-key={line.key}>
          <Caption text={line.text} help={line.help} className="pcd-inline" />
          {line.value !== null && line.value !== undefined ? (
            <TertiaryButton
              label="이 값으로"
              icon={line.up ? 'arrow_upward' : null}
              help={`UPEH 가정을 ${line.value}% 로 둡니다(적용 구간은 그대로).`}
              onClick={() => props.setUpeh({ ...props.upeh, percent: clampPercent(line.value ?? 100) })}
            />
          ) : null}
        </div>
      ))}
    </div>
  )
}

export function ConditionCard(props: {
  block: CardBlock
  products: readonly string[]
  setProducts: (next: string[]) => void
  upeh: Upeh
  setUpeh: (next: Upeh) => void
}) {
  const { block } = props
  return (
    <SidebarCard screen={SCREEN} name="process_capa_detail" label={block.label} icon={block.icon}>
      {block.products ? <ProductFilter block={block.products} chosen={props.products} onChange={props.setProducts} /> : <Caption text={block.items[1] ?? ''} />}
      <UpehControls block={block} upeh={props.upeh} setUpeh={props.setUpeh} />
    </SidebarCard>
  )
}
