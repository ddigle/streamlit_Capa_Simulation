// 가용설비 현황 짧은 화면 글(단추 · 칸 이름 · 탭 이름) — 지금 앱 글 그대로. 값이 든 글 · 긴 풍선은 서버가 낸다(결정 4).
export const TITLE = '가용설비 현황'

export const TABS = [
  { id: 'master', label: '설비 마스터', icon: 'table_rows' },
  { id: 'summary', label: 'Summary', icon: 'insights' },
  { id: 'preference', label: 'Preference', icon: 'tune' },
] as const
export type TabId = (typeof TABS)[number]['id']

export const SUMMARY_TABS = [
  { id: 'main', label: 'Main', icon: 'dashboard' },
  { id: 'gap', label: 'Static 대비 일정', icon: 'compare_arrows' },
] as const
export type SummaryTabId = (typeof SUMMARY_TABS)[number]['id']

export const TEXT = {
  question: '볼 내용',
  view: '보기',
  expression: '표현',
  questions: ['가용대수', '호기 현황', '비가동 호기', 'Qual 일정', '단계 전환'],
  availabilityViews: ['주차별 추이', '공정별 내역'],
  expressions: ['차트', '표'],
  // 이 판(웨이브 2)에서 옮긴 볼 내용은 가용대수 하나 — 나머지는 다음 웨이브(open_points).
  notYet: '이 볼 내용은 다음 판에서 옮깁니다 — 연결 대기',
  gapNotYet: 'Static 대비 일정 — 연결 대기',
  card: '설비 조회 조건',
  period: '조회일',
  process: '공정소분류',
  processPlaceholder: '전체 공정 · 검색 가능',
  all: '전체',
  settings: '가용설비 설정',
  cutoffSave: 'Cut-off 저장',
  cutoffFill: '설비 공정으로 채우기',
  cutoffLocked: 'Cut-off 잠김',
  cutoffAdd: '행 추가',
  cutoffRemove: '행 지우기',
  cutoffColumns: ['공정', 'Cutoff일수', '비고'],
  cutoffNoFill: '더할 공정이 없습니다 — 설비 공정이 모두 표에 있습니다.',
  cutoffFilled: (count: number) => `빠진 공정 ${count}개를 빈 행으로 덧붙였습니다 — 값을 적어 저장하세요.`,
  close: '닫기',
  manualSave: '입력 비가동 저장',
  manualRevert: '되돌리기',
  savedBy: '저장자(선택)',
  note: '변경 메모',
  history: '저장 이력',
  noHistory: '아직 저장한 적이 없습니다.',
  failed: '불러오지 못했습니다 — 새로고침 뒤 다시 엽니다.',
  sending: '보내는 중',
} as const
