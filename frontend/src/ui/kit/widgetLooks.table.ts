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
  toggle: {
    'st 켬':
      '<label class="st-toggle" data-key="demo"><input role="switch" aria-checked="true" type="checkbox" checked=""><span class="st-toggle-track" aria-hidden="true"></span><span>미해결만</span></label>',
    'st 이름 숨김':
      '<label class="st-toggle"><input role="switch" aria-checked="false" type="checkbox"><span class="st-toggle-track" aria-hidden="true"></span><span class="capa-sr-only">미해결만</span></label>',
    'calc 켬':
      '<label class="calc-toggle" data-key="demo"><input role="switch" aria-checked="true" type="checkbox" checked=""><span class="calc-toggle-track" aria-hidden="true"><span class="calc-toggle-thumb"></span></span><span>GAP</span></label>',
    'calc 끔':
      '<label class="calc-toggle" data-key="demo"><input role="switch" aria-checked="false" type="checkbox"><span class="calc-toggle-track" aria-hidden="true"><span class="calc-toggle-thumb"></span></span><span>GAP</span></label>',
    'pcd 켬 · 풍선':
      '<span class="pcd-toggle-wrap" data-key="demo"><label class="pcd-toggle"><input type="checkbox" checked=""><span class="pcd-switch" aria-hidden="true"></span><span>한눈에</span></label><span class="pcd-help"><button type="button" class="pcd-help-mark" aria-label="도움말" data-help=""><span class="capa-icon" aria-hidden="true">help</span></button></span></span>',
    'pcd 잠김':
      '<span class="pcd-toggle-wrap" data-key="demo"><label class="pcd-toggle" data-disabled="true"><input disabled="" type="checkbox"><span class="pcd-switch" aria-hidden="true"></span><span>한눈에</span></label></span>',
    'cs 켬 · 풍선':
      '<div class="cs-toggle-row" data-key="demo"><button id="ID" type="button" role="switch" aria-checked="true" aria-label="보유만" class="cs-toggle"><span class="cs-toggle-knob"></span></button><label for="ID" class="cs-toggle-label">보유만</label><button type="button" class="cs-help" aria-label="도움말" data-help=""><span class="capa-icon" aria-hidden="true">help</span></button></div>',
    'cs 잠김':
      '<div class="cs-toggle-row" data-key="demo" data-disabled="true"><button id="ID" type="button" role="switch" aria-checked="false" aria-label="보유만" disabled="" class="cs-toggle"><span class="cs-toggle-knob"></span></button><label for="ID" class="cs-toggle-label">보유만</label></div>',
    'home 켬':
      '<label class="capa-toggle" data-key="demo"><input role="switch" aria-checked="true" type="checkbox" checked=""><span class="capa-toggle-track" aria-hidden="true"><span class="capa-toggle-thumb"></span></span><span class="capa-toggle-label">비교</span></label>',
    'home 잠김 · 풍선':
      '<label class="capa-toggle" data-key="demo" data-disabled="true"><input role="switch" aria-checked="false" disabled="" type="checkbox"><span class="capa-toggle-track" aria-hidden="true"><span class="capa-toggle-thumb"></span></span><span class="capa-toggle-label">비교</span><button type="button" class="st-help" aria-label="도움말" data-help=""><span class="capa-icon" aria-hidden="true">help</span></button></label>',
    'lc 켬':
      '<label class="capa-st-toggle" data-key="demo"><input role="switch" aria-checked="true" type="checkbox" checked=""><span class="capa-st-toggle-track" aria-hidden="true"></span><span>상세</span></label>',
    'stc 켬':
      '<label class="stc-toggle" data-testid="demo-id"><input role="switch" aria-checked="true" type="checkbox" checked=""><span class="stc-toggle-track" aria-hidden="true"><span class="stc-toggle-thumb"></span></span><span class="stc-toggle-label">PKG</span></label>',
    'space 켬 · 풍선':
      '<label class="st-toggle"><input role="switch" class="st-toggle-input" aria-checked="true" data-testid="demo-id" type="checkbox" checked=""><span class="st-toggle-track" aria-hidden="true"><span class="st-toggle-knob"></span></span><span class="st-toggle-label">반입 일정</span><button type="button" class="st-help" aria-label="도움말" data-help=""><span class="capa-icon" aria-hidden="true">help</span></button></label>',
    'space 켠 채 잠김':
      '<label class="st-toggle" data-disabled="true"><input role="switch" class="st-toggle-input" disabled="" aria-checked="false" data-testid="demo-id" type="checkbox"><span class="st-toggle-track" aria-hidden="true"><span class="st-toggle-knob"></span></span><span class="st-toggle-label">반입 일정</span><button type="button" class="st-help" aria-label="도움말" data-help=""><span class="capa-icon" aria-hidden="true">help</span></button></label>',
  },
  expander: {
    'st 접힘 · 그림 · 낡음':
      '<section class="st-expander capa-exp" data-key="demo"><button type="button" class="st-expander-head capa-exp-head" data-icon="" data-stale-slow="true" aria-expanded="false" aria-controls="ID"><span class="capa-icon capa-exp-icon capa-exp-own" aria-hidden="true">view_list</span><span class="capa-icon capa-exp-icon capa-exp-arrow" aria-hidden="true">keyboard_arrow_right</span><span class="capa-exp-label">합성 글</span></button><div class="st-expander-body" id="ID" hidden=""><p>본문</p></div></section>',
    'st 펼침':
      '<section class="st-expander capa-exp" data-open="true"><button type="button" class="st-expander-head capa-exp-head" aria-expanded="true" aria-controls="ID"><span class="capa-icon capa-exp-icon capa-exp-arrow" aria-hidden="true">keyboard_arrow_down</span><span class="capa-exp-label">합성 글</span></button><div class="st-expander-body" id="ID"><p>본문</p></div></section>',
    'stl 접힘':
      '<section class="stl-expander capa-exp" data-key="demo"><button type="button" class="stl-expander-head capa-exp-head" aria-expanded="false" aria-controls="ID"><span class="capa-icon capa-exp-icon capa-exp-arrow" aria-hidden="true">keyboard_arrow_right</span><span class="capa-exp-label">합성 글</span></button><div class="stl-expander-body" id="ID" hidden=""><p>본문</p></div></section>',
    'stl 펼침':
      '<section class="stl-expander capa-exp" data-open="true"><button type="button" class="stl-expander-head capa-exp-head" aria-expanded="true" aria-controls="ID"><span class="capa-icon capa-exp-icon capa-exp-arrow" aria-hidden="true">keyboard_arrow_down</span><span class="capa-exp-label">합성 글</span></button><div class="stl-expander-body" id="ID"><p>본문</p></div></section>',
    'calc 접힘':
      '<section class="calc-expander capa-exp capa-stale-split" data-key="demo"><button type="button" class="calc-expander-head capa-exp-head capa-stale-head" aria-expanded="false" aria-controls="ID"><span class="capa-icon capa-exp-icon capa-exp-arrow" aria-hidden="true">keyboard_arrow_right</span><span class="capa-exp-label">합성 글</span></button><div class="calc-expander-body" id="ID" hidden=""></div></section>',
    'calc 펼침':
      '<section class="calc-expander capa-exp capa-stale-split" data-key="demo" data-open="true"><button type="button" class="calc-expander-head capa-exp-head capa-stale-head" aria-expanded="true" aria-controls="ID"><span class="capa-icon capa-exp-icon capa-exp-arrow" aria-hidden="true">keyboard_arrow_down</span><span class="capa-exp-label">합성 글</span></button><div class="calc-expander-body" id="ID"><p>본문</p></div></section>',
    'stc 접힘 · 낡음':
      '<section class="stc-expander capa-exp" data-testid="demo-id"><button type="button" data-stale-slow="true" class="stc-expander-head capa-exp-head" aria-expanded="false" aria-controls="ID"><span class="capa-icon capa-exp-icon capa-exp-arrow" aria-hidden="true">keyboard_arrow_right</span><span class="capa-exp-label">합성 글</span></button><div class="stc-expander-body" id="ID" hidden=""></div></section>',
    'stc 펼침':
      '<section class="stc-expander capa-exp" data-open="true"><button type="button" class="stc-expander-head capa-exp-head" aria-expanded="true" aria-controls="ID"><span class="capa-icon capa-exp-icon capa-exp-arrow" aria-hidden="true">keyboard_arrow_down</span><span class="capa-exp-label">합성 글</span></button><div class="stc-expander-body" id="ID"><p>본문</p></div></section>',
    'space 접힘':
      '<section class="st-expander capa-exp" data-testid="demo-id"><button type="button" class="st-expander-head capa-exp-head" aria-expanded="false" aria-controls="ID"><span class="capa-icon capa-exp-icon capa-exp-arrow" aria-hidden="true">keyboard_arrow_right</span><span class="capa-exp-label">합성 글</span></button><div class="st-expander-body" id="ID" hidden=""></div></section>',
    'space 펼침':
      '<section class="st-expander capa-exp" data-open="true"><button type="button" class="st-expander-head capa-exp-head" aria-expanded="true" aria-controls="ID"><span class="capa-icon capa-exp-icon capa-exp-arrow" aria-hidden="true">keyboard_arrow_down</span><span class="capa-exp-label">합성 글</span></button><div class="st-expander-body" id="ID"><p>본문</p></div></section>',
    'pcd 접힘 · 그림':
      '<section class="pcd-expander capa-exp capa-stale-split" data-key="demo"><button type="button" class="pcd-expander-head capa-exp-head capa-stale-head" data-icon="" aria-expanded="false" aria-controls="ID"><span class="capa-icon capa-exp-icon capa-exp-own" aria-hidden="true">table_rows</span><span class="capa-icon capa-exp-icon capa-exp-arrow" aria-hidden="true">keyboard_arrow_right</span><span class="capa-exp-label">합성 글</span></button></section>',
    'pcd 펼침':
      '<section class="pcd-expander capa-exp capa-stale-split" data-key="demo" data-open="true"><button type="button" class="pcd-expander-head capa-exp-head capa-stale-head" aria-expanded="true" aria-controls="ID"><span class="capa-icon capa-exp-icon capa-exp-arrow" aria-hidden="true">keyboard_arrow_down</span><span class="capa-exp-label">합성 글</span></button><div class="pcd-expander-body" id="ID"><p>본문</p></div></section>',
    'adm 접힘':
      '<section class="adm-expander" data-key="demo"><button type="button" class="adm-expander-head" aria-expanded="false"><span class="capa-icon" aria-hidden="true">history</span><span>합성 글</span><span class="capa-icon adm-expander-chevron" aria-hidden="true">expand_more</span></button></section>',
    'hs 접힘':
      '<div class="hs-expander capa-exp"><button type="button" class="hs-expander-head capa-exp-head" data-icon="" aria-expanded="false"><span class="capa-icon capa-exp-icon capa-exp-own" aria-hidden="true">preview</span><span class="capa-icon capa-exp-icon capa-exp-arrow" aria-hidden="true">keyboard_arrow_right</span><span class="capa-exp-label">현재 3행 확인</span></button></div>',
    'hs 펼침':
      '<div class="hs-expander capa-exp" data-open="true"><button type="button" class="hs-expander-head capa-exp-head" data-icon="" aria-expanded="true"><span class="capa-icon capa-exp-icon capa-exp-own" aria-hidden="true">preview</span><span class="capa-icon capa-exp-icon capa-exp-arrow" aria-hidden="true">keyboard_arrow_down</span><span class="capa-exp-label">현재 3행 확인</span></button><div class="hs-expander-body"><p>본문</p></div></div>',
    'shk 접힘 · 그림':
      '<details class="shk-expander capa-exp capa-stale-split" data-key="demo"><summary class="capa-exp-head capa-stale-head" data-icon=""><span class="capa-icon capa-exp-icon capa-exp-own" aria-hidden="true">alarm</span><span class="capa-icon capa-exp-icon capa-exp-arrow" aria-hidden="true">keyboard_arrow_right</span><span class="capa-exp-label">합성 글</span></summary><div class="shk-expander-body"><p>본문</p></div></details>',
    'shk 펼침':
      '<details class="shk-expander capa-exp capa-stale-split" open="" data-key="demo"><summary class="capa-exp-head capa-stale-head"><span class="capa-icon capa-exp-icon capa-exp-arrow" aria-hidden="true">keyboard_arrow_down</span><span class="capa-exp-label">합성 글</span></summary><div class="shk-expander-body"><p>본문</p></div></details>',
    'home 접힘':
      '<details class="capa-home-expander capa-stale-split capa-home-summary" data-key="demo"><summary class="capa-stale-head"><span class="capa-home-expander-label">합성 글</span></summary><div class="capa-home-expander-body"><p>본문</p></div></details>',
    'cs 접힘':
      '<details class="cs-expander"><summary>달마다 보기</summary><p>본문</p></details>',
    'cs 펼침':
      '<details class="cs-expander" open=""><summary>달마다 보기</summary><p>본문</p></details>',
  },
}
