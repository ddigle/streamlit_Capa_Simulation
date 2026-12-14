// Purpose: 커뮤니티 화면 글 — 아이디 칸 · 단추 · 가운데 판(다른 창 · 꽉 참 · 다시 붙는 중) · 아이디 거절 물러섬 글(서버가 글을 주면 그 글이 먼저다).

export const COMMUNITY_TEXT = {
  /** 게임 창 이름(읽기 도구) — 게임 이름. */
  frameTitle: '텃밭마을',
  /** 아이디 칸 — 이름 줄 없이 칸 안 안내 글이 이름과 예를 함께 말한다(자유 글 칸 한 꼴 「<칸 이름> · 예: <예>」). */
  nameLabel: '아이디',
  namePlaceholder: '아이디 · 예: 텃밭지기',
  enter: '들어가기',
  cancel: '취소',
  back: '이 창으로 다시 들어오기',
  /** 가운데 판 — 게임 창이 선 뒤의 실시간 · 느린 연결 · 다시 붙는 중은 게임 창 머리 띠가 같은 낱말로 그린다. */
  status: {
    moved: '다른 창에서 들어왔어요',
    full: '마을이 꽉 찼어요',
    retry: '다시 붙는 중',
  },
  /** 허브 거절 글이 비었을 때만. */
  refusal: {
    name_invalid: '쓸 수 없는 아이디예요',
    name_taken: '다른 사람이 쓰는 아이디예요',
  } as Record<string, string>,
} as const
