// Purpose: `Past Data` 탭 — 맨 위 작업 줄(과거 구간 저장 + 변경 메모)과 세 표 상자(월별 · 계획 · 확보율).
// 표마다 「Excel 붙여넣기」 를 누르면 그
// 상자 안에 붙여넣기 칸이 펴지고(한 번에 한 표), 「붙여넣기 읽기」 가 서버에서 읽어(쓰지 않음 — F13) 브라우저 대기로 든다(Q8 가).
// 저장은 대기 표만 갈아 끼우고 나머지는 서버가 DB 에서 다시 읽은 저장본으로 합친다(F14 — 지금 merged_past_tables).
import { useEffect, useState } from 'react'
import { alertsStore } from '../../state/alerts.ts'
import { ExpanderHeadParts } from '../../ui/ExpanderHead.tsx'
import { Icon } from '../../ui/Icon.tsx'
import { pastTemplateHref, refusalText, send, type Past, type PastTable, type SettingsData } from './api.ts'
import { Box, Button, Caption, Heading, NoticeLine, SaveRow, useNote, useSaver } from './parts.tsx'
import { hasPastDraft, pastDraft, usePastDraft, type PendingTable } from './pending.ts'

type T = Record<string, string>

function PreviewTable(props: { columns: string[]; rows: (string | number | null)[][]; label: string }) {
  return (
    <div className="hs-table-scroll hs-table-tall">
      <table className="hs-table" aria-label={props.label}>
        <thead>
          <tr>
            {props.columns.map((column) => (
              <th key={column}>{column}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {props.rows.map((row, index) => (
            // oxlint-disable-next-line no-array-index-key
            <tr key={index}>
              {row.map((cell, at) => (
                // oxlint-disable-next-line no-array-index-key
                <td key={at} data-align={typeof cell === 'number' ? 'right' : undefined}>
                  {cell === null ? '' : String(cell)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function PastTableBox(props: { data: SettingsData; table: PastTable; pending: PendingTable | undefined; open: boolean; onOpen: (name: string | null) => void }) {
  const t = props.data.texts.past as T
  const { table, pending } = props
  const [text, setText] = useState('')
  const [expanded, setExpanded] = useState(false)
  const reader = useSaver(`past_read_${table.name}`, '읽지 못했습니다')
  const readOnly = props.data.read_only
  // 칸을 편 회차에 한 번 알린다(지금 announce_on_open — 닫았다 다시 펴면 다시). 재료를 다시 받아도(창 초점 등) 같은 글이면
  // 다시 알리지 않게 글 값만 본다.
  const { code, kind, level, short, full } = table.opening
  useEffect(() => {
    if (props.open && !readOnly) alertsStore.getState().ingest([{ code, kind, level, short, full }], { title: 'HOME', href: '' })
  }, [props.open, readOnly, code, kind, level, short, full])
  const current = pending ?? { columns: table.columns, rows: table.rows }
  const counts = `저장 ${table.count.toLocaleString('ko-KR')}행${pending ? ` · 대기 ${pending.rows.length.toLocaleString('ko-KR')}행` : ''}`
  const read = async () => {
    try {
      const answer = await send<{ table: string; columns: string[]; rows: (string | number | null)[][]; message: string }>(
        'POST',
        '/profiles/past-data/parse',
        { table: table.name, text },
      )
      pastDraft.put(table.name, { columns: answer.columns, rows: answer.rows })
      reader.setNotice({ kind: 'success', text: answer.message })
      setText('')
      props.onOpen(null)
    } catch (error) {
      reader.setNotice({ kind: 'error', text: refusalText(error, '읽지 못했습니다') })
    }
  }
  return (
    <Box name={`home_past_${table.name}`}>
      <h4 className="hs-heading-title">
        <Icon name={table.icon} />
        <span>{table.title}</span>
      </h4>
      {readOnly ? (
        <Caption>{`저장 ${table.count.toLocaleString('ko-KR')}행`}</Caption>
      ) : (
        <div className="hs-row hs-row-center">
          <Button name={`home_past_clipboard_${table.name}_open`} label={t.paste ?? ''} icon="content_paste" onClick={() => props.onOpen(table.name)} />
          <span className="hs-caption">{counts}</span>
        </div>
      )}
      {props.open && !readOnly ? (
        <div className="hs-paste" data-key={`home_past_clipboard_${table.name}`}>
          <label className="hs-label" htmlFor={`past_paste_${table.name}`}>
            {table.title} 붙여넣기
          </label>
          <textarea
            id={`past_paste_${table.name}`}
            className="hs-input hs-textarea"
            value={text}
            placeholder={table.columns.join('\t')}
            onChange={(event) => setText(event.target.value)}
          />
          {/* 작업 줄 — 「붙여넣기 읽기」 · 「닫기」 오른쪽에 양식 내려받기(지금 paste_action_row). 덮어쓰기 · 양식 규칙은 칸을 편 회차의
              알림(PA-01)이 말한다 — 칸 안에 글을 두지 않는다. */}
          <div className="hs-row hs-row-center">
            <Button name={`home_past_clipboard_${table.name}_read`} label={t.read ?? ''} icon="content_paste" primary onClick={() => void read()} />
            <Button name={`home_past_clipboard_${table.name}_close`} label={t.close ?? ''} icon="close" onClick={() => props.onOpen(null)} />
            <a className="hs-button" data-key={`home_past_download_${table.name}`} href={pastTemplateHref(table.name)} download={`PAST_${table.name}.csv`}>
              <Icon name="download" />
              <span>{t.template ?? 'CSV 양식 다운로드'}</span>
            </a>
          </div>
        </div>
      ) : null}
      <NoticeLine notice={reader.notice} />
      {current.rows.length ? (
        readOnly ? (
          <PreviewTable columns={current.columns} rows={current.rows} label={table.title} />
        ) : (
          // 머리는 펼침 머리 한 벌(ui/ExpanderHead — 지금 st.expander(icon=preview): 아이콘만 · 마우스를 올리면 세모, 33px · 바탕 없음).
          // 팝업을 닫으면 본문이 걷혀 다시 열면 접힌 채다(지금 키 단 st.expander 도 팝업을 다시 열면 접힘 — 두 앱 장면 w10-scr-b exp).
          <div className="hs-expander capa-exp" data-open={expanded || undefined}>
            <button type="button" className="hs-expander-head capa-exp-head" data-icon="" aria-expanded={expanded} onClick={() => setExpanded(!expanded)}>
              <ExpanderHeadParts icon="preview" open={expanded} label={`현재 ${current.rows.length.toLocaleString('ko-KR')}행 확인`} />
            </button>
            {/* 몸 칸 하나 — 펼침 한 벌(.capa-exp > .capa-exp-head + *)의 위 가름줄 · 안쪽 1rem 이 테를 두른 표 상자가 아니라 몸에 든다
                (지금 st.expander 몸 안 st.dataframe(height=240) — 머리 아래 → 표 15 · 옆 14). */}
            {expanded ? (
              <div className="hs-expander-body">
                <PreviewTable columns={current.columns} rows={current.rows} label={table.title} />
              </div>
            ) : null}
          </div>
        )
      ) : null}
    </Box>
  )
}

export function PastTab(props: { data: SettingsData; profile: Past }) {
  const { data, profile } = props
  const t = data.texts.past as T
  const drafts = usePastDraft()
  const [note, setNote] = useNote('home_past_save')
  const [open, setOpen] = useState<string | null>(null)
  const saver = useSaver('home_past_save')
  const pending = hasPastDraft(drafts)
  const save = () =>
    void saver.run(
      'PUT',
      '/profiles/past-data',
      { tables: Object.fromEntries(Object.entries(drafts).map(([name, table]) => [name, { rows: table.rows }])), note, expected_version: profile.version },
      (answer) => {
        if (answer.status === 'saved') pastDraft.clear()
      },
    )
  return (
    <div className="hs-stack">
      <Box name="home_past_data">
        <Heading icon={t.icon ?? ''} title={t.title ?? ''} caption={profile.caption} />
        {data.read_only ? null : (
          <SaveRow
            name="home_past"
            label={t.save ?? ''}
            help={t.save_help ?? ''}
            busy={saver.busy}
            disabled={!pending}
            tip={t.save_locked}
            note={note}
            setNote={setNote}
            noteLabel={data.texts.note_label}
            placeholder={t.note_placeholder}
            onSave={save}
          />
        )}
        <NoticeLine notice={saver.notice} />
      </Box>
      {profile.tables.map((table) => (
        <PastTableBox key={`${table.name}:${profile.version}`} data={data} table={table} pending={drafts[table.name]} open={open === table.name} onOpen={setOpen} />
      ))}
    </div>
  )
}
