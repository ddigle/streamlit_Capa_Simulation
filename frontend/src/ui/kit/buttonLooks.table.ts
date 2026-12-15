// Purpose: 시험 견본 — 화면 단추 부품을 공용 단추로 옮기기 전 코드로 겉 · 상태마다 떠 둔 그려 낸 글(buttonLooks.test.tsx 가 견준다 — 겉을 걷을 때 줄을 지운다).
export const LOOK_TABLE: Record<string, string> = {
  'st 보통':
    '<button type="button" class="st-button" data-kind="secondary" data-width="content" data-key="demo"><span class="capa-icon" aria-hidden="true">check</span><span>적용</span></button>',
  'st 주 · 넓힘 · 제출':
    '<button type="submit" class="st-button" data-kind="primary" data-width="stretch"><span>올리기</span></button>',
  'st 풍선 · 잠김':
    '<span class="st-tipwrap" data-width="content"><button type="button" class="st-button" data-kind="tertiary" data-width="content" disabled=""><span>지우기</span></button></span>',
  'st 일하는 중':
    '<button type="button" class="st-button" data-kind="secondary" data-width="content" data-busy="true" aria-busy="true"><span class="capa-icon" aria-hidden="true">save</span><span>저장</span></button>',
  'stl 보통':
    '<button type="button" class="stl-button stl-button-secondary" data-key="demo"><span>불러오기</span></button>',
  'stl 주 · 위험 · 넓힘':
    '<button type="button" class="stl-button stl-button-primary" data-stretch="true" data-danger="true" data-testid="demo-id"><span class="capa-icon" aria-hidden="true">delete</span><span>삭제</span></button>',
  'stl 까닭 잠김':
    '<span class="stl-tipwrap"><button type="button" class="stl-button stl-button-secondary" data-key="demo" aria-disabled="true" aria-describedby="ID"><span>보관</span></button><span class="capa-tip" role="tooltip" id="ID" hidden="">리비전을 고르세요</span></span>',
  'stl 까닭 없는 잠김':
    '<button type="button" class="stl-button stl-button-secondary" disabled=""><span>보관</span></button>',
  'stl 일하는 중':
    '<button type="button" class="stl-button stl-button-tertiary" data-busy="true" disabled=""><span class="stl-spinner" aria-hidden="true"></span><span>저장</span></button>',
  'adm 보통':
    '<span class="adm-help-wrap"><button type="button" class="adm-button" data-kind="secondary" data-key="demo" aria-label="새로 고침"><span class="capa-icon" aria-hidden="true">refresh</span><span>새로 고침</span></button></span>',
  'adm 풍선 잠김':
    '<span class="adm-help-wrap" tabindex="0" aria-describedby="ID"><button type="button" class="adm-button" data-kind="primary" disabled="" aria-label="적용"><span>적용</span></button><span class="capa-tip" role="tooltip" id="ID" hidden="">글 칸이 비었습니다</span></span>',
  'adm 글 줄임':
    '<span class="adm-help-wrap"><button type="submit" class="adm-button" data-kind="secondary" aria-label="Excel 붙여넣기"><span><span class="adm-cut">Excel </span>붙여넣기</span></button><span class="capa-tip" role="tooltip" id="ID" hidden="">Excel 붙여넣기</span></span>',
  'admlink 보통':
    '<a class="adm-button" data-kind="secondary" data-key="demo" href="/demo.csv" download=""><span class="capa-icon" aria-hidden="true">download</span><span>CSV 다운로드</span></a>',
  'admlink 글 줄임':
    '<span><a class="adm-button" data-kind="secondary" href="/demo.csv" download="" aria-label="CSV 다운로드"><span>CSV<span class="adm-cut"> 다운로드</span></span></a><span class="capa-tip" role="tooltip" id="ID" hidden="">CSV 다운로드</span></span>',
  'hs 보통':
    '<button type="button" class="hs-button hs-button-primary" data-key="demo"><span class="capa-icon" aria-hidden="true">save</span><span>저장</span></button>',
  'hs 풍선 잠김':
    '<span class="hs-tipped" tabindex="0" aria-describedby="ID"><button type="button" class="hs-button" disabled=""><span>비우기</span></button><span class="capa-tip" role="tooltip" id="ID" hidden="">비울 것이 없습니다</span></span>',
  'hs 일하는 중':
    '<button type="button" class="hs-button" disabled="" aria-busy="true"><span class="capa-icon hs-spin" aria-hidden="true">progress_activity</span><span>저장</span></button>',
  'space 보통':
    '<button type="button" class="st-button st-button-secondary" data-testid="demo-id"><span>맞춤</span></button>',
  'space 주 · 넓힘 · 풍선 잠김':
    '<button type="button" class="st-button st-button-primary st-stretch" disabled=""><span class="capa-icon" aria-hidden="true">save</span><span>배치 저장</span></button>',
  'calc 작은 고리':
    '<a class="calc-button calc-button-small" href="/demo.csv" download="demo.csv" data-key="demo"><span class="capa-icon" aria-hidden="true">download</span><span>CSV</span></a>',
  'calc 고리':
    '<a class="calc-button" href="/demo.csv" download="demo.csv" data-key="demo"><span class="capa-icon" aria-hidden="true">download</span><span>CSV</span></a>',
  'calc 넓은 단추':
    '<button type="button" class="calc-button calc-button-wide" data-key="demo" disabled=""><span class="capa-icon" aria-hidden="true">filter_alt_off</span><span>모두 지우기</span></button>',
  'pcd 보통':
    '<span class="pcd-tertiary-wrap"><button type="button" class="pcd-tertiary " data-key="demo"><span class="capa-icon" aria-hidden="true">call_split</span><span>이 공정 제약 시뮬레이션</span></button></span>',
  'pcd 그림만 · 풍선 잠김':
    '<span class="pcd-tertiary-wrap" tabindex="0" aria-describedby="ID"><button type="button" class="pcd-tertiary pcd-step" disabled="" aria-label="앞 미달 달"><span class="capa-icon" aria-hidden="true">chevron_left</span></button><span class="capa-tip" role="tooltip" id="ID" hidden="">앞 달이 없습니다</span></span>',
  'capa 풍선':
    '<button type="button" class="capa-button capa-button-primary" data-key="demo" aria-describedby="ID"><span class="capa-icon" aria-hidden="true">check</span>적용</button><span class="capa-tip" role="tooltip" id="ID" hidden="">적용 글</span>',
  'capa 풍선 없음 · 잠김':
    '<button type="button" class="capa-button" data-key="demo" disabled=""><span class="capa-icon" aria-hidden="true">undo</span>되돌리기</button>',
  'tool 보통':
    '<button type="button" class="capa-tool" aria-label="찾기" data-key="demo"><span class="capa-icon" aria-hidden="true">search</span></button><span class="capa-tip" role="tooltip" id="ID" hidden="">찾기</span>',
  'tool 값 표지 · 여는 단추':
    '<button type="button" class="capa-tool" aria-label="칸 보이기" aria-expanded="true"><span class="capa-icon" aria-hidden="true">visibility</span><span class="capa-tool-count" data-testid="capa-tool-count">2</span></button><span class="capa-tip" role="tooltip" id="ID" hidden="">칸 보이기</span>',
  'bar 보통':
    '<span class="cg-bar-slot"><button type="button" class="capa-tool" aria-label="찾기" data-key="demo"><span class="capa-icon" aria-hidden="true">search</span></button><span class="capa-tip" role="tooltip" id="ID" hidden="">찾기</span></span>',
  'bar 잠김':
    '<span class="cg-bar-slot"><button type="button" class="capa-tool" aria-label="줄 더하기" disabled="" data-key="demo"><span class="capa-icon" aria-hidden="true">add</span></button><span class="capa-tip" role="tooltip" id="ID" hidden="">줄 더하기</span></span>',
  'bar 값 표지 · 여는 단추':
    '<span class="cg-bar-slot"><button type="button" class="capa-tool" aria-label="칸 보이기 · 숨기기" aria-expanded="true" data-key="demo"><span class="capa-icon" aria-hidden="true">visibility</span><span class="capa-tool-count" data-testid="capa-tool-count">2</span></button><span class="capa-tip" role="tooltip" id="ID" hidden="">칸 보이기 · 숨기기</span></span>',
  'pick 보통':
    '<button type="button" class="capa-button" aria-expanded="false" title="열 보이기 · 숨기기" data-key="demo" data-count="0"><span class="capa-icon" aria-hidden="true">visibility_off</span>열 0개 숨김</button>',
  'pick 숨긴 수 · 열림':
    '<button type="button" class="capa-button" aria-expanded="true" title="열 보이기 · 숨기기" data-key="demo" data-count="2"><span class="capa-icon" aria-hidden="true">visibility_off</span>열 2개 숨김</button>',
  'glyph 보통':
    '<button type="button" class="cg-tb-btn cg-tb-glyph" aria-label="단축키" title="단축키" aria-expanded="false" data-key="cg-keys">keyboard</button>',
  'glyph 열림':
    '<button type="button" class="cg-tb-btn cg-tb-glyph" aria-label="단축키" title="단축키" aria-expanded="true" data-key="cg-keys" aria-controls="ID">keyboard</button>',
  'copy 보통':
    '<div class="capa-diag-copy"><button type="button" class="capa-diag-copy-button" title="메신저에 붙여 넣을 글">진단 글 복사</button></div>',
  'map3d 끔':
    '<button type="button" class="capa-space3d-mapbtn" data-testid="capa-space3d-map-toggle" aria-pressed="false" aria-keyshortcuts="M"><span class="capa-icon" aria-hidden="true">map</span><span>지도</span></button>',
  'map3d 켬':
    '<button type="button" class="capa-space3d-mapbtn" data-testid="capa-space3d-map-toggle" aria-pressed="true" aria-keyshortcuts="M"><span class="capa-icon" aria-hidden="true">map</span><span>지도</span></button>',
  'more3d 접힘':
    '<button type="button" class="capa-space3d-more" aria-expanded="false">3줄 더 보기</button>',
  'more3d 펼침':
    '<button type="button" class="capa-space3d-more" aria-expanded="true">접기</button>',
}
