// Purpose: 공정 Capa 상세가 쓰는 작은 조작 부품 — 지금 Streamlit 위젯 꼴(tertiary 단추 · pills · segmented_control · toggle · 팝오버 메뉴 · 접는 상자 · 캡션 풍선 ⓘ · 배지)을 이 화면 안에서 같은 모습으로 짓는다(결정 9).
// 글은 서버가 준다.
import { useId, type ReactNode } from 'react'
import { ExpanderHeadParts } from '../../ui/ExpanderHead.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { Button as KitButton } from '../../ui/kit/Button.tsx'
import { DownloadMenu as KitDownloadMenu } from '../../ui/kit/Menu.tsx'
import { DataErrorMark } from '../../ui/DataErrorMark.tsx'
import { Help as TipHelp, Tipped } from '../../ui/Tip.tsx'

/** 캡션 · 위젯 곁 풍선(지금 st.caption(help=) · 위젯 help — 물음표 원 하나, 마우스 1초 · 초점 0.8초에 글). 풍선은 공용 부품(Streamlit
 *  풍선 모습 · Esc 닫힘 · 한 번에 하나), 표지 자리 · 크기는 이 화면 꼴. */
export function Help(props: { text: string | null | undefined; label?: string }) {
  return <TipHelp text={props.text} label={props.label} className="pcd-help" buttonClassName="pcd-help-mark" />
}

/** 캡션 한 줄 — 아이콘 · **굵은 낱말** · 글 · 풍선. 굵은 낱말은 서버가 나눠 준다. */
export function Caption(props: { icon?: string | null; strong?: string; text: string; help?: string | null; className?: string; dataKey?: string }) {
  return (
    <p className={`pcd-caption ${props.className ?? ''}`} data-key={props.dataKey}>
      {props.icon ? <Icon name={props.icon} /> : null}
      {props.strong ? <strong>{props.strong}</strong> : null}
      <span>{props.text}</span>
      <Help text={props.help} />
    </p>
  )
}

const BADGE_COLORS = new Set(['gray', 'blue', 'green', 'orange', 'red', 'violet', 'yellow'])

export function Badge(props: { color: string; text: string }) {
  return (
    <span className="pcd-badge" data-color={BADGE_COLORS.has(props.color) ? props.color : 'gray'}>
      {props.text}
    </span>
  )
}

export function TertiaryButton(props: {
  label: string
  icon?: string | null
  help?: string | null
  disabled?: boolean
  dataKey?: string
  className?: string
  srOnlyLabel?: boolean
  onClick?: () => void
}) {
  const { dataKey, srOnlyLabel, ...rest } = props
  return <KitButton look="pcd" {...rest} kind="tertiary" name={dataKey} iconOnly={srOnlyLabel} />
}

/** st.page_link 꼴 — 아이콘 + 글, 꺼지면 흐리게 · 누르지 못함(풍선이 까닭). */
export function PageLink(props: { label: string; icon?: string; href: string; disabled?: boolean; help?: string | null; onGo: (href: string) => void }) {
  const link = (
    <a
      className="pcd-page-link"
      href={props.disabled ? undefined : props.href}
      aria-disabled={props.disabled || undefined}
      onClick={(event) => {
        event.preventDefault()
        if (!props.disabled) props.onGo(props.href)
      }}
    >
      {props.icon ? <Icon name={props.icon} /> : null}
      <span>{props.label}</span>
    </a>
  )
  // 링크 풍선(지금 st.page_link(help=) — Streamlit 풍선)은 공용 풍선 부품 — 꺼진 링크는 감싼 칸이 Tab 을 받아 까닭을 연다.
  return props.help ? (
    <Tipped text={props.help} className="pcd-page-link-wrap" focusable={props.disabled}>
      {link}
    </Tipped>
  ) : (
    link
  )
}

/** st.pills(selection_mode="multi") — 라벨은 숨기고(접근 이름만) 칩 여럿. */
export function Pills(props: { label: string; options: [string, string][]; selected: readonly string[]; dataKey: string; onToggle: (value: string) => void }) {
  return (
    <fieldset className="pcd-pills" data-key={props.dataKey}>
      <legend className="capa-sr-only">{props.label}</legend>
      {props.options.map(([value, text]) => {
        const on = props.selected.includes(value)
        return (
          <button key={value} type="button" className="pcd-pill" aria-pressed={on} data-on={on || undefined} onClick={() => props.onToggle(value)}>
            {text}
          </button>
        )
      })}
    </fieldset>
  )
}

/** st.segmented_control(required) — 붙은 단추 하나 고름(라디오). */
export function Segmented(props: { label: string; options: [string, string][]; value: string; dataKey: string; onChange: (value: string) => void }) {
  const name = useId()
  return (
    <fieldset className="pcd-segmented" data-key={props.dataKey}>
      <legend className="capa-sr-only">{props.label}</legend>
      {props.options.map(([value, text]) => {
        const on = props.value === value
        return (
          <label key={value} className="pcd-segment" data-on={on || undefined}>
            <input type="radio" name={name} value={value} checked={on} onChange={() => props.onChange(value)} />
            <span>{text}</span>
          </label>
        )
      })}
    </fieldset>
  )
}

/** st.toggle — 스위치 + 글 + 풍선. */
export function Toggle(props: { label: string; on: boolean; disabled?: boolean; help?: string | null; dataKey: string; onChange: (on: boolean) => void }) {
  return (
    <span className="pcd-toggle-wrap" data-key={props.dataKey}>
      <label className="pcd-toggle" data-disabled={props.disabled || undefined}>
        <input type="checkbox" checked={props.on} disabled={props.disabled} onChange={(event) => props.onChange(event.target.checked)} />
        <span className="pcd-switch" aria-hidden="true" />
        <span>{props.label}</span>
      </label>
      <Help text={props.help} />
    </span>
  )
}

/** 「내려받기 ▾」 메뉴(지금 st.popover 안 내려받기 단추들) — 공용 내려받기 메뉴(ui/kit/Menu) 옛 겉 pcd. */
export function DownloadMenu(props: { label: string; dataKey: string; items: { label: string; href: string; file: string; name: string }[] }) {
  return <KitDownloadMenu look="pcd" label={props.label} name={props.dataKey} items={props.items} />
}

/** 내려받기 단추(st.download_button 꼴) — 서버 주소로 받는다. */
export function Download(props: { label: string; href: string; fileName: string; dataKey: string; icon?: string }) {
  return (
    <a className="pcd-secondary pcd-download" href={props.href} download={props.fileName} data-key={props.dataKey}>
      {props.icon ? <Icon name={props.icon} /> : null}
      <span>{props.label}</span>
    </a>
  )
}

/** st.expander 꼴 접는 상자 — 펼침은 부르는 쪽이 쥔다(화면 값 칸). */
export function Expander(props: { label: string; icon?: string; open: boolean; dataKey: string; onToggle: (open: boolean) => void; children: ReactNode }) {
  const body = useId()
  return (
    // 머리를 품은 칸 — 화면이 다시 읽는 동안 머리만 천천히 흐린다(지금 st.expander 머리 기본 낡음 흐림, screens.css parts).
    <section className="pcd-expander capa-exp capa-stale-split" data-key={props.dataKey} data-open={props.open || undefined}>
      <button
        type="button"
        className="pcd-expander-head capa-exp-head capa-stale-head"
        data-icon={props.icon ? '' : undefined}
        aria-expanded={props.open}
        aria-controls={body}
        onClick={() => props.onToggle(!props.open)}
      >
        <ExpanderHeadParts icon={props.icon} open={props.open} label={props.label} />
      </button>
      {props.open ? (
        <div className="pcd-expander-body" id={body}>
          {props.children}
        </div>
      ) : null}
    </section>
  )
}

/** 「데이터 Error」 마크 — 글은 알림(PD-01)으로만 간다(지금 data_error_mark). `next` 는 마크 곁 「Alarm 확인 필요」(서버 글). */
export function ErrorMark(props: { text: string; next: string | null | undefined; dataKey?: string }) {
  return <DataErrorMark code="PD-01" text={props.text} next={props.next} dataKey={props.dataKey} />
}
