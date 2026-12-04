// Purpose: 머리 띠 — 앱 전체의 것만 선다(UI-LAY-05).
// 왼쪽은 지금 적용 중인 시나리오 두 줄(서버가 지은 글 —
// app_header.header_lines), 오른쪽은 툴바(지금 TOOLBAR_BUTTON_ORDER — 공정 칩 · 변경 칩 · Guide · Alarm · Print · 테마).
// 진행 막대는 창구가 도는 동안 띠 위에 선다.
import { useIsFetching } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import type { Theme } from '../state/app.ts'
import { SHELL_TEXT } from '../text/shell.ts'
import { Icon } from '../ui/Icon.tsx'
import type { HeaderLines } from './headerLines.ts'

export function HeaderBand(props: {
  lines: HeaderLines | undefined
  /** 안 읽은 수와 그 가운데 가장 무거운 단계(배지 색 — 지금 badgeOf · data-level). */
  alarm: { label: string; aria: string; unread: number; level?: string | null }
  /** 공용 공정 칩(맨 왼쪽) · 변경 칩(Guide 왼쪽). */
  processChip?: ReactNode
  changesChip?: ReactNode
  /** 바꾼 것이 있나 — 좁은 창(칩이 숨는 폭)에서 Alarm 단추에 주황 점(지금 :host([data-changes]) .dot). */
  changes?: boolean
  theme: Theme
  guide: boolean
  onGuide: () => void
  onAlarm: () => void
  onTheme: () => void
  onSidebar: () => void
}) {
  const fetching = useIsFetching() > 0
  return (
    <header className="capa-header-band" data-testid="capa-shell-header">
      <div className="capa-progress" data-active={fetching || undefined} aria-hidden="true" />
      <button type="button" className="capa-sidebar-toggle" data-key="sidebar_expand" aria-label="사이드바 펴기" onClick={props.onSidebar}>
        <Icon name="keyboard_double_arrow_right" />
      </button>
      <div className="capa-header-lines" data-key="app_header">
        <div className="capa-header-top">{props.lines?.top ?? ''}</div>
        <div className="capa-header-bottom">
          {props.lines?.narrow ? (
            <>
              <span className="capa-header-wide">{props.lines.bottom}</span>
              <span className="capa-header-narrow">{props.lines.narrow}</span>
            </>
          ) : (
            (props.lines?.bottom ?? '')
          )}
        </div>
      </div>
      <div className="capa-toolbar" role="toolbar">
        {props.processChip}
        {props.changesChip}
        {props.guide ? (
          <button
            type="button"
            className="capa-button"
            data-key="page_guide_trigger"
            title={SHELL_TEXT.guideTitle}
            aria-label={SHELL_TEXT.guideTitle}
            onClick={props.onGuide}
          >
            {SHELL_TEXT.guide}
          </button>
        ) : null}
        <button
          type="button"
          className="capa-button capa-alarm-button"
          data-key="alert_center_alarm"
          data-changes={props.changes || undefined}
          aria-label={props.alarm.aria}
          onClick={props.onAlarm}
        >
          {props.alarm.label}
          {props.alarm.unread > 0 ? (
            <span className="capa-badge-count" data-level={props.alarm.level ?? undefined}>
              {props.alarm.unread}
            </span>
          ) : null}
        </button>
        <button
          type="button"
          className="capa-button capa-print-button"
          data-key="print_button"
          title={SHELL_TEXT.printTitle}
          aria-label={SHELL_TEXT.printLabel}
          onClick={() => window.print()}
        >
          {SHELL_TEXT.print}
        </button>
        <button
          type="button"
          className="capa-button capa-theme-button"
          data-key="theme_toggle"
          aria-pressed={props.theme === 'dark'}
          title={props.theme === 'dark' ? SHELL_TEXT.lightTitle : SHELL_TEXT.darkTitle}
          aria-label={props.theme === 'dark' ? SHELL_TEXT.lightTitle : SHELL_TEXT.darkTitle}
          onClick={props.onTheme}
        >
          {props.theme === 'dark' ? SHELL_TEXT.light : SHELL_TEXT.dark}
        </button>
      </div>
    </header>
  )
}
