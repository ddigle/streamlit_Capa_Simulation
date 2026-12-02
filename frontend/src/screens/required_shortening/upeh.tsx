// Purpose: 조건 카드 끝 「이 세션만」 UPEH 가정 묶음 — % 칸 · 「UPEH 적용 시작 · 끝」 · 「이 화면 미반영」 표지 · 「100% 로」.
// 지금 render_upeh_assumption_controls(applied_here=False) 와 같은 글 · 같은 갈래(글은 서버 — 결정 4). 값은 공정 Capa
// 상세와 나눠 쓰는 앱 값(지금 같은 세션 칸 셋)이라 한 화면에서 고치면 다른 화면 첫 회차에도 그대로다. 이 화면 숫자에는
// 걸지 않는다 — 서버는 기준선 저장 거절만 이 값으로 가른다.
import { useState } from 'react'
import { Button } from '../../ui/controls.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { clampPercent, type Upeh } from '../process_capa_detail/state.ts'
import type { UpehField } from './api.ts'
import { Help } from './parts.tsx'

const MARK_ICON = /^:material\/([a-z_]+):\s*/

/** 「:material/person: **이 세션만** · UPEH 가정」 꼴 글 → 아이콘 · 굵은 앞말 · 나머지. */
function MarkLine(props: { text: string; help: string | null }) {
  const icon = MARK_ICON.exec(props.text)?.[1]
  const body = props.text.replace(MARK_ICON, '')
  const bold = /^\*\*(.+?)\*\*(.*)$/.exec(body)
  return (
    <p className="shk-mark-line-text">
      {icon ? <Icon name={icon} /> : null}
      {bold ? (
        <>
          <strong>{bold[1]}</strong>
          {bold[2]}
        </>
      ) : (
        body
      )}{' '}
      <Help text={props.help} />
    </p>
  )
}

export function UpehControls(props: { field: UpehField; upeh: Upeh; setUpeh: (next: Upeh) => void }) {
  const { field, upeh } = props
  // 고치는 동안만 글을 쥔다 — 끝나면(밖으로 · Enter) 값으로 다지고 놓는다(지금 _settle_percent — 빈 칸은 100%,
  // 범위 밖 값은 가까운 끝).
  const [draft, setDraft] = useState<string | null>(null)
  const commit = () => {
    if (draft === null) return
    const value = draft.trim() === '' ? 100 : clampPercent(Number(draft))
    setDraft(null)
    if (value !== upeh.percent) props.setUpeh({ ...upeh, percent: value })
  }
  const off = upeh.percent === 100
  return (
    <div className="shk-dialog-section shk-upeh" data-key="shortening_upeh">
      <MarkLine text={field.group.text} help={field.group.help} />
      <label className="shk-field">
        <span className="shk-field-label">
          {field.label} <Help text={field.help} />
        </span>
        <input
          className="shk-input"
          inputMode="numeric"
          data-key="upeh_assumption_percent"
          value={draft ?? String(upeh.percent)}
          onChange={(event) => setDraft(event.target.value.replace(/[^\d-]/g, ''))}
          onBlur={commit}
          onKeyDown={(event) => {
            if (event.key === 'Enter') commit()
          }}
        />
      </label>
      {field.none ? <p className="shk-caption">{field.none}</p> : null}
      {field.options.length ? (
        <div className="shk-two">
          {(
            [
              ['UPEH 적용 시작', field.start, 'upeh_assumption_start_month', 'start'],
              ['UPEH 적용 끝', field.end, 'upeh_assumption_end_month', 'end'],
            ] as const
          ).map(([label, value, key, slot]) => (
            <label className="shk-field" key={key}>
              <span className="shk-field-label">{label}</span>
              <select
                className="shk-select"
                data-key={key}
                disabled={off}
                value={value ?? ''}
                onChange={(event) => props.setUpeh({ ...upeh, [slot]: Number(event.target.value) })}
              >
                {field.options.map(([month, text]) => (
                  <option key={month} value={month}>
                    {text}
                  </option>
                ))}
              </select>
            </label>
          ))}
        </div>
      ) : null}
      {field.swapped ? <p className="shk-caption">{field.swapped}</p> : null}
      {field.notApplied ? <MarkLine text={field.notApplied.text} help={field.notApplied.help} /> : null}
      {field.reset ? (
        <Button
          label={field.reset.label}
          kind="tertiary"
          icon="restart_alt"
          help={field.reset.help}
          dataKey="upeh_assumption_reset"
          onClick={() => props.setUpeh({ ...upeh, percent: 100 })}
        />
      ) : null}
    </div>
  )
}
