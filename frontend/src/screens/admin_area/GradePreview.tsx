// Purpose: 「이 등급으로 보기」 팝오버 — 지금 access_list_admin.render_grade_preview: 운영 + 통합인증 켜짐의 실제 개발자에게만 안쪽 탭 줄 오른쪽 끝(모듈 상태 단추가 있으면 그 왼쪽)에 선다.
// 안은 라벨을 접은 라디오(열람 · 실무자 · 관리자 — 처음 값 열람)와 primary
// 「보기」. 누르면 이 탭만 고른 등급의 화면으로 다시 그린다(저장은 실제 등급 — 서버가 본다). 보는 동안 Admin Area 는 스스로
// 잠기고, 끄는 자리는 앱 정보 카드의 「끝내기」 다. 자격 · 글은 서버(/me)가 준다.
import { useQueryClient } from '@tanstack/react-query'
import { useId, useState } from 'react'
import type { MePreview } from '../../api/client.ts'
import { startPreview } from '../../state/gradePreview.ts'
import '../../ui/stlike/stlike.css'
import { Button, Popover } from './parts.tsx'

export function GradePreviewPopover(props: { preview: MePreview }) {
  const { preview } = props
  const client = useQueryClient()
  const group = useId()
  // 고른 값은 팝오버를 닫아도 이 화면에 남는다(지금 라디오 위젯 칸 — 처음 값은 첫 항목 열람).
  const [choice, setChoice] = useState<string>(preview.options[0]?.value ?? 'viewer')
  return (
    <Popover label={preview.texts.label} icon={preview.texts.icon} name="admin_area_grade_preview_popover" help={preview.texts.help}>
      <div className="adm-preview" data-key="admin_area_grade_preview_tools">
        <div className="stl-radio-list" role="radiogroup" aria-label={preview.texts.label} data-key="admin_area_grade_preview_choice">
          {preview.options.map((option) => (
            <label key={option.value} className="stl-radio">
              <input type="radio" name={group} value={option.value} checked={option.value === choice} onChange={() => setChoice(option.value)} />
              <span className="stl-radio-dot" aria-hidden="true" />
              <span className="stl-radio-text">{option.label}</span>
            </label>
          ))}
        </div>
        <Button label={preview.texts.start} kind="primary" name="admin_area_grade_preview_start" onClick={() => startPreview(client, choice)} />
      </div>
    </Popover>
  )
}
