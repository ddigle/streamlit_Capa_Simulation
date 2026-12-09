// Purpose: 세션 · 연결 띠 — 세션 끝 「다시 로그인」 · 서버 재시작 · 답 없음 · 설정 막힘 · 서버 바뀜 · 앞단 끊김을 화면 맨 위 한 띠로 보인다.
// 지금 앱 툴바 스크립트(sso_reconnect)의 띠 꼴 그대로다 — 화면 위 가운데 떠 있는 강조색 띠(본문 흐름에 줄을 끼우지 않음 — UI-LAY-13),
// 글 한 줄 + 링크 하나(「다시 로그인」 · 「접속 권한 신청」 · 「새로고침」 — 같은 탭에서 연다). 글 · 시간은 생성물 text/gen/session.ts.
// 띠 판정은 api/sessionBand 가 한다 — 여기는 그리기와 지켜보기 걸기(StrictMode 두 번 걸기에도 하나 — 정리 함수로 멈춤)뿐이다.
// 서버가 다시 서면 화면 값을 다시 받는다(모든 질의를 낡힘 — 서버가 든 편집본은 재시작에 사라졌고, 화면은 그 장면을 서버에서 받는다).
import { useQueryClient } from '@tanstack/react-query'
import { useEffect } from 'react'
import { clearCut, loginHref, noteSuspect, startBandWatch, useBand, type Band } from '../api/sessionBand.ts'
import { rawFetch } from '../api/writeWatch.ts'
import { MODULE_CONNECTION_EVENT, type ModuleConnectionDetail } from '../state/moduleEvents.ts'
import { SESSION } from '../text/gen/session.ts'
import { SHELL_TEXT } from '../text/shell.ts'

function Link(props: { label: string; href: string; title?: string | undefined; name: string }) {
  return (
    <a className="capa-session-band-link" href={props.href} target="_self" title={props.title} data-key={props.name}>
      {props.label}
    </a>
  )
}

/** 띠 한 칸의 글 · 링크(없으면 null). */
export function bandView(band: Band, here: { pathname: string; search: string; href: string }) {
  const refresh = { label: SESSION.texts.refreshLabel, href: here.href, title: SESSION.texts.refreshTip, name: 'session_band_refresh' }
  switch (band.kind) {
    case 'none':
      return null
    case 'login': {
      const text = SESSION.bands[band.reason]
      return { role: 'alert', text: text.notice, link: { label: text.label, href: loginHref(here.pathname, here.search), name: 'session_band_login' } }
    }
    case 'changed':
      return { role: 'alert', text: SHELL_TEXT.serverChanged, link: refresh }
    case 'blocked':
      return { role: 'alert', text: SESSION.texts.blocked, link: refresh }
    case 'stage':
      return { role: 'status', text: band.text, link: null }
    case 'waiting':
      return { role: 'status', text: SESSION.texts.waiting, link: null }
    case 'unreachable':
      return { role: 'status', text: SESSION.texts.unreachable, link: null }
    case 'cut':
      return { role: 'alert', text: SESSION.texts.cut, link: null }
  }
}

export function SessionBand() {
  const band = useBand()
  const queryClient = useQueryClient()
  useEffect(() => startBandWatch({ fetcher: rawFetch(), onBack: () => void queryClient.invalidateQueries() }), [queryClient])
  useEffect(() => {
    // 모듈 창(iframe) 안 Streamlit 은 제 오류 창을 띄우지 않고 끊김 · 오류를 바깥 틀에 알린다(장부 I1) — 띠 하나가 맡는다: 서버를 곧 다시
    // 물어 401 이면 다시 로그인 띠, 시작 임시 응답이면 재시작 띠, 앱이 답하면 아무 띠도 세우지 않는다.
    const onConnection = (event: Event) => {
      const detail = (event as CustomEvent<ModuleConnectionDetail>).detail
      if (detail?.state === 'lost' || detail?.state === 'error') noteSuspect('network')
    }
    window.addEventListener(MODULE_CONNECTION_EVENT, onConnection)
    return () => window.removeEventListener(MODULE_CONNECTION_EVENT, onConnection)
  }, [])
  const view = bandView(band, window.location)
  if (!view) return null
  return (
    <div
      className="capa-session-band"
      role={view.role}
      data-testid="capa-session-band"
      data-kind={band.kind}
      data-reason={band.kind === 'login' ? band.reason : undefined}
    >
      <span>{view.text}</span>
      {view.link ? <Link {...view.link} /> : null}
      {band.kind === 'cut' ? (
        <button
          type="button"
          className="capa-session-band-link"
          data-key="session_band_retry"
          onClick={() => {
            // 실패한 읽기만 다시 받는다 — 쓰기는 다시 보내지 않는다(사람이 그 화면에서 다시 누른다).
            void queryClient.refetchQueries({ type: 'active', predicate: (query) => query.state.status === 'error' })
            clearCut()
          }}
        >
          {SESSION.texts.retry}
        </button>
      ) : null}
    </div>
  )
}
