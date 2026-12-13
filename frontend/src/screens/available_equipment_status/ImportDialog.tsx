// Purpose: 「엑셀·CSV로 한꺼번에」 팝업 — 지금 equipment_import_dialog 꼴.
// 큰 팝업 · 제목 옆 작업 줄(왼쪽 「변경 미리보기」 · 「편집본에 넣기」,
// 오른쪽 고른 표의 양식 내려받기) → 「등록할 표」(화면 등급으로 고치는 표만) → (가정 세션만) 「배치 칸도 붙여넣기」 → 두 칸(「Excel 표
// 붙여넣기」 3 : 「또는 CSV 파일 업로드」 2) → 미리보기(머리 줄 · 신규 · 기존 대체 · 변경 없음 · 바뀔 행 표). 창 안에 글을 두지 않는다 —
// 연 순간의 맞대는 규칙 · 미리보기 알림 · 주의 · 거부는 모두 알림창 · Alarm. 「편집본에 넣기」 는 미리본 뒤에만 열리고, 서버가 입력 ·
// 편집본이 그대로인지 다시 본다(바뀌었으면 미리보기를 새로 짓는다). 닫으면 입력 · 미리보기를 버린다(지금 새 방문 때 거두기).
import { useEffect, useRef, useState } from 'react'
import { ApiError } from '../../api/client.ts'
import type { AlertNote } from '../../api/types.ts'
import { alertsStore } from '../../state/alerts.ts'
import { Icon } from '../../ui/Icon.tsx'
import { PasteWindow } from '../../ui/kit/PasteWindow.tsx'
import { Checkbox, dialogWidth, Metric, Select, StButton, TextArea } from '../../ui/stlike/stlike.tsx'
import { isDraftMoved, reopenedRefusal, SCREEN } from './api.ts'
import {
  applyImport,
  fileBase64,
  importContext,
  previewImport,
  tableSlug,
  templateHref,
  type ImportContext,
  type ImportInput,
  type ImportReview,
} from './tables.ts'
import { TITLE } from './text.ts'

const T = {
  target: '등록할 표',
  paste: 'Excel 표 붙여넣기',
  upload: '또는 CSV 파일 업로드',
  preview: '변경 미리보기',
  failed: '서버에 닿지 않았습니다 — 잠시 뒤 다시 합니다.',
  tooBig: (limit: number) => `CSV 파일은 ${limit}MB 까지 올립니다.`,
  remove: '올린 파일 빼기',
  // 지금 st.file_uploader 의 글(Streamlit 이 그 꼴로 그린다).
  drop: 'Drag and drop file here',
  limit: (mb: number) => `Limit ${mb}MB per file • CSV`,
  browse: 'Browse files',
  size: (bytes: number) => (bytes < 1024 * 1024 ? `${(bytes / 1024).toFixed(1)}KB` : `${(bytes / 1024 / 1024).toFixed(1)}MB`),
} as const

function tell(notes: readonly AlertNote[] | undefined): void {
  if (notes?.length) alertsStore.getState().ingest(notes, { title: TITLE, href: SCREEN })
}

function tellError(text: string): void {
  tell([{ id: `FL-04-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`, code: 'FL-04', kind: 'event', level: 'error', short: text, full: text }])
}

function tellInfo(text: string): void {
  tell([{ id: `FL-02-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`, code: 'FL-02', kind: 'event', level: 'info', short: text, full: text }])
}

/** 지금 equipment_import_dialog IMPORT_SIZE_KEY — 이 브라우저가 창 크기를 기억하는 칸(capa-paste-size:import). */
export const PASTE_SIZE_KEY = 'import'

export function ImportDialog(props: { open: boolean; draftId: string | null; onClose: () => void; onApplied: (draft: unknown) => void }) {
  const { open, draftId } = props
  const [context, setContext] = useState<ImportContext | null>(null)
  const [target, setTarget] = useState<string>('')
  const [text, setText] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [layout, setLayout] = useState(false)
  const [review, setReview] = useState<ImportReview | null>(null)
  const [busy, setBusy] = useState(false)
  const fileInput = useRef<HTMLInputElement>(null)
  // 남의 저장 뒤 첫 「편집본에 넣기」 답(다시 연 편집본 + 「미리보기를 갱신했습니다」 글 — others-save (나), 리드 L21 D3): 설비 마스터가 새
  // 편집본을 들여 번호가 바뀌면 같은 입력으로 미리보기를 새로 짓고 그 글을 알린다(지금 앱은 다시 세운 편집본으로 미리보기를 새로 짓는다).
  const refresh = useRef<string | null>(null)

  useEffect(() => {
    if (!open || !draftId) return
    let alive = true
    importContext(draftId)
      .then((value) => {
        if (!alive) return
        setContext(value)
        setTarget((current) => (value.targets.includes(current) ? current : (value.targets[0] ?? '')))
        if (value.opening) tell([value.opening])
      })
      .catch((error: unknown) => {
        // 옛 번호 답(편집본이 다른 저장본에서 다시 섬)은 알리지 않는다 — 설비 마스터가 다시 열고 새 번호로 다시 묻는다.
        if (alive && !isDraftMoved(error)) tellError(error instanceof ApiError ? (error.detail ?? T.failed) : T.failed)
      })
    return () => {
      alive = false
    }
  }, [open, draftId])

  const close = () => {
    setText('')
    setFile(null)
    setReview(null)
    setLayout(false)
    if (fileInput.current) fileInput.current.value = ''
    props.onClose()
  }

  const input = async (): Promise<ImportInput> => ({
    target,
    text,
    csv: file ? await fileBase64(file) : null,
    file_name: file?.name ?? null,
    paste_layout: Boolean(context?.layout && layout),
  })

  const run = async (put: boolean) => {
    if (!draftId || busy) return
    setBusy(true)
    try {
      const body = await input()
      const reply = put && review ? await applyImport(draftId, body, review.token) : await previewImport(draftId, body)
      if (reply.refused) {
        // 미리보기 거부 — 미리보기를 걷고 거부 글은 알림창 · Alarm(지금 팝업의 거부 · 콘솔 없음).
        setReview(null)
        tellError(reply.refused.message)
        return
      }
      if (reply.applied) {
        tell(reply.notices)
        props.onApplied(reply.draft)
        close()
        return
      }
      if (reply.review) {
        setReview(reply.review)
        tell(reply.review.notices)
      }
    } catch (error) {
      setReview(null)
      const reopened = reopenedRefusal(error)
      // 남의 저장 뒤 첫 넣기 — 넣지 않았다. 새 번호가 오면 미리보기를 새로 짓는다(아래 효과).
      if (reopened) refresh.current = reopened
      // 옛 번호 요청의 답(편집본이 다른 저장본에서 다시 섬)은 알리지 않는다 — 설비 마스터가 다시 연다.
      else if (!isDraftMoved(error)) tellError(error instanceof ApiError ? (error.detail ?? T.failed) : T.failed)
    } finally {
      setBusy(false)
    }
  }

  // 다시 연 편집본(새 번호)으로 같은 입력의 미리보기를 새로 짓고 「미리보기를 갱신했습니다」 를 알린다 — 한 번만.
  useEffect(() => {
    const notice = refresh.current
    if (notice === null || !draftId) return
    refresh.current = null
    if (!open) return
    void run(false).then(() => tellInfo(notice))
    // oxlint-disable-next-line react-hooks/exhaustive-deps -- 새 번호가 올 때만 다시 짓는다(입력 · 미리보기는 그때 값)
  }, [draftId, open])

  const texts = context?.texts
  const locked = review === null
  const limit = texts?.csvLimitMb ?? 50
  // 올린 파일 — 상한을 넘으면 받지 않는다(지금 max_upload_size). 비우면 입력 칸도 비운다.
  const choose = (chosen: File | null) => {
    if (chosen && chosen.size > limit * 1024 * 1024) {
      tellError(T.tooBig(limit))
      chosen = null
    }
    setFile(chosen)
    setReview(null)
    if (!chosen && fileInput.current) fileInput.current.value = ''
  }
  return (
    // 공용 붙여넣기 창(ui/kit/PasteWindow — 옛 겉 stl): 창 크기 손잡이 · 크기 기억은 다섯 붙여넣기 창 한 꼴(기억 칸 capa-paste-size:import).
    // 작업 단추 줄은 DOM 차례로는 글 칸 위지만 tables.css(display: contents · order: -1)가 제목 옆에 세운다 — 보드 답 D2-POPUP P1 「이미 이 꼴」.
    // 그 줄을 PasteWindow actions 칸으로 넘기고 재배치 규칙을 걷는 일은 규격 ③(접힘 꼴을 같이 옮겨야 함).
    <PasteWindow
      look="stl"
      title={texts?.title ?? '엑셀·CSV로 한꺼번에'}
      icon="upload_file"
      open={open}
      onClose={close}
      name="equipment_import_dialog"
      width={dialogWidth('large')}
      sizeKey={PASTE_SIZE_KEY}
    >
      <div className="eq-import">
        <div className="eq-import-actions" data-key="capa_paste_actions_equipment_import">
          <StButton icon="preview" busy={busy} onClick={() => void run(false)} name="equipment_import_preview_v1">
            {T.preview}
          </StButton>
          <StButton
            kind="primary"
            icon="input"
            disabled={locked || busy}
            help={locked ? texts?.lockedHelp : null}
            onClick={() => void run(true)}
            name="equipment_import_apply_v1"
          >
            {texts?.applyLabel ?? '편집본에 넣기'}
          </StButton>
          <span className="eq-dt-spacer" />
          {target ? (
            <a className="stl-button stl-button-secondary" href={templateHref(target)} download data-key={`equipment_import_template_${tableSlug(target)}`}>
              <Icon name="download" />
              <span>{texts?.templateLabel ?? 'CSV 양식 다운로드'}</span>
            </a>
          ) : null}
        </div>
        <Select
          label={T.target}
          options={(context?.targets ?? []).map((value) => ({ value, label: value }))}
          value={target || null}
          onChange={(value) => {
            setTarget(value)
            setReview(null)
          }}
          name="equipment_import_target_v1"
        />
        {context?.layout ? (
          <Checkbox label={texts?.layoutLabel ?? ''} help={texts?.layoutHelp} checked={layout} onChange={setLayout} name="equipment_import_paste_layout_v1" />
        ) : null}
        <div className="eq-import-inputs">
          <div className="eq-import-paste">
            {/* 글 칸 높이는 지금 paste_text_area(height=220 — 글 상자 190, 두 앱 잰 값) — 창 크기를 정하면 그 높이를 따른다(공용 붙여넣기 창). */}
            <TextArea label={T.paste} value={text} onChange={setText} height={190} name="equipment_import_clipboard_v1" />
          </div>
          <div className="eq-import-upload">
            <label className="stl-label" htmlFor="equipment_import_upload_v1">
              {T.upload}
            </label>
            <div
              className="eq-upload-box"
              data-key="equipment_import_upload_v1"
              onDragOver={(event) => event.preventDefault()}
              onDrop={(event) => {
                event.preventDefault()
                choose(event.dataTransfer.files[0] ?? null)
              }}
            >
              <input
                id="equipment_import_upload_v1"
                ref={fileInput}
                className="eq-upload-input"
                type="file"
                accept=".csv,text/csv"
                onChange={(event) => choose(event.currentTarget.files?.[0] ?? null)}
              />
              <Icon name="cloud_upload" className="eq-upload-icon" />
              <span className="eq-upload-words">
                <span>{T.drop}</span>
                <span className="capa-caption">{T.limit(limit)}</span>
              </span>
              <StButton onClick={() => fileInput.current?.click()} name="equipment_import_browse_v1">
                {T.browse}
              </StButton>
            </div>
            {file ? (
              <div className="eq-upload-file">
                <Icon name="description" />
                <span>{file.name}</span>
                <span className="capa-caption">{T.size(file.size)}</span>
                <button type="button" className="eq-icon-button" aria-label={T.remove} onClick={() => choose(null)}>
                  <Icon name="close" />
                </button>
              </div>
            ) : null}
          </div>
        </div>
        {review ? (
          <section className="eq-import-review" data-testid="equipment_import_review">
            <p className="eq-import-head">
              <strong>{review.head}</strong>
              {review.split ? ` · ${review.split}` : ''}
            </p>
            <div className="eq-import-metrics">
              {review.metrics.map((metric) => (
                <Metric key={metric.label} label={metric.label} value={metric.value} />
              ))}
            </div>
            <div className="eq-import-scroll">
              <table className="eq-import-table">
                <thead>
                  <tr>
                    {review.changes.columns.map((column) => (
                      <th key={column} scope="col">
                        {column}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {review.changes.rows.map((row, index) => (
                    <tr key={index}>
                      {row.map((cell, column) => (
                        <td key={column}>{cell}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        ) : null}
      </div>
    </PasteWindow>
  )
}
