// Purpose: 커뮤니티 화면 글 — 아이디 칸 · 단추 · 연결 표지 · 아이디 거절 물러섬 글(서버가 글을 주면 그 글이 먼저다).
import type { Status } from './transport.ts'

export const COMMUNITY_TEXT = {
  /** 게임 창 이름(읽기 도구) — 게임 이름. */
  frameTitle: '텃밭마을',
  /** 아이디 칸 — 이름 줄 없이 칸 안 안내 글이 이름과 예를 함께 말한다(자유 글 칸 한 꼴 「<칸 이름> · 예: <예>」). */
  nameLabel: '아이디',
  namePlaceholder: '아이디 · 예: 텃밭지기',
  enter: '들어가기',
  cancel: '취소',
  back: '이 창으로 다시 들어오기',
  status: {
    live: '실시간',
    slow: '느린 연결',
    retry: '다시 붙는 중',
    moved: '다른 창에서 들어왔어요',
    full: '마을이 꽉 찼어요',
    off: '',
  } satisfies Record<Status, string>,
  /** 허브 거절 글이 비었을 때만. */
  refusal: {
    name_invalid: '쓸 수 없는 아이디예요',
    name_taken: '다른 사람이 쓰는 아이디예요',
  } as Record<string, string>,
} as const
