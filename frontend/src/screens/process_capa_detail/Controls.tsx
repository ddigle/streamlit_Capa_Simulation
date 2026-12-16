// Purpose: 공정 Capa 상세가 쓰는 작은 조작 부품 — 지금 Streamlit 위젯 꼴(tertiary 단추 · pills · segmented_control · toggle · 팝오버 메뉴 · 접는 상자 · 캡션 풍선 ⓘ · 배지)을 이 화면 안에서 같은 모습으로 짓는다(결정 9).
// 글은 서버가 준다.
import { type ReactNode } from 'react'
import { Icon } from '../../ui/Icon.tsx'
import { Badge as KitBadge } from '../../ui/kit/Badge.tsx'
import { Button as KitButton } from '../../ui/kit/Button.tsx'
import { Expander as KitExpander } from '../../ui/kit/Expander.tsx'
import { DownloadMenu as KitDownloadMenu } from '../../ui/kit/Menu.tsx'
import { Pills as KitPills } from '../../ui/kit/Pills.tsx'
import { Segmented as KitSegmented } from '../../ui/kit/Segmented.tsx'
import { Toggle as KitToggle } from '../../ui/kit/Toggle.tsx'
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

export function Badge(props: { color: string; text: string }) {
  return (
    <KitBadge look="pcd" mark={props.color}>
      {props.text}
    </KitBadge>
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
    <KitPills look="pcd" label={props.label} options={props.options.map(([value, label]) => ({ value, label }))} selected={props.selected} onPress={props.onToggle} name={props.dataKey} />
  )
}

/** st.segmented_control(required) — 붙은 단추 하나 고름(단추마다 Tab · Enter · Space — 다른 고르기 묶음과 같은 글쇠). */
export function Segmented(props: { label: string; options: [string, string][]; value: string; dataKey: string; onChange: (value: string) => void }) {
  const { options, dataKey, ...rest } = props
  return <KitSegmented look="pcd" {...rest} options={options.map(([value, label]) => ({ value, label }))} name={dataKey} />
}

/** st.toggle — 스위치 + 글 + 풍선. */
export function Toggle(props: { label: string; on: boolean; disabled?: boolean; help?: string | null; dataKey: string; onChange: (on: boolean) => void }) {
  const { on, dataKey, ...rest } = props
  return <KitToggle look="pcd" {...rest} checked={on} name={dataKey} />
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
  const { dataKey, ...rest } = props
  return <KitExpander look="pcd" {...rest} name={dataKey} />
}

/** 「데이터 Error」 마크 — 글은 알림(PD-01)으로만 간다(지금 data_error_mark). `next` 는 마크 곁 「Alarm 확인 필요」(서버 글). */
export function ErrorMark(props: { text: string; next: string | null | undefined; dataKey?: string }) {
  return <DataErrorMark code="PD-01" text={props.text} next={props.next} dataKey={props.dataKey} />
}
