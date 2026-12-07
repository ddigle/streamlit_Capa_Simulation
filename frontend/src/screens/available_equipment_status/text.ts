// Purpose: 가용설비 현황 짧은 화면 글(단추 · 칸 이름 · 탭 이름) — 지금 앱 글 그대로.
// 값이 든 글 · 긴 풍선은 서버가 낸다(결정 4).
export const TITLE = '가용설비 현황'

export const TABS = [
  { id: 'master', label: '설비 마스터', icon: 'table_rows' },
  { id: 'summary', label: 'Summary', icon: 'insights' },
  { id: 'preference', label: 'Preference', icon: 'tune' },
] as const
export type TabId = (typeof TABS)[number]['id']

/** 사이드바 「설비 조회 조건」 카드 아이콘(지금 condition_card 기본 :material/tune:). */
export const CARD_ICON = 'tune'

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
  // 셋째 「가용 대 필요」 — 공정 하나를 고른 동안 주차별 가용 선 + 필요 선(views-17 — React 판 단독, 지금 앱 짝 없음).
  availabilityViews: ['주차별 추이', '공정별 내역', '가용 대 필요'],
  unitViews: ['상태 분포', '호기 목록', '생애주기 일정'],
  inactiveViews: ['기준일 시점', '그 달 전체'],
  expressions: ['차트', '표'],
  // 아직 옮기지 않은 볼 내용의 자리 글(옮긴 볼 내용 — MainUnits.QUESTION_VIEWS 줄. 다섯 모두 옮겨 지금은 서지 않음).
  notYet: '이 볼 내용은 다음 판에서 옮깁니다 — 연결 대기',
  card: '설비 조회 조건',
  period: '조회일',
  asOf: '기준일',
  all: '전체',
  settings: '가용설비 설정',
  cutoffSave: 'Cut-off 저장',
  cutoffFill: '설비 공정으로 채우기',
  cutoffLocked: 'Cut-off 잠김',
  cutoffAdd: '행 추가',
  cutoffRemove: '행 지우기',
  cutoffColumns: ['공정', 'Cutoff일수', '비고'],
  cutoffNoFill: '더할 공정이 없습니다.',
  cutoffFilled: (count: number) => `${count}개 행을 표 끝에 더했습니다.`,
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
