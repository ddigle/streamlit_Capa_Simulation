// Purpose: 껍데기 고정 글 가운데 아직 파이썬 글 표에서 뽑지 않은 몇 줄(지금 앱 툴바 스크립트 · 화면 파일에 글자로 있는 것).
// 탭 줄 · 알림 칸 글은 서버 껍데기 목록(texts)이 준다. 나중에 text/gen/ 생성물로 옮긴다(L07).
export const SHELL_TEXT = {
  guide: 'Guide',
  // 머리 띠 「VOC」 단추(Guide 왼쪽 — 보드 MB-VOC 나) — 누르면 어느 화면에서나 VOC 새 글 팝업. 풍선 · 접근성 이름 · 팝업을 열지 못한 때 제목.
  voc: 'VOC',
  vocTitle: 'VOC 새 글 쓰기',
  // 툴바 단추 풍선(브라우저 title) · 접근성 이름 — 지금 page_guide · print_button · theme_toggle 스크립트 글 그대로.
  guideTitle: '이 화면의 설정과 쓰는 법',
  print: 'Print',
  printTitle: '이 화면을 인쇄합니다',
  printLabel: '인쇄',
  dark: 'Dark',
  light: 'Light',
  darkTitle: '어두운 테마로 바꿉니다',
  lightTitle: '밝은 테마로 바꿉니다',
  appName: 'S.PKG CAPA',
  appSub: 'AX Management',
  enter: '들어가기',
  devLogin: '개발 로그인',
  ssoOff: '통합인증 꺼짐',
  devPc: '개발 PC',
  placeholder: '아직 옮기지 않은 화면',
  loading: '불러오는 중',
  serverChanged: '서버가 바뀌었습니다 — 새로 읽어 주세요',
  failed: '불러오지 못했습니다',
  // 팝업 머리 아이콘 닫기 단추의 접근성 이름(지금 st.dialog 머리 단추 — 「Close」 대신 화면 말).
  close: '닫기',
} as const
