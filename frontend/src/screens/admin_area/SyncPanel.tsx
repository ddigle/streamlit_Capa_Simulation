// Purpose: Admin 「DB 동기화」 — 지금 object_sync_status._render_body 차례(「복사」 → 값 줄)와 실제 개발자의 「지금 올리기」.
// 면 머리에 「복사」 를 세우는 자리(index.tsx)는 `bare` 로 몸의 「복사」 를 뺀다.
// 값 · 「복사」 글은 서버(GET /admin/diag 의 sync — admin_diag.sync_section)가 지금 함수로 지은 그대로다.
import { send, type Section } from './api.ts'
import { Button, DiagnosticCopy, flash, InlineMarkdown } from './parts.tsx'

/** 「복사」 열쇠 — 지금 object_sync_status.COPY_KEY. */
export const SYNC_COPY_NAME = 'object_sync'

export function SyncBody(props: { section: Section; bare?: boolean }) {
  const lines = (props.section.lines as string[] | undefined) ?? []
  const copy = typeof props.section.copy === 'string' ? props.section.copy : ''
  const upload = async () => {
    const answer = await send('POST', '/admin/sync/upload', {})
    flash(answer.message, answer.ok ? 'success' : 'error')
  }
  return (
    <>
      {copy && !props.bare ? <DiagnosticCopy text={copy} name={SYNC_COPY_NAME} /> : null}
      {lines.map((line) => (
        <p key={line} className="adm-caption">
          <InlineMarkdown text={line} />
        </p>
      ))}
      {props.section.upload ? <Button label="지금 올리기" icon="cloud_upload" onClick={upload} name="object_sync_upload" /> : null}
    </>
  )
}
