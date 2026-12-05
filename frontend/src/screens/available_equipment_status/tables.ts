// Purpose: 설비 마스터 ② 창구 — 비가동 일정 작은 편집표(읽기 · 「편집본에 적용」 · 「삭제 확정」) · 한 단계 되돌리기 · 「엑셀·CSV로 한꺼번에」 (미리보기 · 편집본에 넣기) · 메뉴 「엑셀·CSV」(양식 · 현재 데이터).
// 편집본은 서버가 번호 뒤에 든다(결정 7) — 적용 전 편집만
// 브라우저가 쥔다(지금 st.data_editor 의 적용 전 편집과 같은 자리). 글은 서버가 짓는다(결정 4).
import { API_PREFIX, ApiError } from '../../api/client.ts'
import type { AlertNote } from '../../api/types.ts'
import { send } from './api.ts'

export type TableColumn = { name: string; kind: 'text' | 'choice' | 'date'; required: boolean; pinned?: boolean; options?: string[] }

export type DowntimePayload = {
  target: string
  rev: number
  /** 이 표의 판(보이는 줄 지문) — 적용 전 편집을 넣는 요청이 돌려준다. 다르면 서버가 409 stale_table 로 거절한다. */
  version: string
  base: string
  columns: TableColumn[]
  rows: string[][]
  keys: string[][]
  readOnly: string | null
  stale: boolean
  staleLock: string | null
  deleteLock: string | null
  /** 표 막대 CSV 를 세우나(그 표를 고치는 등급 — 지금 toolbar_scope(TABLE_ACTIONS[비가동])). */
  csv?: boolean
  filters: Record<string, string[]>
  texts: {
    applyHelp: string
    deleteHelp: string
    selectHelp: string
    matchingHelp: string
    nothingChosen: string
    deletionValue: string
  }
}

/** 오른쪽 칸 · 머리 수 — 편집본 창구와 같은 몫(Master 가 받아 덮는다). */
export type SideReply = { rev: number; base: string; summary: Record<string, number>; changes: unknown }

export type TableReply = SideReply & { table: DowntimePayload; notices?: AlertNote[]; changed?: boolean; deleted?: number }

/** 보내는 줄 — `at` 은 그 줄이 나온 편집본 자리(새 줄은 null). 서버가 되돌리기 자리 판정에 쓴다. */
export type SentRow = { at: number | null; cells: string[] }

/** 적용 전 편집 — 보낼 줄과 그 줄이 나온 표 판. */
export type Unapplied = { rows: SentRow[]; version: string }

/** 적용 전 편집이 나온 표가 그 사이 편집본에서 바뀌어 거절됐나(설비 마스터 표 op 의 딸린 비가동 변경 등) — 표를 다시 읽는다. */
export function staleTable(error: unknown): boolean {
  return error instanceof ApiError && error.code === 'stale_table'
}

// 읽기 셋(비가동 표 · 가져오기 재료 · 메뉴 「엑셀·CSV」)도 편집본 번호를 들고 가므로 쓰기와 같은 `send` 로 부른다 — 남의 저장 뒤 첫
// 요청이 읽기여도 옛 번호 답(200 draftMoved)을 받아 설비 마스터가 다시 열고 부른 자리는 알리지 않는다(ES6 (가) — 지금 앱은 오류 줄 ·
// 콘솔 409 가 없다).
export function readDowntime(draftId: string): Promise<TableReply> {
  return send<TableReply>('GET', `/equipment/drafts/${draftId}/tables/downtime`)
}

export function applyDowntime(draftId: string, unapplied: Unapplied): Promise<TableReply> {
  return send<TableReply>('PUT', `/equipment/drafts/${draftId}/tables/downtime`, unapplied)
}

export function deleteDowntime(draftId: string, keys: string[][], unapplied: Unapplied | null): Promise<TableReply> {
  return send<TableReply>('POST', `/equipment/drafts/${draftId}/tables/downtime/delete`, unapplied ? { keys, ...unapplied } : { keys })
}

export type ImportTexts = {
  title: string
  opening: string
  applyLabel: string
  lockedHelp: string
  layoutLabel: string
  layoutHelp: string
  csvLimitMb: number
  templateLabel: string
}

export type ImportContext = { targets: string[]; layout: boolean; texts: ImportTexts; opening?: AlertNote }

export type ImportReview = {
  token: string
  target: string
  head: string
  split: string | null
  metrics: { label: string; value: string }[]
  changes: { columns: string[]; rows: string[][] }
  notices: AlertNote[]
}

/** 미리보기 · 넣기 답 — 사용자가 고칠 거절(미리보기 거부 글 · 입력 없음 · 둘 다)은 200 + `refused`(콘솔에 요청 실패가 남지 않게 —
 *  지금 팝업 거부처럼). */
export type ImportReply = {
  applied: boolean
  review?: ImportReview
  message?: string
  notices?: AlertNote[]
  draft?: unknown
  refused?: { code: string; message: string; status: number }
}

export type ImportInput = { target: string; text: string; csv: string | null; file_name: string | null; paste_layout: boolean }

export function importContext(draftId: string): Promise<ImportContext> {
  return send<ImportContext>('GET', `/equipment/drafts/${draftId}/import`)
}

export function previewImport(draftId: string, input: ImportInput): Promise<ImportReply> {
  return send<ImportReply>('POST', `/equipment/drafts/${draftId}/import/preview`, input)
}

export function applyImport(draftId: string, input: ImportInput, token: string): Promise<ImportReply> {
  return send<ImportReply>('POST', `/equipment/drafts/${draftId}/import/apply`, { ...input, token })
}

export type FileItem = { kind: 'template' | 'current'; target: string; label: string; block: string; file_name: string }

export type FilesPayload = {
  blocks: Record<string, { file_name: string; base64: string }>
  menu: { visible: boolean; label: string; importLabel: string; targets: string[]; caption: string; captionHelp: string; items: FileItem[] }
}

export function readFiles(draftId: string | null): Promise<FilesPayload> {
  return send<FilesPayload>('GET', '/equipment/files', undefined, draftId ? `?draft=${encodeURIComponent(draftId)}` : '')
}

const TEMPLATE_SLUGS: Record<string, string> = { '설비 마스터': 'master', '기존 보유대수': 'baseline', '비가동 일정': 'downtime' }

/** 표 이름의 주소 낱말(master · baseline · downtime). */
export function tableSlug(target: string): string {
  return TEMPLATE_SLUGS[target] ?? 'downtime'
}

/** 고른 표의 양식 주소(<a download> — 머리 없이도 서는 읽기 창구). */
export function templateHref(target: string): string {
  return `${API_PREFIX}/equipment/templates/${tableSlug(target)}`
}

/** base64 덩이를 파일로 내려받는다(지금 st.download_button — 화면 상태를 바꾸지 않는다). */
export function saveBase64(fileName: string, encoded: string): void {
  const binary = atob(encoded)
  const bytes = new Uint8Array(binary.length)
  for (let index = 0; index < binary.length; index += 1) bytes[index] = binary.charCodeAt(index)
  const url = URL.createObjectURL(new Blob([bytes], { type: 'text/csv' }))
  const link = document.createElement('a')
  link.href = url
  link.download = fileName
  document.body.append(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

/** 파일을 base64 글로(올린 CSV — 서버가 바이트로 읽는다). */
export function fileBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => {
      const text = String(reader.result ?? '')
      resolve(text.slice(text.indexOf(',') + 1))
    }
    reader.onerror = () => reject(reader.error ?? new Error('read'))
    reader.readAsDataURL(file)
  })
}
