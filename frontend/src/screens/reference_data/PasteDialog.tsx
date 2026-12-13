// Purpose: 「Excel 붙여넣기」 팝업 — 지금 paste_form 꼴.
// 창 제목 옆 작업 줄(왼쪽 「붙여넣기 적용」 · 오른쪽 「양식 다운로드」) + 글 칸(이름표는
// 접근성 이름으로만). 창 안에는 글을 두지 않고 연 순간 알릴 말(버려질 편집 · 표시명 안내)과 거부는 알림창 · Alarm 으로 낸다.
// 표 전체 계약 — 양식은 걸러지지 않은 전체 표이고 서버가 같은 하한 · 상한 · 정수 규칙으로 읽는다.
import { useEffect, useId, useRef, useState } from 'react'
import type { Source } from '../../api/queries.ts'
import type { AlertNote } from '../../api/types.ts'
import { alertsStore } from '../../state/alerts.ts'
import { SHELL_TEXT } from '../../text/shell.ts'
import { Icon } from '../../ui/Icon.tsx'
import { MODAL_PROPS, useModal } from '../../ui/modal.ts'
import { errorText, pasteReference, SCREEN, templateHref, type TableInfo } from './api.ts'
import { usePasteWindow } from './pasteWindow.tsx'

const PAGE = { title: '기준 정보', href: SCREEN }

function note(code: string, level: AlertNote['level'], text: string): AlertNote {
  return { id: `${code}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`, code, kind: 'event', level, short: text, full: text }
}

export function PasteDialog(props: {
  table: TableInfo
  source: Source
  pendingCells: number
  editId: string | null
  onClose: () => void
  onDone: (notes: AlertNote[]) => void
}) {
  const { table } = props
  const texts = table.texts
  // 연 동안만 서는 팝업 — 여닫기 · 초점 · 가림막 누름은 공용 팝업 거동(ui/modal.ts — 지금 st.dialog). 걷히면 연 자리로 초점.
  const dialog = useModal(true)
  // 팝업 이름은 보이는 제목(h2)에서 읽는다(aria-labelledby — 팝업 이름 한 길).
  const titleId = useId()
  const area = useRef<HTMLTextAreaElement>(null)
  // 창 크기 손잡이 · 크기 기억(지금 render_paste_window — 창 오른쪽 · 아래 변과 모서리, 그 브라우저가 기억).
  const sizer = usePasteWindow(area, dialog)
  const [text, setText] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    // 연 순간 한 번 — 버려질 편집 · 표시명 안내(지금 announce_on_open, PA-01).
    const opening = [
      props.pendingCells ? (texts.pasteDrops ?? '').replace('{n}', props.pendingCells.toLocaleString('en-US')) : '',
      table.renamed ? (texts.renameHelp ?? '') : '',
    ]
      .filter(Boolean)
      .join(' ')
    if (opening) alertsStore.getState().ingest([note(texts.pasteOpeningCode ?? 'PA-01', 'check', opening)], PAGE)
    // 연 때 한 번만(다시 그려도 알리지 않는다).
    // oxlint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const apply = async () => {
    if (!text.trim() || busy) return
    setBusy(true)
    try {
      const reply = await pasteReference(table.name, text, props.source)
      props.onDone(reply.notes)
    } catch (error) {
      alertsStore.getState().ingest([note('FL-04', 'error', errorText(error, SHELL_TEXT.failed))], PAGE)
    } finally {
      setBusy(false)
    }
  }

  const empty = !text.trim()
  return (
    <dialog
      ref={dialog}
      className="capa-dialog capa-paste-dialog"
      data-key={`${table.editorKey}_csv`}
      style={sizer.dialogStyle}
      aria-labelledby={titleId}
      onClose={props.onClose}
      {...MODAL_PROPS}
    >
      <header className="capa-dialog-head capa-paste-head">
        <h2 id={titleId}>{texts['paste.title']}</h2>
        <div className="capa-action-row">
          <span title={empty ? texts.pasteEmptyWhy : undefined}>
            <button
              type="button"
              className="capa-button capa-button-primary"
              data-key={`capa_paste_apply_${table.editorKey}_csv`}
              disabled={empty || busy}
              onClick={() => void apply()}
            >
              <Icon name="content_paste" />
              {texts['paste.apply']}
            </button>
          </span>
          <a className="capa-button" href={templateHref(table.name, props.source, props.editId)} download data-key={`${table.editorKey}_csv_download`}>
            <Icon name="download" />
            {texts.csvTemplate ?? texts['paste.template']}
          </a>
        </div>
        <button type="button" className="capa-button capa-dialog-close" aria-label="닫기" onClick={props.onClose}>
          <Icon name="close" />
        </button>
      </header>
      <div className="capa-dialog-body">
        <textarea
          ref={area}
          className="capa-paste-text"
          aria-label={texts['paste.textLabel']}
          value={text}
          style={sizer.textStyle}
          onChange={(event) => setText(event.target.value)}
        />
      </div>
      {sizer.handles}
    </dialog>
  )
}
