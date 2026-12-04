// Purpose: 저장된 설비 데이터가 없는 회차의 Main 머리 안내 — 지금 페이지 first_action(「설비 데이터 입력」 primary 단추 + 풍선)과
// _render_first_data_checklist(설비 마스터 · 비가동 일정 · 공정별 Cut-off 건수 줄 — 앞 둘에 「설비 마스터 탭에서 붙여넣기」). 단추는
// 모두 설비 마스터 탭 「엑셀·CSV로 한꺼번에」 팝업을 연다(지금 _open_master_import — 한 길). 글은 서버 덩이(@Summary/first_data).
import { StButton } from '../../ui/stlike/stlike.tsx'

/** 화면 값 칸 — 첫 데이터 단추가 설비 마스터의 「엑셀·CSV로 한꺼번에」 팝업을 청함(설비 마스터가 닫을 때 걷음). */
export const IMPORT_ASK = 'master.importAsk'

export type FirstDataBlock = {
  button: { label: string; icon: string; help: string } | null
  rows: { mark: string; title: string; count: string; action: string | null }[]
}

export function FirstData(props: { block: FirstDataBlock; onImport: () => void }) {
  const { block } = props
  return (
    <div className="eq-first-data" data-testid="equipment_first_data">
      {block.button ? (
        <StButton kind="primary" icon={block.button.icon} help={block.button.help} name="equipment_first_data_open_v1" onClick={props.onImport}>
          {block.button.label}
        </StButton>
      ) : null}
      {block.rows.map((row, index) => (
        <div key={row.title} className="eq-first-data-row">
          <span>
            {row.mark} <strong>{row.title}</strong> {row.count}
          </span>
          {row.action ? (
            <StButton icon="arrow_forward" name={index === 0 ? 'equipment_first_data_master_v1' : 'equipment_first_data_down_v1'} onClick={props.onImport}>
              {row.action}
            </StButton>
          ) : null}
        </div>
      ))}
    </div>
  )
}
