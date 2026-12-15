// Purpose: 텃밭마을 서버 저장의 손님 규칙 — 시작할 판 고르기 · 판 번호 올리기 · 브라우저 사본의 꼴 · 보낼 때 셈(순수 — 시계 · 저장소 · 통신 0).
// 낱말: 차례표(turn) — 서버가 열 때 주는 쓸 권리. 사본(Copy) — 이 화면이 쥔 판과 그 번호. 손댐 — 사람이 해서 생긴 바뀜(날 넘김은 아니다).
// 사본의 turns 는 그 판을 손댄 차례표들이고 끝이 만든 이(made)다 — 서버 판을 만든 차례표가 여기 있을 때만 번호(rev)를 견준다. 서버가 꺼진 뒤
// 다른 PC 가 이어 쓴 판보다 낡은 사본의 번호가 클 수 있어, 번호만으로는 어느 쪽이 새것인지 모른다.

/** 게임 판(v2) — 안은 보지 않는다. */
export type Save = Record<string, unknown>
/** 서버가 아는 가장 새 판 — rev 0 이면 판이 없다(made · save 는 null). */
export type Head = { rev: number; made: string | null; save: Save | null }
export type Copy = {
  /** 이 사본을 쥔 창의 차례표. */
  own: string
  rev: number
  /** 이 판을 손댄 차례표들(오래된 것부터). */
  turns: string[]
  save: Save | null
}

export const BOX_KEY_PREFIX = 'tbm.box.v1:'
export const TURNS_MAX = 20

/** 조용하다 처음 바뀌면 이만큼 뒤 · 이어지는 동안은 앞 보냄에서 이만큼 사이로 보낸다. */
export const FIRST_SEND_MS = 1_000
export const SEND_EVERY_MS = 5_000
/** 실패한 뒤 다시 보내기까지 — 2 · 4 · 8 · 16 · 30초. */
export const RETRY_FIRST_MS = 2_000
export const RETRY_LAST_MS = 30_000
/** 안 닿은 판이 이만큼 남으면 「저장 대기」. */
export const LATE_MS = 10_000
/** 저장소가 쉬는 동안(held) 풀렸는지 보는 사이. */
export const HELD_CHECK_MS = 20_000
/** 떠나며 보내는 본문이 이보다 크면 keepalive 없이 보낸다(브라우저 상한 64KiB). */
export const KEEPALIVE_MAX = 60_000

export function plain(value: unknown): value is Save {
  return value !== null && typeof value === 'object' && !Array.isArray(value)
}

/** 게임 판의 꼴 — v2 물건. */
export function savedGame(value: unknown): value is Save {
  return plain(value) && value.v === 2
}

/** 서버 답의 머리 판 — 꼴이 어긋나면 null(닿지 않은 것으로 읽는다). */
export function headOf(data: Record<string, unknown>): Head | null {
  const { rev, made, save } = data
  if (!Number.isSafeInteger(rev) || (rev as number) < 0) return null
  if (rev === 0) return { rev: 0, made: null, save: null }
  return typeof made === 'string' && made && savedGame(save) ? { rev: rev as number, made, save } : null
}

/** 시작할 판 — 서버에도 사본에도 없으면 옮기기(move), 사본이 이어 쓴 것이면 사본(copy), 그 밖은 서버(server). */
export function choose(head: Head, copy: Copy | null): 'move' | 'copy' | 'server' {
  const held = copy !== null && copy.rev > 0 ? copy : null
  if (head.rev === 0) return held ? 'copy' : 'move'
  if (!held || head.made === null || !held.turns.includes(head.made)) return 'server'
  return held.rev >= head.rev ? 'copy' : 'server'
}

/** 고른 판으로 새 차례표의 사본을 짓는다. */
export function begin(turn: string, head: Head, copy: Copy | null): { pick: 'move' | 'copy' | 'server'; copy: Copy } {
  const pick = choose(head, copy)
  if (pick === 'copy' && copy) return { pick, copy: { ...copy, own: turn } }
  if (pick === 'server' && head.made !== null) return { pick, copy: { own: turn, rev: head.rev, turns: [head.made], save: head.save } }
  return { pick, copy: { own: turn, rev: 0, turns: [], save: null } }
}

/** 게임이 준 판을 사본에 적는다. 손댔거나 이 차례표가 이미 손댄 판이면 번호를 올리고, 그 밖(날 넘김)은 판만 갈아 쥔다. 번호가 0 이면 그대로다
 *  — 열어만 본 새 판은 어디에도 남기지 않는다. */
export function written(copy: Copy, save: Save, hand: boolean): Copy {
  const mine = copy.turns.at(-1) === copy.own
  if (hand || mine) {
    const turns = mine ? copy.turns : [...copy.turns.filter((turn) => turn !== copy.own), copy.own].slice(-TURNS_MAX)
    return { ...copy, rev: copy.rev + 1, turns, save }
  }
  return copy.rev === 0 ? copy : { ...copy, save }
}

export function copyText(copy: Copy): string {
  return JSON.stringify(copy)
}

/** 저장소 글 → 사본. 꼴이 어긋나면 null. */
export function copyOf(text: string | null): Copy | null {
  if (text === null) return null
  let raw: unknown
  try {
    raw = JSON.parse(text)
  } catch {
    return null
  }
  if (!plain(raw)) return null
  const { own, rev, turns, save } = raw
  if (typeof own !== 'string' || !Number.isSafeInteger(rev) || (rev as number) <= 0) return null
  if (!Array.isArray(turns) || !turns.length || !turns.every((turn) => typeof turn === 'string' && turn) || !savedGame(save)) return null
  return { own, rev: rev as number, turns: (turns as string[]).slice(-TURNS_MAX), save }
}

/** 바뀐 판을 보내기까지 — 앞 보냄(없으면 null)과 이어진 실패 수로 셈한다. */
export function sendWait(now: number, sentAt: number | null, fails: number): number {
  if (fails > 0) return Math.min(RETRY_LAST_MS, RETRY_FIRST_MS * 2 ** (fails - 1))
  return sentAt === null ? FIRST_SEND_MS : Math.max(FIRST_SEND_MS, sentAt + SEND_EVERY_MS - now)
}
