// Purpose: 머리 띠 — 앱 전체의 것만 선다(UI-LAY-05).
// 왼쪽은 지금 적용 중인 시나리오 두 줄(서버가 지은 글 —
// app_header.header_lines), 오른쪽은 툴바(지금 TOOLBAR_BUTTON_ORDER — 공정 칩 · 「정본 아님」 표지 · 변경 칩 · 공지 칩 · Guide · Alarm · Print · 테마에
// 새 화면만 Guide 왼쪽 「VOC」 — 보드 MB-VOC 나. 지금 앱 선언(theme_toggle)은 그대로라 차례는 shell/headerToolbar.test 가 지킨다).
// 진행 막대는 창구가 도는 동안 띠 위에 선다 — HOME 단계 막대(개편 progress-stop)가 선 동안의 HOME 값 받기는 그 막대 몫이라 빼고, 그 밖 읽기 몫으로 그대로.
// Print 는 보이는 화면이 건 인쇄가 있으면 그것을 부르고(shell/printHook — 개선 보고), 없으면 브라우저 인쇄다.
import { useIsFetching } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { useApp, type Theme } from '../state/app.ts'
import { SHELL_TEXT } from '../text/shell.ts'
import { Icon } from '../ui/Icon.tsx'
import type { HeaderLines } from './headerLines.ts'
import { currentScreen, runScreenPrint } from './printHook.ts'

/** 「정본 아님」 표지 아이콘 — 머티리얼 cloud_off(24 단위, 지금 알림 칸 CLOUD_OFF_PATH). */
const CLOUD_OFF_PATH =
  'M19.8 22.6 17.15 20H6.5q-2.3 0-3.9-1.6T1 14.5q0-1.925 1.188-3.425T5.25 9.15q.075-.2.15-.388t.15-.412L1.4 4.2l1.4-1.4 18.4 18.4zM6.5 18h8.65L7.1 9.95q-.05.275-.075.525T7 11h-.5q-1.45 0-2.475 1.025T3 14.5t1.025 2.475T6.5 18m15.1.75-1.45-1.4q.425-.35.638-.812T21 15.5q0-1.05-.725-1.775T18.5 13H17v-2q0-2.075-1.463-3.537T12 6q-.675 0-1.3.163t-1.2.512L8.05 5.225q.875-.6 1.863-.912T12 4q2.925 0 4.963 2.038T19 11q1.725.2 2.863 1.488T23 15.5q0 .975-.375 1.813T21.6 18.75M14.875 12.05'

export function HeaderBand(props: {
  lines: HeaderLines | undefined
  /** 안 읽은 수와 그 가운데 가장 무거운 단계(배지 색 — 지금 badgeOf · data-level). */
  alarm: { label: string; aria: string; title?: string | undefined; unread: number; level?: string | null }
  /** 회차 표지(맨 앞 — 지금 Streamlit 상태 표지 자리, shell/RunStatus). */
  runStatus?: ReactNode
  /** 공용 공정 칩(맨 왼쪽) · 변경 칩(Guide 왼쪽). */
  processChip?: ReactNode
  changesChip?: ReactNode
  /** 공지 칩(공지가 서 있는 동안 — 변경 칩과 Guide 사이, 지금 TOOLBAR_BUTTON_ORDER). */
  noticeChip?: ReactNode
  /** 「정본 아님」 표지(정본이 아닌 데이터로 뜬 서버만 — 글 · 풍선은 지금 알림 칸 글). 누르면 Alarm 판이 그 코드 줄을 연다. */
  canon?: { label: string; title: string } | null
  onCanon?: () => void
  /** 「VOC」 단추(Guide 왼쪽) — VOC 화면이 있는 앱이면 어느 화면에서나 서고, 누르면 VOC 새 글 팝업(보드 MB-VOC 나). */
  voc?: boolean
  onVoc?: () => void
  /** 바꾼 것이 있나 — 좁은 창(칩이 숨는 폭)에서 Alarm 단추에 주황 점(지금 :host([data-changes]) .dot). */
  changes?: boolean
  theme: Theme
  guide: boolean
  onGuide: () => void
  onAlarm: () => void
  onTheme: () => void
  onSidebar: () => void
}) {
  const staged = useApp((state) => state.homeStage !== null)
  const fetching = useIsFetching({ predicate: (query) => !(staged && query.queryKey[0] === 'home' && query.queryKey[1] === 'view') }) > 0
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
        {props.runStatus}
        {props.processChip}
        {props.canon ? (
          // 지금 툴바 차례 — 공정 칩 · (합성 샘플 표지) · 「정본 아님」 · 변경 칩(theme_toggle.TOOLBAR_BUTTON_ORDER).
          <button
            type="button"
            className="capa-canon-mark"
            data-key="alert_center_canon"
            title={props.canon.title}
            aria-label={props.canon.title}
            aria-haspopup="dialog"
            onClick={props.onCanon}
          >
            <svg className="capa-canon-cloud" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
              <path d={CLOUD_OFF_PATH} />
            </svg>
            <span className="capa-canon-word">{props.canon.label}</span>
          </button>
        ) : null}
        {props.changesChip}
        {props.noticeChip}
        {props.voc ? (
          <button
            type="button"
            className="capa-button capa-voc-button"
            data-key="voc_new_post_open"
            title={SHELL_TEXT.vocTitle}
            aria-label={SHELL_TEXT.vocTitle}
            aria-haspopup="dialog"
            onClick={props.onVoc}
          >
            {SHELL_TEXT.voc}
          </button>
        ) : null}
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
          title={props.alarm.title || undefined}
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
          onClick={() => runScreenPrint(currentScreen()) || window.print()}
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
