// Purpose: Admin 「통합인증 점검」 면 — 지금 sso_status.render_sso_status 차례(복사 → 결론 → 환경변수 표 → 사실 줄 → 로그인 누계 → 사건 고리 ·
// 앱 시작 실패 · 명단 밖 로그인 · 로그인 전 실패). 「복사」 는 면 머리 몫이라 `bare` 면 몸에 그리지 않는다. 값 · 글은 서버(GET /admin/sso-status)가 지금 함수로 지은 그대로이고, 캡션 줄의 굵게 · 코드 ·
// 막은 구두점은 지금 st.caption 마크다운처럼 글자로만 그린다. C-DEP 에는 셸 · 로그가 없어 로그인 문제를 보는 창이 이것뿐이다.
import { inline } from '../../ui/markdown.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { SCREEN, type CaptionLine, type SsoSection } from './api.ts'
import { DiagnosticCopy, Help, Notice } from './parts.tsx'
import { toTable } from './tabs.tsx'

/** 지금 st.caption 마크다운 한 덩이 — 「  \n」 은 줄 바꿈, 굵게(**) · 코드(`) · 막은 구두점(\\_)은 글자로. */
export function CaptionText(props: { text: string }) {
  const lines = props.text.split('  \n')
  return (
    <>
      {lines.map((line, at) => (
        <span key={at} className="adm-caption-line">
          {inline(line).map((part, index) =>
            part.kind === 'strong' ? (
              <strong key={index}>{part.text}</strong>
            ) : part.kind === 'code' ? (
              <code key={index}>{part.text}</code>
            ) : (
              <span key={index}>{part.text}</span>
            ),
          )}
        </span>
      ))}
    </>
  )
}

function Caption(props: { line: CaptionLine | string; icon?: string | undefined; name?: string }) {
  const line = typeof props.line === 'string' ? { text: props.line } : props.line
  return (
    <p className={`adm-caption${props.icon ? ' adm-caption-icon' : ''}`} data-key={props.name}>
      {props.icon ? <Icon name={props.icon} /> : null}
      <span>
        <CaptionText text={line.text} />
      </span>
      {line.help ? <Help text={line.help} /> : null}
    </p>
  )
}

/** 「복사」 열쇠 — 지금 sso_status COPY_KEY. */
export const SSO_COPY = 'sso_status'

export function SsoBody(props: { section: Extract<SsoSection, { visible: true }>; bare?: boolean }) {
  const { section } = props
  const { conclusion } = section
  return (
    <div className="adm-pane-body" data-key="sso_status">
      {props.bare ? null : <DiagnosticCopy text={section.copy} name={SSO_COPY} />}
      {conclusion.kind === 'error' ? (
        <Notice kind="error" icon={conclusion.icon ?? 'gpp_bad'}>
          {conclusion.text}
        </Notice>
      ) : (
        <Caption line={{ text: conclusion.text, help: conclusion.help ?? null }} icon={conclusion.icon} name="sso_status_conclusion" />
      )}
      {section.readiness ? <Caption line={section.readiness} name="sso_status_readiness" /> : null}
      <DataTable screen={SCREEN} name="sso_environment" table={toTable(section.environment)} label="통합인증 환경변수" />
      <Caption line={section.redirect} name="sso_status_redirect" />
      <Caption line={section.facts.join('  \n')} name="sso_status_facts" />
      {section.flow ? <Caption line={section.flow} name="sso_status_flow" /> : null}
      {section.refresh ? <Caption line={section.refresh} name="sso_status_refresh" /> : null}
      {section.claims ? <Caption line={section.claims} name="sso_status_claims" /> : null}
      {section.events?.empty ? <Caption line={section.events.empty} name="sso_status_events_empty" /> : null}
      {section.events?.caption ? <Caption line={section.events.caption} name="sso_status_events_caption" /> : null}
      {section.events?.table ? <DataTable screen={SCREEN} name="sso_events" table={toTable(section.events.table)} label="최근 사건" /> : null}
      {section.boot ? <Caption line={section.boot} name="sso_status_boot" /> : null}
      {section.denied ? <Caption line={section.denied.text} name="sso_status_denied" /> : null}
      {section.denied?.table ? <DataTable screen={SCREEN} name="sso_denied" table={toTable(section.denied.table)} label="명단 밖 로그인" /> : null}
      {section.anonymous ? (
        <>
          <Caption line={{ text: section.anonymous.text, help: section.anonymous.help }} name="sso_status_anonymous" />
          <DataTable screen={SCREEN} name="sso_anonymous" table={toTable(section.anonymous.table)} label="로그인 전 실패" />
        </>
      ) : null}
    </div>
  )
}
