// Purpose: 계정 바뀜 멈춤 판 — 같은 브라우저의 다른 탭이 다른 계정으로 로그인해 이 탭이 멈출 때 바깥 틀 자리에 지금 앱 판(sso_identity 계정 바뀜 멈춤)을 세운다.
// 지금 판의 차례 그대로 — 경고 띠(「새 계정」 계정으로 바뀌었습니다 · switch_account 아이콘) → 주 단추 링크 「새로고침」(같은 탭 새 문서 — 새 계정의
// 새 세션으로 선다 · 풍선 「이 탭에서 저장하지 않은 편집은 사라집니다」) → 문의 줄 → 참고 줄(앱 안 멈춤 판 stop_panel). 글은 서버가 지금 함수에서 지어
// 409 account_changed 봉투에 싣는다(api identity_gate) — 여기는 그리기만.
import type { AccountStopText } from '../api/sessionBand.ts'
import { Alert } from '../ui/controls.tsx'

export function AccountStop(props: { stop: AccountStopText }) {
  const { stop } = props
  return (
    <main className="capa-account-stop" data-testid="capa-account-stop">
      <div className="capa-stop-panel" role="alert" data-key="capa_account_changed">
        <Alert kind="warning" icon={stop.icon}>
          {stop.headline}
        </Alert>
        <div>
          <a className="st-button" data-kind="primary" data-width="content" href={window.location.href} target="_self" title={stop.tip} data-key="sso_account_refresh">
            <span>{stop.refresh}</span>
          </a>
        </div>
        <div className="capa-stop-footer" data-key="capa_stop_footer">
          {stop.contact ? (
            <p className="st-caption">
              {stop.contact.prefix}{' '}
              {stop.contact.email ? (
                <a className="capa-stop-contact" href={`mailto:${stop.contact.email}`}>
                  {stop.contact.email}
                </a>
              ) : null}
              {stop.contact.email && stop.contact.desk ? ' · ' : null}
              {stop.contact.desk || null}
            </p>
          ) : null}
          <p className="st-caption">{stop.reference}</p>
        </div>
      </div>
    </main>
  )
}
