// Purpose: 개발 로그인 — 통합인증이 꺼진 시험 빌드의 들어가는 자리.
// 서버 신원은 지금 꺼짐 길처럼 비워 두고(등급
// 판정은 서버가 「운영 아님 → 제한 없음」 으로 가른다), 이 브라우저 탭에서 한 번 「들어가기」 를 누르면
// 껍데기가 선다. 통합인증이 켜진 서버는 이 화면 대신 지금 로그인 경로(/auth/…)를 쓴다.
import type { Me } from '../api/client.ts'
import { SHELL_TEXT } from '../text/shell.ts'

export function LoginGate(props: { me: Me | undefined; onEnter: () => void }) {
  const who = props.me?.name ?? SHELL_TEXT.devPc
  return (
    <main className="capa-login" data-testid="capa-login">
      <section className="capa-login-card" aria-labelledby="capa-login-title">
        <div className="capa-brand">
          <img src="/app/static/icons/capa_mark.svg" alt="" width={36} height={36} />
          <div>
            <h1 id="capa-login-title" className="capa-brand-name">
              {SHELL_TEXT.appName}
            </h1>
            <div className="capa-brand-sub">{SHELL_TEXT.appSub}</div>
          </div>
        </div>
        <dl className="capa-login-facts">
          <div>
            <dt>{SHELL_TEXT.devLogin}</dt>
            <dd>{SHELL_TEXT.ssoOff}</dd>
          </div>
          <div>
            <dt>{who}</dt>
            <dd>{props.me?.grade_label ?? ''}</dd>
          </div>
        </dl>
        <button
          type="button"
          className="capa-button capa-button-primary"
          data-key="dev_login_enter"
          disabled={!props.me}
          onClick={props.onEnter}
        >
          {SHELL_TEXT.enter}
        </button>
      </section>
    </main>
  )
}
