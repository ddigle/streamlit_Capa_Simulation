// Purpose: 설비 마스터 표 보기 자리 잇기 — 쌍 옮김(남의 저장 뒤 합쳐지지 않는 쌍 · 고른 쌍 바꿈)으로 설비 마스터가 새 쌍으로 다시 설 때 앞
// 표의 굴림(가로 · 세로)과 고른 칸(줄 · 칸)을 잇는다. 지금 앱 설비 마스터 표(grid 부품)는 같은 자리에서 새 쌍 자료로 다시 그려 그 칸 ·
// 굴림을 지킨다(9차 두 앱 장면 — 첫 칸 고침이 쌍을 옮긴 회차). 같은 쌍에서 다시 선 표(표 고르기를 바꿨다 돌아옴 · 버리고 불러오기)는
// 지금 앱도 처음으로 돌아가 잇지 않는다.

export type GridView = { pair: string; left: number; top: number; rowId: string | null; col: number }

let held: GridView | null = null
let tableSwitch = false

/** 표 고르기를 바꿔 설비 마스터 표가 내려간다 — 그 표는 자리를 적지 않는다(지금 앱도 돌아오면 처음으로 — 쌍이 옮겨져도). */
export function noteTableSwitch(): void {
  tableSwitch = true
  held = null
}

/** 표가 내려갈 때 그 표가 선 쌍과 보기 자리를 적어 둔다(표 고르기로 내려간 표는 걷는다). */
export function keepGridView(view: GridView): void {
  if (tableSwitch) {
    tableSwitch = false
    held = null
    return
  }
  held = view
}

/** 새로 선 표가 받는다 — 앞 표가 다른 쌍에서 섰을 때만(쌍 옮김) 돌려주고 한 번 쓰면 걷는다. */
export function takeGridView(pair: string): GridView | null {
  const view = held
  held = null
  return view && view.pair !== pair ? view : null
}

/** 시험용 — 적어 둔 자리 · 표 고르기 표지를 걷는다. */
export function clearGridView(): void {
  held = null
  tableSwitch = false
}
