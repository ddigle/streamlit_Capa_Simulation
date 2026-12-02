// Purpose: 설비 편집 미저장 표지 — 저장하지 않은 설비 편집이 있으면 설비 시나리오 줄 배지 · 머리 띠 꼬리를 「미저장 변경」 꼴로 바꾼다.
// 설비 편집 미저장 표지 — 그 탭에 저장하지 않은 설비 편집(설비 마스터 · Space 배치 서버 편집본)이 있으면 조회 조건 패널의 설비
// 시나리오 줄에 배지 「미저장 변경」(낡았으면 「· 최신 rM 있음」) · 값 칸 주황 띠를 달고, 머리 띠 아래 줄 꼬리를 「… · 미저장 변경」
// 으로 바꾼다(지금 render_equipment_scenario_row · equipment_header_suffix(unsaved=True)). 잠근 꼴(값 칸 끝 「(고정)」 — 공정 Capa
// 상세 HOME 방문)에는 달지 않고 팝업도 열지 않는다. 글은 서버가 짓는다(결정 4).
import type { EquipmentUnsaved } from '../api/equipmentScenario.ts'
import type { ConditionRow, Conditions } from '../api/types.ts'

function isEquipment(row: ConditionRow): boolean {
  return row.slug === 'equipment' || row.slug === 'equipment_scenario'
}

function isLocked(row: ConditionRow, mark: string | undefined): boolean {
  return Boolean(mark) && row.value.trimEnd().endsWith(mark as string)
}

export function withEquipmentUnsaved(
  conditions: Conditions | undefined,
  suffix: string | null,
  unsaved: EquipmentUnsaved | undefined,
): { conditions: Conditions | undefined; suffix: string | null; locked: (shown: Conditions | undefined) => boolean } {
  const mark = unsaved?.locked_mark
  const locked = (shown: Conditions | undefined): boolean => {
    const row = shown?.rows.find(isEquipment)
    return row ? isLocked(row, mark) : false
  }
  if (!unsaved?.unsaved || !conditions) return { conditions, suffix, locked }
  const row = conditions.rows.find(isEquipment)
  if (!row || isLocked(row, mark)) return { conditions, suffix, locked }
  const rows = conditions.rows.map((item) => (item === row ? { ...item, status: unsaved.badge, pending: true } : item))
  return { conditions: { ...conditions, rows }, suffix: unsaved.suffix ?? suffix, locked }
}
