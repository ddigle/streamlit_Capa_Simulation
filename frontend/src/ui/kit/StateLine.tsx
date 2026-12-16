// Purpose: 공용 상태 줄(규격 K9) — 목록 · 구획의 빈 결과 한 줄(EmptyLine — 회색 평문, 하는 법 · 길 안내 없음 UI-TXT-04)과 처음 받는 동안의 뼈대 두 줄(LoadingLine — 견본에만 선다). 자리 높이를 지키는 빈 · 받는 중 · 못 그림 칸은 상태 그릇 ui/StateBox 다.
// look 은 옮기는 동안만 쓰는 옛 겉 이름이다 — 그 자리 지금 클래스를 그대로 달아 꼴 바뀜 0 으로 한 벌에 모은다(팝업 · 단추 선례).
import type { ReactNode } from 'react'
import './stateLine.css'

/** 겉 — kit = 규격 겉. 나머지는 옮기는 동안만 쓰는 옛 겉(규격 ④ 에서 걷는다): line 본문 구획, side 설비 마스터 옆 칸, board 필요 단축 진척 보드. */
export type EmptyLineLook = 'kit' | 'line' | 'side' | 'board'

const LOOKS: Record<EmptyLineLook, { tag: 'p' | 'div'; className: string }> = {
  kit: { tag: 'p', className: 'kit-empty' },
  line: { tag: 'p', className: 'capa-empty-line' },
  side: { tag: 'p', className: 'eqm-side-empty' },
  board: { tag: 'div', className: 'shk-empty' },
}

export function EmptyLine(props: {
  look?: EmptyLineLook | undefined
  /** 못 읽은 까닭 한 줄이면 — 읽기 도구가 곧바로 읽는다(role=alert). */
  alert?: boolean | undefined
  /** 뜻 풍선(브라우저 title). */
  title?: string | undefined
  testId?: string | undefined
  children: ReactNode
}) {
  const { tag: Tag, className } = LOOKS[props.look ?? 'kit']
  return (
    <Tag className={className} role={props.alert ? 'alert' : undefined} title={props.title} data-testid={props.testId}>
      {props.children}
    </Tag>
  )
}

/** 처음 받는 중 — 흐릴 앞 내용이 없고 높이를 모르는 칸 안 자리(옆 칸 · 팝업 · 펼침 · 탭)의 규격 겉. 회색 뼈대 두 줄이고 움직임이 없다(글은 읽기 도구 이름으로).
 *  화면은 아직 부르지 않는다 — 이 자리의 꼴을 정하기 전이라 화면은 제자리 글 · 도는 표지 그대로다(kitCoverage 장부 WAITING_LEFT). */
export function LoadingLine(props: { label?: string | undefined; testId?: string | undefined }) {
  return (
    <output className="kit-loading" aria-busy="true" aria-label={props.label || '불러오는 중'} data-testid={props.testId}>
      <span className="kit-bone" />
      <span className="kit-bone" />
    </output>
  )
}
