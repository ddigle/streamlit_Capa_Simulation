// Purpose: 시험 — 편집 표 줄의 짧은 이름은 서버가 실은 첫 식별 칸 자리(idKey)를 먼저 쓴다(고침 2바퀴 Δ1-4 · F37 D8): 기준 정보 껍데기처럼 칸 이름이 짧은 머리 글(「양산」)이어도 서버 적용 기록 칸 줄 글과 같은 칸, 자리가 없거나 틀리면 칸 이름으로 가른다.
import { describe, expect, it } from 'vitest'
import { GridStore, type GridShell } from '../model/store.ts'
import { shortRowName } from './rowName.ts'

// 기준 정보 편집 표 껍데기 꼴 — 칸 이름이 짧은 머리 글(양산구분 → 「양산」), 첫 칸이 그 갈래 칸인 합성 표.
function referenceLike(idKey?: number | null): GridShell {
  return {
    table: 'RQ_DEMO',
    title: '데모',
    keyCols: [{ name: '양산' }, { name: '공정' }],
    ...(idKey === undefined ? {} : { idKey }),
    valueCols: ['202611'],
    fmt: { kind: 'sig', digits: 6, int: false, min: 0, max: null, blankZero: false },
    rows: 2,
    keys: ['양산\u001fDEMO-공정 A', '양산\u001fDEMO-공정 B'],
    keyText: [
      ['양산', '양산'],
      ['DEMO-공정 A', 'DEMO-공정 B'],
    ],
    values: [[1], [2]],
  }
}

describe('서버가 실은 첫 식별 칸 자리', () => {
  it('idKey 가 있으면 그 칸 — 칸 이름이 짧은 머리 글 「양산」 이어도 서버(원본 양산구분 건너뜀)와 같은 공정 칸', () => {
    const store = new GridStore(referenceLike(1))
    expect([shortRowName(store, 0), shortRowName(store, 1)]).toEqual(['DEMO-공정 A', 'DEMO-공정 B'])
  })

  it('idKey 가 없거나(로컬 편집 표 등) · null · 칸 밖이면 칸 이름으로 가른다(지금 꼴)', () => {
    for (const idKey of [undefined, null, 5, -1]) {
      expect(shortRowName(new GridStore(referenceLike(idKey)), 0)).toBe('양산')
    }
  })
})
