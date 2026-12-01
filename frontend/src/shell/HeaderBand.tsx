// 머리 띠 — 앱 전체의 것만 선다(UI-LAY-05). 왼쪽은 지금 적용 중인 시나리오 두 줄(서버가 지은 글 —
// app_header.header_lines), 오른쪽은 툴바(Guide · Alarm · Print · 테마). 진행 막대는 창구가 도는 동안 띠 위에 선다.
import { useIsFetching } from '@tanstack/react-query'
import type { Theme } from '../state/app.ts'
import { SHELL_TEXT } from '../text/shell.ts'
import { Icon } from '../ui/Icon.tsx'

export function HeaderBand(props: {
  lines: { top: string; bottom: string } | undefined
  alarm: { label: string; aria: string; unread: number }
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
        <div className="capa-header-bottom">{props.lines?.bottom ?? ''}</div>
      </div>
      <div className="capa-toolbar" role="toolbar">
        {props.guide ? (
          <button type="button" className="capa-button" data-key="page_guide_trigger" onClick={props.onGuide}>
            {SHELL_TEXT.guide}
          </button>
        ) : null}
        <button
          type="button"
          className="capa-button capa-alarm-button"
          data-key="alert_center_alarm"
          aria-label={props.alarm.aria}
          onClick={props.onAlarm}
        >
          {props.alarm.label}
          {props.alarm.unread > 0 ? <span className="capa-badge-count">{props.alarm.unread}</span> : null}
        </button>
        <button type="button" className="capa-button capa-print-button" data-key="print_button" onClick={() => window.print()}>
          {SHELL_TEXT.print}
        </button>
        <button
          type="button"
          className="capa-button capa-theme-button"
          data-key="theme_toggle"
          aria-pressed={props.theme === 'dark'}
          onClick={props.onTheme}
        >
          {props.theme === 'dark' ? SHELL_TEXT.light : SHELL_TEXT.dark}
        </button>
      </div>
    </header>
  )
}
