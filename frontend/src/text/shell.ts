// Purpose: 껍데기 고정 글 가운데 아직 파이썬 글 표에서 뽑지 않은 몇 줄(지금 앱 툴바 스크립트 · 화면 파일에 글자로 있는 것).
// 탭 줄 · 알림 칸 글은 서버 껍데기 목록(texts)이 준다. 나중에 text/gen/ 생성물로 옮긴다(L07).
export const SHELL_TEXT = {
  guide: 'Guide',
  print: 'Print',
  dark: 'Dark',
  light: 'Light',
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
