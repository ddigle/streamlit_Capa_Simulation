// Purpose: 남의 저장으로 다시 세운 그 탭 설비 편집본의 버림 알림(EQ-05) id 한 곳 — Space 와 설비 마스터가 같은 다시 세움을 같은 id 로 싣는다.

/** 다시 세운 편집본 번호(서버 Space meta.draftId · 설비 마스터 noticeId — 같은 그 탭 설비 편집본)마다 한 번(지금 앱은 다시 세운 회차에 한 번 낸다). */
export function rebuiltNoticeId(draftId: string): string {
  return `EQ-05:${draftId}`
}
