// Purpose: 불러오기 줄 끝 메뉴 「엑셀·CSV」 — 지금 _render_data_menu 꼴.
// 맨 위 「엑셀·CSV로 한꺼번에」(팝업) → 양식 셋(그 표를 고치는 등급만) →
// 현재 데이터 캡션(무엇 · 저장본 · 편집본이 섞였나 — 풍선은 편집본이 언제 드나) → 현재 데이터 셋(실무자는 비가동 일정만). 열람 등급은
// 메뉴가 없다(`visible` — 편집본 창구의 비가동 등급 판정). 내려받을 바이트 · 파일 이름 · 이름표는 서버가 지금 화면과 같은 함수로
// 짓는다 — 메뉴를 열 때마다 그 순간의 편집본으로 새로 묻는다.
import { useEffect, useState } from 'react'
import { ApiError } from '../../api/client.ts'
import { alertsStore } from '../../state/alerts.ts'
import { Help, Popover, StButton } from '../../ui/stlike/stlike.tsx'
import { isDraftMoved, SCREEN } from './api.ts'
import { readFiles, saveBase64, templateHref, type FilesPayload } from './tables.ts'
import { TITLE } from './text.ts'

const FAILED = '서버에 닿지 않았습니다 — 잠시 뒤 다시 합니다.'
const LABEL = '엑셀·CSV'
const IMPORT_LABEL = '엑셀·CSV로 한꺼번에'

function MenuBody(props: { draftId: string | null; close: () => void; onImport: () => void }) {
  const { draftId } = props
  const [files, setFiles] = useState<FilesPayload | null>(null)

  useEffect(() => {
    let alive = true
    readFiles(draftId)
      .then((value) => {
        if (alive) setFiles(value)
      })
      .catch((error: unknown) => {
        // 옛 번호 답(편집본이 다른 저장본에서 다시 섬)은 알리지 않는다 — 설비 마스터가 다시 열고 메뉴는 새 번호로 다시 묻는다.
        if (!alive || isDraftMoved(error)) return
        const text = error instanceof ApiError ? (error.detail ?? FAILED) : FAILED
        alertsStore
          .getState()
          .ingest([{ id: `FL-04-${Date.now()}`, code: 'FL-04', kind: 'event', level: 'error', short: text, full: text }], { title: TITLE, href: SCREEN })
      })
    return () => {
      alive = false
    }
  }, [draftId])

  const menu = files?.menu
  const templates = menu?.items.filter((item) => item.kind === 'template') ?? []
  const current = menu?.items.filter((item) => item.kind === 'current') ?? []
  return (
    <div className="eq-data-menu" data-testid="equipment_data_menu">
      <StButton
        icon="upload_file"
        onClick={() => {
          // 팝업을 여는 단추가 판과 함께 걷힌다 — 판 단추(「엑셀·CSV」)로 초점을 옮기고 열어 팝업이 닫히면 그 단추로 돌아온다(지금
          // grid.js dialogFromMenu — 메뉴로 연 「엑셀·CSV로 한꺼번에」 는 닫힌 뒤 메뉴 단추로).
          const menuButton = document.activeElement?.closest('.stl-popover')?.querySelector<HTMLButtonElement>(':scope > button')
          props.close()
          menuButton?.focus()
          props.onImport()
        }}
        name="equipment_import_menu_v1"
      >
        {menu?.importLabel ?? IMPORT_LABEL}
      </StButton>
      {templates.map((item) => (
        <a key={item.block} className="stl-button stl-button-secondary" href={templateHref(item.target)} download={item.file_name} data-key={item.block}>
          <span className="capa-icon" aria-hidden="true">
            download
          </span>
          <span>{item.label}</span>
        </a>
      ))}
      {menu && current.length ? (
        // 값 한 줄 · 하는 법은 ⓘ 풍선 — 지금 st.caption(help=) 의 공용 풍선(title 아님).
        <p className="stl-caption eq-data-caption">
          <span>{menu.caption}</span>
          <Help text={menu.captionHelp} />
        </p>
      ) : null}
      {current.map((item) => (
        <StButton
          key={item.block}
          icon="download"
          onClick={() => {
            const block = files?.blocks[item.block]
            if (block) saveBase64(block.file_name, block.base64)
          }}
          name={item.block}
        >
          {item.label}
        </StButton>
      ))}
    </div>
  )
}

export function DataMenu(props: { draftId: string | null; visible: boolean; onImport: () => void }) {
  if (!props.visible) return null
  return (
    <Popover label={LABEL} name="equipment_master_data_menu_v1">
      {(close) => <MenuBody draftId={props.draftId} close={close} onImport={props.onImport} />}
    </Popover>
  )
}
