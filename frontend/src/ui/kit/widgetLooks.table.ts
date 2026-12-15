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
    'out 이름':
      '<details class="shk-prog-out" aria-label="진척 DEMO_P01" data-key="demo"><summary><b>DEMO_P01</b></summary><p>본문</p></details>',
    'home 접힘':
      '<details class="capa-home-expander capa-stale-split capa-home-summary" data-key="demo"><summary class="capa-stale-head"><span class="capa-home-expander-label">합성 글</span></summary><div class="capa-home-expander-body"><p>본문</p></div></details>',
    'cs 접힘':
      '<details class="cs-expander"><summary>달마다 보기</summary><p>본문</p></details>',
    'cs 펼침':
      '<details class="cs-expander" open=""><summary>달마다 보기</summary><p>본문</p></details>',
  },
  segmented: {
    'stl 이름 보임':
      '<fieldset class="stl-field stl-fieldset" data-key="demo"><legend class="stl-label">보기</legend><div class="stl-segmented"><label class="stl-segment" data-checked="true"><input type="radio" value="A" checked="" name="ID"><span>A</span></label><label class="stl-segment"><input type="radio" value="B" name="ID"><span>B</span></label></div></fieldset>',
    'stl 이름 숨김 · 그림 · 촘촘':
      '<fieldset class="stl-field stl-fieldset"><legend class="capa-sr-only">보기</legend><div class="stl-segmented" data-compact="true"><label class="stl-segment"><input type="radio" value="A" name="ID"><span>A</span></label><label class="stl-segment" data-checked="true"><input type="radio" value="B" checked="" name="ID"><span class="capa-icon" aria-hidden="true">edit</span><span>B</span></label></div></fieldset>',
    'calc 풍선':
      '<div class="calc-field" data-key="demo"><div class="calc-label" id="ID"><span>표시 방식</span><button type="button" class="calc-help" aria-label="도움말" data-help=""><span class="capa-icon" aria-hidden="true">help</span></button></div><fieldset class="calc-segmented" aria-labelledby="ID"><button type="button" aria-pressed="true" class="calc-segment">A</button><button type="button" aria-pressed="false" class="calc-segment">B</button></fieldset></div>',
    'eq 못 세는 갈래':
      '<div class="eq-segmented" role="group" aria-label="보기" data-testid="demo-id"><button type="button" aria-pressed="true" class="eq-segment">A</button><button type="button" aria-pressed="false" class="eq-segment" data-pending="true">B</button></div>',
    'stc 보통':
      '<fieldset class="stc-segmented" aria-label="보기" data-testid="stc-output"><button type="button" aria-pressed="true" class="stc-segment" data-selected="true">A</button><button type="button" aria-pressed="false" class="stc-segment">B</button></fieldset>',
    'pcd 보통':
      '<fieldset class="pcd-segmented" data-key="demo"><legend class="capa-sr-only">보기</legend><label class="pcd-segment" data-on="true"><input type="radio" value="a" checked="" name="ID"><span>A</span></label><label class="pcd-segment"><input type="radio" value="b" name="ID"><span>B</span></label></fieldset>',
    'cs 풍선':
      '<div class="cs-segmented-row" data-key="demo"><fieldset class="cs-segmented"><legend class="capa-sr-only">보기</legend><button type="button" aria-pressed="true" class="cs-segment">A</button><button type="button" aria-pressed="false" class="cs-segment">B</button></fieldset><button type="button" class="cs-help" aria-label="도움말" data-help=""><span class="capa-icon" aria-hidden="true">help</span></button></div>',
    'cs 잠김':
      '<div class="cs-segmented-row" data-key="demo"><fieldset class="cs-segmented" disabled=""><legend class="capa-sr-only">보기</legend><button type="button" aria-pressed="true" class="cs-segment">A</button><button type="button" aria-pressed="false" class="cs-segment">B</button></fieldset></div>',
    'home 이름 보임':
      '<fieldset class="capa-segmented-field" data-key="demo"><legend class="capa-segmented-label">제품 비중 기준</legend><div class="capa-segmented"><button type="button" aria-pressed="true" class="capa-segment" data-active="true">A</button><button type="button" aria-pressed="false" class="capa-segment">B</button></div></fieldset>',
    'homeview 보통':
      '<fieldset class="capa-segmented capa-home-view-switch" aria-label="표 보기" data-key="demo"><button type="button" class="capa-segment" aria-pressed="true" data-active="true">값</button><button type="button" class="capa-segment" aria-pressed="false">차이</button></fieldset>',
    'homeview 잠김 · 까닭':
      '<span class="capa-home-view-switch-tip" tabindex="0" aria-describedby="ID"><fieldset class="capa-segmented capa-home-view-switch" aria-label="표 보기" data-key="demo"><button type="button" class="capa-segment" aria-pressed="true" data-active="true">값</button><button type="button" class="capa-segment" aria-pressed="false" disabled="">차이</button></fieldset><span class="capa-tip" role="tooltip" id="ID" hidden="">비교 시나리오가 없습니다</span></span>',
    'homeview LOB':
      '<div class="capa-home-lob-chart" style="left: 0px; top: 5px; width: 10px; height: 5px;"><fieldset class="capa-segmented capa-home-view-switch" aria-label="생산계획 LOB 보기" data-key="home_lob_chart"><button type="button" class="capa-segment" aria-pressed="false">확보 현황</button><button type="button" class="capa-segment" aria-pressed="false">과부족</button></fieldset></div>',
    'homeview LOB 잠김':
      '<div class="capa-home-lob-chart" style="left: 0px; top: 5px; width: 10px; height: 5px;"><fieldset class="capa-segmented capa-home-view-switch" aria-label="생산계획 LOB 보기" data-key="home_lob_chart"><button type="button" class="capa-segment" aria-pressed="true" data-active="true">확보 현황</button><button type="button" class="capa-segment" aria-pressed="false" disabled="">과부족</button></fieldset></div>',
    'kinds 적용 전 점':
      '<div class="capa-segments" role="radiogroup" aria-label="기준 정보 종류" data-key="demo"><button type="button" role="radio" aria-checked="true" class="capa-segment" data-active="true" data-value="A">A</button><button type="button" role="radio" aria-checked="false" class="capa-segment" data-pending="true" data-value="B">B<span class="capa-segment-dot" aria-hidden="true"></span></button></div>',
    'lc 잠김':
      '<fieldset class="capa-st-segmented" aria-label="집계" data-key="demo"><button type="button" aria-pressed="true" disabled="" class="capa-st-segment">A</button><button type="button" aria-pressed="false" disabled="" class="capa-st-segment">B</button></fieldset>',
    'shk 보통':
      '<fieldset class="shk-segmented" aria-label="현재 일정 기준" data-key="demo"><button type="button" aria-pressed="true">A</button><button type="button" aria-pressed="false">B</button></fieldset>',
    'space 풍선':
      '<div class="capa-space-row capa-space-segmented-row"><fieldset class="st-segmented" aria-label="현재 일정 기준" data-testid="demo-id"><div class="st-segmented-options"><button type="button" aria-pressed="true">A</button><button type="button" aria-pressed="false">B</button></div></fieldset><button type="button" class="st-help" aria-label="도움말" data-help=""><span class="capa-icon" aria-hidden="true">help</span></button></div>',
    'space 이름 보임':
      '<fieldset class="st-segmented"><legend class="st-widget-label">C1</legend><div class="st-segmented-options"><button type="button" aria-pressed="true">A</button><button type="button" aria-pressed="false">B</button></div></fieldset>',
    'eqm 풍선':
      '<div class="eqm-seg" role="group" aria-label="볼 칸 묶음" data-testid="demo-id"><button type="button" title="풍선 글" aria-pressed="true">A</button><button type="button" title="풍선 글" aria-pressed="false">B</button></div>',
    'alarm 보통':
      '<fieldset class="capa-alarm-seg" aria-label="등급"><button type="button" data-value="A" aria-pressed="true">A</button><button type="button" data-value="B" aria-pressed="false">B</button></fieldset>',
  },
  radio: {
    'stl 이름 · 곁글':
      '<div class="stl-field" data-key="demo" role="radiogroup" aria-label="리비전"><div class="stl-label">리비전</div><div class="stl-radio-list"><label class="stl-radio"><input type="radio" checked="" name="ID"><span class="stl-radio-dot" aria-hidden="true"></span><span class="stl-radio-text"><span>r1</span><span class="stl-caption">곁글</span></span></label><label class="stl-radio"><input type="radio" name="ID"><span class="stl-radio-dot" aria-hidden="true"></span><span class="stl-radio-text"><span>r2</span></span></label></div></div>',
    'stlbare 보통':
      '<div class="stl-radio-list" role="radiogroup" aria-label="등급" data-key="demo"><label class="stl-radio"><input type="radio" value="A" checked="" name="ID"><span class="stl-radio-dot" aria-hidden="true"></span><span class="stl-radio-text">A</span></label><label class="stl-radio"><input type="radio" value="B" name="ID"><span class="stl-radio-dot" aria-hidden="true"></span><span class="stl-radio-text">B</span></label></div>',
    'space 풍선 · 잠긴 갈래':
      '<div class="st-radio" role="radiogroup" aria-label="색 기준" data-testid="demo-id"><div class="st-widget-label"><span>색 기준</span><button type="button" class="st-help" aria-label="도움말" data-help=""><span class="capa-icon" aria-hidden="true">help</span></button></div><div class="st-radio-options"><label class="st-radio-option"><input type="radio" value="A" checked="" name="ID"><span class="st-radio-dot" aria-hidden="true"></span><span>A</span></label><label class="st-radio-option" data-disabled="true" title="까닭"><input disabled="" type="radio" value="B" name="ID"><span class="st-radio-dot" aria-hidden="true"></span><span>B</span></label></div></div>',
    'shk 보통':
      '<div class="shk-radios" role="radiogroup" aria-label="목표 확보율"><label><input type="radio" checked="" name="ID">A</label><label><input type="radio" name="ID">B</label></div>',
    'home 곁글':
      '<div class="capa-home-radio" role="radiogroup" aria-label="프리셋" data-key="demo"><label class="capa-home-radio-item"><input aria-label="A" type="radio" checked="" name="ID"><span class="capa-home-radio-text"><span>A</span><span class="capa-caption">DEMO_P01</span></span></label><label class="capa-home-radio-item"><input aria-label="B" type="radio" name="ID"><span class="capa-home-radio-text"><span>B</span><span class="capa-caption">DEMO_P01</span></span></label></div>',
  },
  pills: {
    'pcd 여럿':
      '<fieldset class="pcd-pills" data-key="demo"><legend class="capa-sr-only">표시</legend><button type="button" class="pcd-pill" aria-pressed="true" data-on="true">A</button><button type="button" class="pcd-pill" aria-pressed="false">B</button></fieldset>',
    'space 하나':
      '<div class="st-pills" data-testid="demo-id"><div class="st-widget-label"><span>이 층 공정</span><button type="button" class="st-help" aria-label="도움말" data-help=""><span class="capa-icon" aria-hidden="true">help</span></button></div><fieldset class="st-pills-options" aria-label="이 층 공정"><button type="button" aria-pressed="true" class="st-pill" data-selected="true">A</button><button type="button" aria-pressed="false" class="st-pill">B</button></fieldset></div>',
    'cs 보통':
      '<fieldset class="cs-pills" data-tone="plain"><legend class="capa-sr-only">UPEH</legend><button type="button" class="cs-pill" aria-pressed="true">A</button><button type="button" class="cs-pill" aria-pressed="false">B</button></fieldset>',
    'cs 잠김':
      '<fieldset class="cs-pills" data-tone="plain"><legend class="capa-sr-only">UPEH</legend><button type="button" class="cs-pill" aria-pressed="true" disabled="">A</button><button type="button" class="cs-pill" aria-pressed="false" disabled="">B</button></fieldset>',
    'eqm 보통':
      '<div class="eqm-chips" role="group" aria-label="단계" id="ID"><button type="button" class="eqm-chip" aria-pressed="true">A</button><button type="button" class="eqm-chip" aria-pressed="false">B</button></div>',
    'home 칠함 · 점선 · 잠김':
      '<div class="capa-pill-row" data-key="demo" data-columns="2"><button type="button" class="capa-pill" data-key="p1" data-kind="primary" aria-describedby="ID">A</button><span class="capa-tip" role="tooltip" id="ID" hidden="">풍선 글</span><button type="button" class="capa-pill" data-key="p2" data-kind="secondary" data-dashed="true" disabled="">B</button></div>',
  },
  tabs: {
    'stl 그림':
      '<div class="stl-tabs" role="tablist" aria-label="시나리오 관리 탭"><button type="button" role="tab" class="stl-tab" aria-selected="true" tabindex="0"><span class="capa-icon" aria-hidden="true">list</span><span>A</span></button><button type="button" role="tab" class="stl-tab" aria-selected="false" tabindex="-1"><span>B</span></button></div>',
    'calc 보통':
      '<div class="calc-tabs" role="tablist" data-key="calculation_result_active_tab"><button type="button" role="tab" class="calc-tab" aria-selected="true" tabindex="0"><span class="capa-icon" aria-hidden="true">list</span><span>A</span></button><button type="button" role="tab" class="calc-tab" aria-selected="false" tabindex="-1"><span class="capa-icon" aria-hidden="true">table</span><span>B</span></button></div>',
    'eq 점':
      '<div class="eq-tabs" role="tablist" aria-label="가용설비 현황" data-testid="demo-id"><button type="button" role="tab" aria-selected="true" class="eq-tab" data-tab="a"><span class="capa-icon" aria-hidden="true">list</span><span>A</span></button><button type="button" role="tab" aria-selected="false" class="eq-tab" data-tab="b"><span class="capa-icon" aria-hidden="true">table</span><span>B</span><span class="eq-tab-dot" aria-label="저장하지 않은 편집"></span></button></div>',
    'hs 점':
      '<div class="hs-tabs" role="tablist" aria-label="HOME 설정"><button type="button" role="tab" class="hs-tab" aria-selected="true" data-key="demo_0"><span class="capa-icon" aria-hidden="true">list</span><span>A</span></button><button type="button" role="tab" class="hs-tab" aria-selected="false" data-key="demo_1"><span class="capa-icon" aria-hidden="true">list</span><span>B</span><span class="hs-tab-dot" aria-label="저장 안 함"></span></button></div>',
    'lc 적용 전':
      '<div class="capa-st-tabs" role="tablist" aria-label="부하 환산" data-key="demo" data-stale-slow="true"><button type="button" role="tab" id="ID" aria-selected="true" aria-controls="ID" class="capa-st-tab"><span class="capa-icon" aria-hidden="true">list</span><span>A</span></button><button type="button" role="tab" id="ID" aria-selected="false" aria-controls="ID" class="capa-st-tab" data-pending="true"><span class="capa-icon" aria-hidden="true">list</span><span>B</span></button></div>',
  },
}
