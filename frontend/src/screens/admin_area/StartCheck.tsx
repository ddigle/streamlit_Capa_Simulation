// Purpose: Admin 「서버 시작 점검」 펼침 — 지금 container_start_check 펼침과 같은 차례(복사 · 시작 기록 · 단계 표 · 사실 줄 · 지금 토큰 ·
// 비었던 CD 환경변수 · pip 출력 끝)를 창구 /admin/start-check 값으로 그린다. 보이지 않는 서버(개발 PC)는 아무것도 그리지 않는다.
// 이 조각은 스스로 묻는다 — Admin Area 몸(index.tsx)에 꽂는 한 줄(BdqPanel 앞 — 지금 admin_area.py 차례)은 그 화면 주인이 쓴다.
// 알림 AD-01 · AD-26 의 「그 화면으로」 대상(start_check)이 오면 펼침을 연다(지금 open_start_check — UI-NAV-01).
import { useEffect, useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { getJson } from '../../api/client.ts'
import type { Column, TableBlock } from '../../api/types.ts'
import { GOTO_TARGET, gotoTarget } from '../../state/goto.ts'
import { useScreenValue, writeScreenValue } from '../../state/screenValues.ts'
import { DataTable } from '../../ui/DataTable.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { SCREEN, send, type RawTable } from './api.ts'
import { Button, DiagnosticCopy, Dialog, flash, Notice } from './parts.tsx'

/** 창구 값 칸 이름 — 서버 start_check_view.BLOCK. */
export const START_CHECK_BLOCK = `${SCREEN}/start_check`
/** 펼침 열쇠 — 지금 EXPANDER_KEY 와 같은 이름(편 상태는 화면 값 칸 — 다녀와도 그대로). */
export const START_CHECK_NAME = 'admin_area_container_start_check'
/** 「그 화면으로」 대상의 종류 — 지금 START_CHECK_TARGET_KIND. */
export const START_CHECK_TARGET = 'start_check'
const COPY_NAME = 'container_start_check'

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
        <Dialog title={button.title} onClose={close}>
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

/** 펼침 몸 — 지금 render_container_start_check 차례. */
export function StartCheckBody(props: { section: Extract<StartCheck, { visible: true }> }) {
  const section = props.section
  if (section.notice) {
    return (
      <>
        <DiagnosticCopy text={section.copy} name={COPY_NAME} />
        <p className="adm-caption">
          <Parts parts={section.notice} />
        </p>
      </>
    )
  }
  return (
    <>
      <DiagnosticCopy text={section.copy} name={COPY_NAME} />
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

/** Admin Area 에 꽂는 펼침 하나 — 보이지 않는 서버 · 아직 받지 못함 · 받지 못함(잠김 403 은 Admin 몸이 이미 판을 세운다)은 그리지 않는다. */
export function StartCheckPanel(props: { enabled?: boolean }) {
  const answer = useStartCheck(props.enabled ?? true)
  const section = answer.data?.blocks[START_CHECK_BLOCK]
  const [open, setOpen] = useScreenValue(SCREEN, `expander.${START_CHECK_NAME}`, false)
  const [held] = useScreenValue<unknown>(SCREEN, GOTO_TARGET, null)
  const { refetch } = answer
  // 펼칠 때마다 다시 읽는다 — 메모리 · 부하 · 지금 토큰은 이 프로세스의 지금 값이다(지금 앱은 회차마다 다시 짓는다). 「복사」 가
  // 화면을 연 때의 낡은 값을 넘기지 않게.
  useEffect(() => {
    if (open) void refetch()
  }, [open, refetch])
  // 알림 「그 화면으로」 가 이 펼침을 대상으로 들고 왔으면 연다 — 대상 칸은 한 번 쓰고 비운다(takeGotoTarget 과 같은 뜻).
  useEffect(() => {
    const target = gotoTarget(held)
    if (!target || target.kind !== START_CHECK_TARGET) return
    writeScreenValue(SCREEN, GOTO_TARGET, null)
    setOpen(true)
  }, [held, setOpen])
  if (!section || !section.visible) return null
  return (
    <section className="adm-expander" data-key={START_CHECK_NAME} data-open={open || undefined}>
      <button type="button" className="adm-expander-head" aria-expanded={open} onClick={() => setOpen(!open)}>
        <Icon name={section.icon} />
        <span>{section.title}</span>
        <Icon name={open ? 'expand_less' : 'expand_more'} className="adm-expander-chevron" />
      </button>
      {open ? (
        <div className="adm-expander-body">
          <StartCheckBody section={section} />
        </div>
      ) : null}
    </section>
  )
}
