// Purpose: Admin 「서버 시작 점검」 몸 — 지금 container_start_check 펼침과 같은 차례(시작 기록 · 단계 표 · 사실 줄 · 지금 토큰 ·
// 비었던 CD 환경변수 · pip 출력 끝)를 창구 /admin/start-check 값으로 그린다. 「복사」 는 면 제목 줄 오른쪽(index.tsx 의 면 머리)에 선다.
// 보이지 않는 서버(개발 PC)는 목록 줄이 서지 않는다. 고를 때마다 다시 읽는다(index.tsx) — 메모리 · 부하 · 지금 토큰은 이 프로세스의 지금 값.
import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { getJson } from '../../api/client.ts'
import type { Column, TableBlock } from '../../api/types.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { SCREEN, send, type RawTable } from './api.ts'
import { Dialog } from '../../ui/kit/Dialog.tsx'
import { Button, DiagnosticCopy, flash, Notice } from './parts.tsx'

/** 창구 값 칸 이름 — 서버 start_check_view.BLOCK. */
export const START_CHECK_BLOCK = `${SCREEN}/start_check`
/** 면 열쇠 — 지금 EXPANDER_KEY 와 같은 이름. */
export const START_CHECK_NAME = 'admin_area_container_start_check'
/** 「그 화면으로」 대상의 종류 — 지금 START_CHECK_TARGET_KIND. */
export const START_CHECK_TARGET = 'start_check'
/** 「복사」 열쇠 — 지금 COPY_KEY. */
export const START_CHECK_COPY = 'container_start_check'

export type Part = { kind: 'strong' | 'code' | 'text'; text: string }
type StepColumn = RawTable['columns'][number] & { px?: number }
/** 단계 표 — 읽기 표 꼴에 칸 폭(px)을 더한 것. */
export type StepTable = Omit<RawTable, 'columns'> & { columns: StepColumn[] }
type TokenButton = { label: string; help: string; disabled: boolean; title: string; input: string; apply: string }
export type StartCheck =
  | { visible: false }
  | {
      visible: true
      icon: string
      title: string
      /** 목록 줄 둘째 줄 — 제목 끝 판정 · 점(D4-A). */
      verdict?: string
      tone?: 'ok' | 'wait' | 'bad'
      copy: string
      /** 결과 파일을 못 읽었거나 없는 서버 — 까닭 한 단락만. */
      notice?: Part[]
      caption?: Part[]
      steps?: StepTable
      facts?: Part[][]
      token?: { line: Part[]; button: TokenButton | null }
      missing?: Part[] | null
      pip?: { label: string; lines: string[] } | null
    }
type StartCheckAnswer = { blocks: Record<string, StartCheck> }

/** 질의 키 — 토큰을 넣으면 낡게 한다(「지금 토큰」 줄 · 복사 글이 새 토큰을 싣게). */
export const START_CHECK_KEY = [SCREEN, 'start_check'] as const

export function useStartCheck(enabled: boolean) {
  return useQuery({
    queryKey: START_CHECK_KEY,
    queryFn: () => getJson<StartCheckAnswer>('/admin/start-check'),
    staleTime: 30_000,
    enabled,
    retry: false,
  })
}

/** 글 조각 — 굵게 라벨 · 줄 안 코드 · 글. 사람 값은 글자로만 넣는다(HTML 로 넣지 않는다). */
export function Parts(props: { parts: Part[] }) {
  return (
    <>
      {props.parts.map((part, index) =>
        part.kind === 'strong' ? (
          <strong key={index}>{part.text}</strong>
        ) : part.kind === 'code' ? (
          <code key={index}>{part.text}</code>
        ) : (
          <span key={index}>{part.text}</span>
        ),
      )}
    </>
  )
}

/** 단계 표 — 칸 폭(px)은 서버가 지금 step_column_config 그대로 싣는다(까닭 칸이 잘리지 않게). */
export function stepTable(raw: StepTable): TableBlock {
  const columns: Column[] = raw.columns.map((column) => ({
    name: column.name,
    label: column.label,
    kind: 'text',
    align: 'left',
    ...(column.px ? { px: column.px } : {}),
  }))
  const rows = raw.rows.map((row) =>
    row.map((cell) =>
      cell !== null && typeof cell === 'object' ? { value: cell.value, text: cell.text } : { value: cell, text: cell === null ? '' : String(cell) },
    ),
  )
  return { columns, rows, height: 'content', ...(raw.csv !== undefined ? { csv: raw.csv } : {}) }
}

function TokenRow(props: { line: Part[]; button: TokenButton | null }) {
  const client = useQueryClient()
  const [open, setOpen] = useState(false)
  const [value, setValue] = useState('')
  const [refusal, setRefusal] = useState<string | null>(null)
  const close = () => {
    setOpen(false)
    setValue('')
    setRefusal(null)
  }
  const submit = async () => {
    const answer = await send('PUT', '/admin/bdq-login/token', { token: value })
    // 받은 자리에서 곧바로 비운다 — 거절로 창이 남아도 토큰이 칸에 머물지 않는다(지금 세션 칸 pop 과 같은 뜻).
    setValue('')
    if (!answer.ok) {
      setRefusal(answer.message)
      return
    }
    close()
    flash(answer.message)
    // 넣은 토큰을 「지금 토큰」 줄 · 복사 글에 곧바로 — 지금 앱은 넣은 뒤 회차가 다시 읽는다.
    void client.invalidateQueries({ queryKey: START_CHECK_KEY })
  }
  const button = props.button
  return (
    <div className="adm-row" data-key="admin_area_bdq_token_row">
      {button ? (
        <Button label={button.label} icon="key" disabled={button.disabled} help={button.help} onClick={() => setOpen(true)} name="admin_area_bdq_token_open" />
      ) : null}
      <p className="adm-caption">
        <Parts parts={props.line} />
      </p>
      {open && button ? (
        <Dialog look="adm" open title={button.title} onClose={close} onEnter={() => void submit()}>
          {/* Enter 는 팝업 부품이 받아 이 폼의 제출로 가지 않는다(한 번만 넣는다) — 제출은 단추 몫. */}
          <form
            className="adm-row"
            onSubmit={(event) => {
              event.preventDefault()
              void submit()
            }}
          >
            <input
              className="adm-input"
              aria-label={button.input}
              type="password"
              autoComplete="new-password"
              value={value}
              onChange={(event) => setValue(event.target.value)}
            />
            <Button label={button.apply} icon="key" kind="primary" type="submit" />
          </form>
          {refusal ? (
            <Notice kind="error" icon="block">
              {refusal}
            </Notice>
          ) : null}
        </Dialog>
      ) : null}
    </div>
  )
}

/** 면 몸 — 지금 render_container_start_check 차례(「복사」 는 면 머리 몫이라 `bare` 면 그리지 않는다). */
export function StartCheckBody(props: { section: Extract<StartCheck, { visible: true }>; bare?: boolean }) {
  const section = props.section
  const copy = props.bare ? null : <DiagnosticCopy text={section.copy} name={START_CHECK_COPY} />
  if (section.notice) {
    return (
      <>
        {copy}
        <p className="adm-caption">
          <Parts parts={section.notice} />
        </p>
      </>
    )
  }
  return (
    <>
      {copy}
      {section.caption ? (
        <p className="adm-caption">
          <Parts parts={section.caption} />
        </p>
      ) : null}
      {section.steps ? <DataTable screen={SCREEN} name="container_start_check_steps" table={stepTable(section.steps)} label="서버 시작 점검" /> : null}
      {section.facts?.length ? (
        <p className="adm-caption" data-key="admin_area_container_start_check_facts">
          {section.facts.map((line, index) => (
            <span key={index}>
              {index ? <br /> : null}
              <Parts parts={line} />
            </span>
          ))}
        </p>
      ) : null}
      {section.token ? <TokenRow line={section.token.line} button={section.token.button} /> : null}
      {section.missing ? (
        <p className="adm-caption">
          <Parts parts={section.missing} />
        </p>
      ) : null}
      {section.pip ? (
        <>
          <p className="adm-caption">{section.pip.label}</p>
          <pre className="st-code">{section.pip.lines.join('\n')}</pre>
        </>
      ) : null}
    </>
  )
}
