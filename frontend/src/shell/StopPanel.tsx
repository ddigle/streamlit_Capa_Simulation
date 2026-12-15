// Purpose: 화면 오류 멈춤 판 — 지금 page_failure_card(앱 안 멈춤 판의 한 꼴 stop_panel)의 새 판.
// 화면 칸 오류 울타리가 오류를 잡으면
// 서버(POST /shell/screen-failure)에 화면 id · 오류 종류 · 첫 줄 · 부품 차례를 보내 참고 번호로 적게 하고, 서버가 지은 글로
// 「경고 띠 → 주 단추 「다시 시도」 → 문의 줄 → 참고 줄 → 접힌 「개발자용 진단」(개발자 몫일 때)」 차례를 그린다(결정 4).
// 사이드바 · 머리 띠 · 탭 줄 · 다른 화면은 그대로다. 서버에 닿지 못하면 띠 자리에 「화면 오류」 한 줄만 둔다.
import { useEffect, useRef, useState } from 'react'
import { sendJson, newIdempotencyKey } from '../api/write.ts'
import { Alert, Button, Expander } from '../ui/controls.tsx'
import { Button as KitButton } from '../ui/kit/Button.tsx'

export type StopPanelText = {
  headline: string
  icon: string
  retry: string
  contact: { prefix: string; email: string } | null
  reference: string
  ref: string
  fold: {
    label: string
    copy: string
    copyTitle: string
    copied: string
    manual: string
    text: string
    body: string
  } | null
}

export type ScreenFailure = { screen: string; kind: string; message: string; frames: string[] }

const FRAME_COUNT = 12

/** 잡은 오류 → 서버에 보낼 꼴(종류 · 첫 줄 · 부품 차례 — 「in 부품」 줄만, 가까운 것부터 12줄). */
export function failureOf(screen: string, error: unknown, componentStack: string | null | undefined): ScreenFailure {
  const kind = error instanceof Error ? error.name || 'Error' : 'Error'
  const raw = error instanceof Error ? error.message : String(error ?? '')
  const message = raw.split('\n')[0]?.trim() ?? ''
  const frames = (componentStack ?? '')
    .split('\n')
    .map((line) => line.trim())
    .filter((line) => line.length > 0)
    .map((line) => line.replace(/\s*\(.*\)\s*$/, '').replace(/^at\s+/, 'in '))
    .slice(0, FRAME_COUNT)
  return { screen, kind, message, frames }
}

export function CopyButton(props: { text: string; label: string; title: string; copied: string; manual: string }) {
  const [state, setState] = useState<'idle' | 'copied' | 'manual'>('idle')
  const area = useRef<HTMLTextAreaElement>(null)
  useEffect(() => {
    if (state !== 'copied') return
    const timer = window.setTimeout(() => setState('idle'), 1800)
    return () => window.clearTimeout(timer)
  }, [state])
  useEffect(() => {
    if (state === 'manual') area.current?.select()
  }, [state])
  const copy = () => {
    const clip = window.isSecureContext && typeof navigator.clipboard?.writeText === 'function' ? navigator.clipboard : null
    if (!clip) {
      setState('manual')
      return
    }
    clip.writeText(props.text).then(
      () => setState('copied'),
      () => setState('manual'),
    )
  }
  return (
    <div className="capa-diag-copy">
      <KitButton look="copy" label={props.label} help={props.title} onClick={copy} />
      {state === 'idle' ? null : (
        <output className="capa-diag-copy-state">{state === 'copied' ? props.copied : props.manual}</output>
      )}
      {state === 'manual' ? (
        <textarea ref={area} className="capa-diag-copy-area" rows={8} readOnly aria-label="복사할 글" value={props.text} />
      ) : null}
    </div>
  )
}

/** 서버가 지은 판 글을 그린다(받기 전에는 빈 칸 — 깜빡이는 임시 글을 두지 않는다). */
export function StopPanelView(props: { text: StopPanelText; onRetry: () => void }) {
  const { text } = props
  const [open, setOpen] = useState(false)
  return (
    <div className="capa-stop-panel" role="alert" data-testid="capa-screen-error" data-key="capa_page_failure">
      <Alert kind="error" icon={text.icon}>
        {text.headline}
      </Alert>
      <div>
        <Button label={text.retry} kind="primary" onClick={props.onRetry} dataKey="page_failure_retry" />
      </div>
      <div className="capa-stop-footer" data-key="capa_stop_footer">
        {text.contact ? (
          <p className="st-caption">
            {text.contact.prefix}{' '}
            <a className="capa-stop-contact" href={`mailto:${text.contact.email}`}>
              {text.contact.email}
            </a>
          </p>
        ) : null}
        <p className="st-caption">{text.reference}</p>
      </div>
      {text.fold ? (
        <Expander label={text.fold.label} open={open} onToggle={setOpen} dataKey="page_failure_diagnostic">
          <CopyButton
            text={text.fold.text}
            label={text.fold.copy}
            title={text.fold.copyTitle}
            copied={text.fold.copied}
            manual={text.fold.manual}
          />
          <pre className="st-code">{text.fold.body}</pre>
        </Expander>
      ) : null}
    </div>
  )
}

/** 오류 울타리가 그리는 판 — 처음 그릴 때 한 번 서버에 적고(참고 번호) 그 답으로 판을 세운다. */
export function StopPanel(props: { failure: ScreenFailure; onRetry: () => void }) {
  const [text, setText] = useState<StopPanelText | null>(null)
  const [offline, setOffline] = useState(false)
  const sent = useRef(false)
  const { failure } = props
  useEffect(() => {
    if (sent.current) return
    sent.current = true
    sendJson<StopPanelText>('POST', '/shell/screen-failure', failure, newIdempotencyKey()).then(
      (answer) => (answer.ok ? setText(answer.data) : setOffline(true)),
      () => setOffline(true),
    )
  }, [failure])
  if (text) return <StopPanelView text={text} onRetry={props.onRetry} />
  if (offline) {
    return (
      <div className="capa-screen-error" role="alert" data-testid="capa-screen-error">
        화면 오류
      </div>
    )
  }
  return <div className="capa-stop-panel" data-testid="capa-screen-error" aria-busy="true" />
}
