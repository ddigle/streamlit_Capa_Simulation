// Purpose: 시험 견본 — 팝오버 · 「내려받기 ▾」 부품을 공용 팝오버로 옮기기 전 코드로 겉 · 상태마다 떠 둔 그려 낸 글(popoverLooks.test.tsx 가 견준다 — 겉을 걷을 때 줄을 지운다). 장면 셋은 닫힘 · 마우스 올림 · 열림, 앞 장면과 같으면 null.
export const POPOVER_TABLE: Record<string, readonly [string, string | null, string | null]> = {
  'stl 보통': [
    '<div class="stl-popover" data-key="demo"><button type="button" class="stl-button stl-button-secondary" aria-expanded="false"><span class="capa-icon" aria-hidden="true">edit</span><span>DEMO 판</span><span class="capa-icon" aria-hidden="true">expand_more</span></button></div>',
    null,
    '<div class="stl-popover" data-key="demo"><button type="button" class="stl-button stl-button-secondary" aria-expanded="true"><span class="capa-icon" aria-hidden="true">edit</span><span>DEMO 판</span><span class="capa-icon" aria-hidden="true">expand_less</span></button><section class="stl-popover-panel" aria-label="DEMO 판" style="right: auto; left: 8px;"><input aria-label="DEMO 칸"></section></div>',
  ],
  'stl 풍선 · 그림 없음': [
    '<div class="stl-popover"><button type="button" class="stl-button stl-button-secondary" aria-expanded="false" aria-describedby="ID"><span>DEMO 판</span><span class="capa-icon" aria-hidden="true">expand_more</span></button><span class="capa-tip" role="tooltip" id="ID" hidden="">누르면 무엇이 되는지</span></div>',
    '<div class="stl-popover"><button type="button" class="stl-button stl-button-secondary" aria-expanded="false" aria-describedby="ID"><span>DEMO 판</span><span class="capa-icon" aria-hidden="true">expand_more</span></button><span class="capa-tip" role="tooltip" id="ID" style="top: 10px; left: 8px;" data-placed="">누르면 무엇이 되는지</span></div>',
    '<div class="stl-popover"><button type="button" class="stl-button stl-button-secondary" aria-expanded="true" aria-describedby="ID"><span>DEMO 판</span><span class="capa-icon" aria-hidden="true">expand_less</span></button><span class="capa-tip" role="tooltip" id="ID" style="top: 10px; left: 8px;" hidden="">누르면 무엇이 되는지</span><section class="stl-popover-panel" aria-label="DEMO 판" style="right: auto; left: 8px;"><input aria-label="DEMO 칸"></section></div>',
  ],
  'stl 잠김': [
    '<div class="stl-popover" data-key="demo"><button type="button" class="stl-button stl-button-secondary" aria-expanded="false" disabled=""><span>DEMO 판</span><span class="capa-icon" aria-hidden="true">expand_more</span></button></div>',
    null,
    null,
  ],
  'adm 보통': [
    '<span class="adm-popover" data-key="demo"><button type="button" class="adm-button capa-popover-toggle" data-kind="secondary" aria-expanded="false" aria-controls="ID"><span>DEMO 판</span><span class="capa-icon" aria-hidden="true">expand_more</span></button></span>',
    null,
    '<span class="adm-popover" data-key="demo"><button type="button" class="adm-button capa-popover-toggle" data-kind="secondary" aria-expanded="true" aria-controls="ID"><span>DEMO 판</span><span class="capa-icon" aria-hidden="true">expand_less</span></button><section class="adm-popover-body" id="ID" aria-label="DEMO 판" style="right: auto; left: 8px;"><input aria-label="DEMO 칸"></section></span>',
  ],
  'adm 풍선 · 넓은 판': [
    '<span class="adm-popover" data-key="demo"><button type="button" class="adm-button capa-popover-toggle" data-kind="secondary" aria-expanded="false" aria-controls="ID" aria-describedby="ID"><span class="capa-icon" aria-hidden="true">list</span><span>DEMO 판</span><span class="capa-icon" aria-hidden="true">expand_more</span></button><span class="capa-tip" role="tooltip" id="ID" hidden="">DEMO 풍선</span></span>',
    '<span class="adm-popover" data-key="demo"><button type="button" class="adm-button capa-popover-toggle" data-kind="secondary" aria-expanded="false" aria-controls="ID" aria-describedby="ID"><span class="capa-icon" aria-hidden="true">list</span><span>DEMO 판</span><span class="capa-icon" aria-hidden="true">expand_more</span></button><span class="capa-tip" role="tooltip" id="ID" style="top: 10px; left: 8px;" data-placed="">DEMO 풍선</span></span>',
    '<span class="adm-popover" data-key="demo"><button type="button" class="adm-button capa-popover-toggle" data-kind="secondary" aria-expanded="true" aria-controls="ID" aria-describedby="ID"><span class="capa-icon" aria-hidden="true">list</span><span>DEMO 판</span><span class="capa-icon" aria-hidden="true">expand_less</span></button><span class="capa-tip" role="tooltip" id="ID" style="top: 10px; left: 8px;" hidden="">DEMO 풍선</span><section class="adm-popover-body" id="ID" aria-label="DEMO 판" data-wide="true" style="right: auto; left: 8px;"><input aria-label="DEMO 칸"></section></span>',
  ],
  'shk 보통': [
    '<div class="shk-popover" data-key="demo"><button type="button" class="capa-button" aria-expanded="false" aria-controls="ID"><span class="capa-icon" aria-hidden="true">bookmark_add</span><span>DEMO 판</span><span class="capa-icon" aria-hidden="true">expand_more</span></button></div>',
    null,
    '<div class="shk-popover" data-key="demo"><button type="button" class="capa-button" aria-expanded="true" aria-controls="ID"><span class="capa-icon" aria-hidden="true">bookmark_add</span><span>DEMO 판</span><span class="capa-icon" aria-hidden="true">expand_less</span></button><div class="shk-popover-panel" id="ID" style="right: auto; left: 8px;"><input aria-label="DEMO 칸"></div></div>',
  ],
  'shk 풍선 · 넓은 단추': [
    '<div class="shk-popover shk-popover-wide" data-key="demo"><button type="button" class="capa-button" aria-expanded="false" aria-controls="ID" aria-describedby="ID"><span>DEMO-P01 외 1개</span><span class="capa-icon" aria-hidden="true">expand_more</span></button><span class="capa-tip" role="tooltip" id="ID" hidden="">DEMO-P01 · DEMO-P02</span></div>',
    '<div class="shk-popover shk-popover-wide" data-key="demo"><button type="button" class="capa-button" aria-expanded="false" aria-controls="ID" aria-describedby="ID"><span>DEMO-P01 외 1개</span><span class="capa-icon" aria-hidden="true">expand_more</span></button><span class="capa-tip" role="tooltip" id="ID" style="top: 10px; left: 8px;" data-placed="">DEMO-P01 · DEMO-P02</span></div>',
    '<div class="shk-popover shk-popover-wide" data-key="demo"><button type="button" class="capa-button" aria-expanded="true" aria-controls="ID" aria-describedby="ID"><span>DEMO-P01 외 1개</span><span class="capa-icon" aria-hidden="true">expand_less</span></button><span class="capa-tip" role="tooltip" id="ID" style="top: 10px; left: 8px;" hidden="">DEMO-P01 · DEMO-P02</span><div class="shk-popover-panel" id="ID" style="right: auto; left: 8px;"><input aria-label="DEMO 칸"></div></div>',
  ],
  'space 보통': [
    '<div class="st-popover"><button type="button" class="st-button st-button-secondary st-popover-button" aria-expanded="false" data-testid="demo"><span class="capa-icon" aria-hidden="true">swap_horiz</span><span>DEMO 판</span><span class="capa-icon" aria-hidden="true">expand_more</span></button></div>',
    null,
    '<div class="st-popover"><button type="button" class="st-button st-button-secondary st-popover-button" aria-expanded="true" data-testid="demo"><span class="capa-icon" aria-hidden="true">swap_horiz</span><span>DEMO 판</span><span class="capa-icon" aria-hidden="true">expand_less</span></button><div class="st-popover-body"><input aria-label="DEMO 칸"></div></div>',
  ],
  'space 풍선 · 넓힘 · 판 폭': [
    '<div class="st-popover st-stretch"><button type="button" class="st-button st-button-secondary st-popover-button" aria-expanded="false"><span>DEMO 판</span><span class="capa-icon" aria-hidden="true">expand_more</span></button></div>',
    '<div class="st-popover st-stretch"><button type="button" class="st-button st-button-secondary st-popover-button" aria-expanded="false" aria-describedby="ID"><span>DEMO 판</span><span class="capa-icon" aria-hidden="true">expand_more</span></button><span class="capa-tip" role="tooltip" id="ID" style="top: 10px; left: 8px;" data-placed=""><div class="capa-markdown"><p><strong>DEMO</strong><span> 풍선</span></p></div></span></div>',
    '<div class="st-popover st-stretch"><button type="button" class="st-button st-button-secondary st-popover-button" aria-expanded="true"><span>DEMO 판</span><span class="capa-icon" aria-hidden="true">expand_less</span></button><div class="st-popover-body"><input aria-label="DEMO 칸"></div></div>',
  ],
  'space 잠김': [
    '<div class="st-popover"><button type="button" class="st-button st-button-secondary st-popover-button" aria-expanded="false" disabled=""><span>DEMO 판</span><span class="capa-icon" aria-hidden="true">expand_more</span></button></div>',
    null,
    null,
  ],
  'space 바깥이 엶': [
    '<div class="st-popover"><button type="button" class="st-button st-button-secondary st-popover-button" aria-expanded="true"><span>DEMO 판</span><span class="capa-icon" aria-hidden="true">expand_less</span></button><div class="st-popover-body"><input aria-label="DEMO 칸"></div></div>',
    null,
    null,
  ],
  'pcd 보통': [
    '<span class="pcd-menu" data-key="demo"><button type="button" class="pcd-secondary capa-popover-toggle" aria-expanded="false"><span class="capa-icon" aria-hidden="true">download</span><span>내려받기</span><span class="capa-icon" aria-hidden="true">expand_more</span></button></span>',
    null,
    '<span class="pcd-menu" data-key="demo"><button type="button" class="pcd-secondary capa-popover-toggle" aria-expanded="true"><span class="capa-icon" aria-hidden="true">download</span><span>내려받기</span><span class="capa-icon" aria-hidden="true">expand_less</span></button><span class="pcd-menu-panel"><a class="pcd-secondary pcd-download" href="/demo.csv" download="demo.csv" data-key="demo_csv"><span class="capa-icon" aria-hidden="true">download</span><span>CSV</span></a><a class="pcd-secondary pcd-download" href="/demo.xlsx" download="demo.xlsx" data-key="demo_xlsx"><span class="capa-icon" aria-hidden="true">download</span><span>시트 엑셀</span></a></span></span>',
  ],
  'calc 보통': [
    '<div class="calc-download" data-key="demo"><button type="button" class="calc-button calc-button-small capa-popover-toggle" aria-haspopup="menu" aria-expanded="false"><span class="capa-icon" aria-hidden="true">download</span><span>내려받기</span><span class="capa-icon" aria-hidden="true">expand_more</span></button></div>',
    null,
    '<div class="calc-download" data-key="demo"><button type="button" class="calc-button calc-button-small capa-popover-toggle" aria-haspopup="menu" aria-expanded="true"><span class="capa-icon" aria-hidden="true">download</span><span>내려받기</span><span class="capa-icon" aria-hidden="true">expand_less</span></button><div class="calc-menu calc-download-menu" role="menu"><a role="menuitem" class="calc-button calc-download-item" href="/demo.csv" download="demo.csv"><span class="capa-icon" aria-hidden="true">download</span><span>CSV</span></a><a role="menuitem" class="calc-button calc-download-item" href="/demo.xlsx" download="demo.xlsx"><span class="capa-icon" aria-hidden="true">download</span><span>시트 엑셀</span></a></div></div>',
  ],
  'gap 보통': [
    '<div class="eqg-download" data-key="demo"><button type="button" class="eqg-download-button" aria-haspopup="menu" aria-expanded="false"><span class="capa-icon" aria-hidden="true">download</span><span>내려받기</span><span class="capa-icon" aria-hidden="true">expand_more</span></button></div>',
    null,
    '<div class="eqg-download" data-key="demo"><button type="button" class="eqg-download-button" aria-haspopup="menu" aria-expanded="true"><span class="capa-icon" aria-hidden="true">download</span><span>내려받기</span><span class="capa-icon" aria-hidden="true">expand_less</span></button><div class="eqg-download-menu" role="menu"><a role="menuitem" href="/demo.csv" download="demo.csv" class="eqg-download-item"><span class="capa-icon" aria-hidden="true">download</span><span>CSV</span></a><a role="menuitem" href="/demo.xlsx" download="demo.xlsx" class="eqg-download-item"><span class="capa-icon" aria-hidden="true">download</span><span>시트 엑셀</span></a></div></div>',
  ],
  'shkdown 보통': [
    '<div class="shk-popover" data-key="equipment_shortening_downloads"><button type="button" class="capa-button" aria-expanded="false" aria-controls="ID"><span class="capa-icon" aria-hidden="true">download</span><span>내려받기</span><span class="capa-icon" aria-hidden="true">expand_more</span></button></div>',
    null,
    '<div class="shk-popover" data-key="equipment_shortening_downloads"><button type="button" class="capa-button" aria-expanded="true" aria-controls="ID"><span class="capa-icon" aria-hidden="true">download</span><span>내려받기</span><span class="capa-icon" aria-hidden="true">expand_less</span></button><div class="shk-popover-panel" id="ID" style="right: auto; left: 8px;"><a class="shk-menu-item" href="/demo.csv" download="demo.csv" data-key="demo.csv"><span class="capa-icon" aria-hidden="true">download</span>CSV</a><a class="shk-menu-item" href="/demo.xlsx" download="demo.xlsx" data-key="demo.xlsx"><span class="capa-icon" aria-hidden="true">download</span>시트 엑셀</a></div></div>',
  ],
  'plan 풍선 · 그림만': [
    '<div class="capa-st-popover"><button type="button" class="capa-button capa-popover-toggle" aria-label="더 보기" aria-describedby="ID" aria-expanded="false" data-key="pkg_plan_more"><span class="capa-icon" aria-hidden="true">more_horiz</span><span class="capa-icon" aria-hidden="true">expand_more</span></button><span class="capa-tip" role="tooltip" id="ID" hidden="">더 보기</span></div>',
    '<div class="capa-st-popover"><button type="button" class="capa-button capa-popover-toggle" aria-label="더 보기" aria-describedby="ID" aria-expanded="false" data-key="pkg_plan_more"><span class="capa-icon" aria-hidden="true">more_horiz</span><span class="capa-icon" aria-hidden="true">expand_more</span></button><span class="capa-tip" role="tooltip" id="ID" style="top: 10px; left: 8px;" data-placed="">더 보기</span></div>',
    '<div class="capa-st-popover"><button type="button" class="capa-button capa-popover-toggle" aria-label="더 보기" aria-describedby="ID" aria-expanded="true" data-key="pkg_plan_more"><span class="capa-icon" aria-hidden="true">more_horiz</span><span class="capa-icon" aria-hidden="true">expand_less</span></button><span class="capa-tip" role="tooltip" id="ID" style="top: 10px; left: 8px;" hidden="">더 보기</span><div class="capa-st-popover-body" role="menu"><button type="button" role="menuitem" class="capa-button capa-button-stretch" data-key="open_virtual_product"><span class="capa-icon" aria-hidden="true">library_add</span>가상 제품 등록</button></div></div>',
  ],
  'eql 닫힘': [
    '<div class="eql-pop-wrap"><button type="button" class="eql-btn" title="공정으로 불러오기" aria-haspopup="dialog" aria-expanded="false" data-testid="demo">공정별 <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 9l6 6 6-6"></path></svg></button></div>',
    null,
    null,
  ],
  'eql 열림 · 넓은 판': [
    '<div class="eql-pop-wrap"><button type="button" class="eql-btn" title="DEMO 조건" aria-haspopup="dialog" aria-expanded="true" data-testid="demo">조건별 <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 9l6 6 6-6"></path></svg></button><section class="eql-pop eql-pop-wide" aria-label="조건으로 불러오기"><input aria-label="DEMO 칸"></section></div>',
    null,
    null,
  ],
}
