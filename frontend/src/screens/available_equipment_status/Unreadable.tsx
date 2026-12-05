// Purpose: 설비 DB 를 읽지 못한 회차의 가용설비 화면 — 지금 화면 머리처럼 「데이터 Error」 마크 자리만(글은 알림 EQ-09) · 탭 없음 · 사이드바
// 「가용설비 설정」 상자는 잠긴 채 같은 자리(풍선이 까닭 · 표식 ⇕ 걷음 · 흐린 글)이고 그 위에 칸 없는 조회 조건 띠가 선다(지금 앱).
// 마크 · 곁 둘째 칸 「Alarm 확인 필요」 은 공용 부품 꼴(ui/DataErrorMark — 지금 data_error_mark 한 곳)이다.
import { DataErrorMark } from '../../ui/DataErrorMark.tsx'
import { SettingsBox } from './controls.tsx'
import { TEXT, TITLE } from './text.ts'

export type UnreadableBlock = { code: string; mark: string; next: string }

export function Unreadable(props: { title: string | undefined; error: UnreadableBlock; settings: { title: string; help: string } | undefined }) {
  return (
    <div className="eq-screen" data-testid="available-equipment-status">
      <h1 className="capa-sr-only">{props.title ?? TITLE}</h1>
      <SettingsBox label={props.settings?.title ?? TEXT.settings} help={props.settings?.help ?? ''} onOpen={() => undefined} disabled emptyConditions />
      <DataErrorMark code={props.error.code} text={props.error.mark} next={props.error.next} testId="equipment_data_error" />
    </div>
  )
}
