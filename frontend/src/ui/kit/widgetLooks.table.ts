// Purpose: 시험 견본 — 작은 부품(배지 · 칩 · 토글 · 펼침 · 고르기 묶음 · 라디오 · 칩 고르기 · 탭 줄)을 공용 부품으로 옮기기 전 코드로 겉 · 상태마다 떠 둔 그려 낸 글(widgetLooks.test.tsx 가 견준다 — 겉을 걷을 때 줄을 지운다).
export const WIDGET_LOOKS: Record<string, Record<string, string>> = {
  badge: {
    'st 보통':
      '<span class="st-badge" data-color="green">처리</span>',
    'stl 그림':
      '<span class="stl-badge" data-color="orange"><span class="capa-icon" aria-hidden="true">edit_note</span>적용 전</span>',
    'stl 브라우저 풍선':
      '<span class="stl-badge" data-color="green" title="곁글">새로</span>',
    'pcd 아는 색':
      '<span class="pcd-badge" data-color="red">투자 검토 대상</span>',
    'pcd 모르는 색':
      '<span class="pcd-badge" data-color="gray">투자 검토 대상</span>',
    'stc 보통':
      '<span class="stc-badge" data-color="blue">공용</span>',
    'capa 보통':
      '<span class="capa-badge" data-color="red">부족</span>',
    'cs 보통':
      '<span class="capa-badge cs-badge" data-color="red">부족</span>',
    'hs 그림':
      '<span class="hs-badge"><span class="capa-icon" aria-hidden="true">visibility_off</span>숨김</span>',
    'shk 보통':
      '<span class="shk-badge" data-status="highlight">강조</span>',
    'prog 표지':
      '<span class="shk-prog-badge" data-tone="muted" data-key="demo">이름 바뀜</span>',
  },
  chip: {
    'st 빼기':
      '<span class="st-chip">A<button type="button" aria-label="A 빼기"><span class="capa-icon" aria-hidden="true">close</span></button></span>',
    'calc 보통':
      '<span class="calc-chip">A</span>',
    'eq 보통':
      '<span class="eq-chip">A</span>',
    'pcd 빼기':
      '<span class="pcd-chip">A<button type="button" aria-label="A 빼기" class="pcd-chip-x"><span class="capa-icon" aria-hidden="true">close</span></button></span>',
    'cs 빼기 잠김':
      '<span class="cs-chip"><span>A</span><button type="button" aria-label="A 빼기" disabled=""><span class="capa-icon" aria-hidden="true">close</span></button></span>',
    'hs 없는 값 빼기':
      '<span class="hs-chip" data-absent="true"><span>A</span><button type="button" aria-label="A 빼기"><span class="capa-icon" aria-hidden="true">close</span></button></span>',
    'shk 판정':
      '<span class="shk-chip capa-figure" data-status="secure">101.2%</span>',
    'smg 판정':
      '<span class="smg-calc-chip" data-tone="ok">계산됨</span>',
    'band 보통':
      '<span class="capa-band-chip">A</span>',
    'map3d 보통':
      '<span class="capa-space3d-chip">가용</span>',
    'map3d 테':
      '<span class="capa-space3d-chip" data-ring="late"><span class="capa-space3d-ring" data-ring="late" aria-hidden="true"></span>지연</span>',
  },
}
