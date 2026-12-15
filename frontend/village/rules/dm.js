// Purpose: 1:1 대화 규칙 — 대화 묶음(여덟 · 대화마다 40줄) · 줄 상태(받음 확인 · 까닭 · 6초 무답) · 20초 알림 · 떠난 상대 · 막은 아이디 목록 · 허브에 맞출 설정 말 줄(순수 — DOM · 캔버스 · 다리 0, 시계는 부르는 쪽이 줌).
import { NAME_MAX } from '../base.js';

// 대화 수 · 대화마다 줄 수 · 받음 확인을 기다리는 시간 · 대화마다 알림 사이 · 머리 위 편지 표 · 떠난 상대의 대화를 두는 시간 · 같은 아이디로 돌아온
// 사람에게 잇는 시간 · 막은 사람 수
export const TALKS = 8, LINES = 40, WAIT_MS = 6000, TOAST_GAP = 20000, MARK_MS = 10000, KEEP_MS = 600000, BACK_MS = 15000, BLOCK_MAX = 50;
// 허브의 설정 통(막기 · 풀기 · 받지 않기) — 열 개까지 잇달아, 그 뒤 하나씩. 채움은 허브(1초)보다 조금 느리게 센다
export const SET_TOKENS = 10, SET_REFILL = 1100;

// ---- 대화 묶음 ---------------------------------------------------------------
// 글은 메모리에만 둔다. 대화 하나 = { id: 화면이 쥐는 열쇠, by · name: 상대, lines, unread: 안 읽은 수, draft: 쓰던 글, at: 마지막으로 오간 때,
// gone: 마을을 떠난 때(있으면 null), told: 마지막 알림 때 }. open 은 지금 보고 있는 대화의 id(없으면 0)
export const newBook = () => ({ talks: [], last: 0, open: 0 });
export const talkOf = (book, id) => book.talks.find((t) => t.id === id) || null;
export const talkBy = (book, by) => book.talks.find((t) => t.by === by) || null;
export const unreadOf = (book) => book.talks.reduce((n, t) => n + t.unread, 0);
// 그 사람과의 대화 — 없으면 새로. 여덟이 찼으면 보고 있지 않은 것 가운데 가장 오래 말이 없던 것을 걷는다
export function talkWith(book, by, name, now) {
  let t = talkBy(book, by);
  if (!t) {
    while (book.talks.length >= TALKS) {
      const old = book.talks.filter((x) => x.id !== book.open).reduce((a, b) => (b.at < a.at ? b : a));
      book.talks.splice(book.talks.indexOf(old), 1);
    }
    t = { id: ++book.last, by, name, lines: [], unread: 0, draft: '', at: now, gone: null, told: null };
    book.talks.push(t);
  }
  t.name = name; t.at = now; return t;
}
// 보던 대화를 바꾼다(0 이면 아무것도 보지 않음). 연 대화는 읽은 것이 되고, 앞서 보던 대화에 줄도 쓰던 글도 없으면 걷는다
export function readTalk(book, id) {
  const was = talkOf(book, book.open); book.open = id;
  if (was && was.id !== id && !was.lines.length && !was.draft) book.talks.splice(book.talks.indexOf(was), 1);
  const t = talkOf(book, id); if (t) t.unread = 0; else book.open = 0;
  return t;
}
// 줄 하나 = { i: 봉투 번호(받은 줄은 null), mine, m, st, code, at }. st — got 받은 줄 · sent 보내는 중 · ok 닿음 · fail 까닭(code) · dunno 6초 무답
function addLine(t, line) { t.lines.push(line); if (t.lines.length > LINES) t.lines.shift(); t.at = line.at; return line; }
export const addSent = (t, i, m, now) => addLine(t, { i, mine: true, m, st: 'sent', code: null, at: now });
// 온 말 — 보고 있지 않은 대화면(here 거짓 — 화면이 숨었으면 펼친 대화도) 안 읽은 수를 올리고, 그 대화에서 20초 안에 알리지 않았으면 toast 참
export function addHeard(book, by, name, m, now, here) {
  const t = talkWith(book, by, name, now); addLine(t, { i: null, mine: false, m, st: 'got', code: null, at: now });
  if (here && book.open === t.id) return { talk: t, toast: false };
  t.unread = Math.min(LINES, t.unread + 1);
  const toast = t.told === null || now - t.told >= TOAST_GAP; if (toast) t.told = now;
  return { talk: t, toast };
}
// 받음 확인 — 늦게 와도(6초 뒤) 줄을 고친다. 그 번호의 줄이 없으면 null
export function ackLine(book, i, ok, code) {
  for (const t of book.talks) for (const l of t.lines) if (l.mine && l.i === i) { l.st = ok ? 'ok' : 'fail'; l.code = ok ? null : String(code || ''); return l; }
  return null;
}
// 6초가 지나도록 받음 확인이 없는 줄 — 바뀐 줄이 있으면 참
export function waitLines(book, now) {
  let hit = false;
  for (const t of book.talks) for (const l of t.lines) if (l.st === 'sent' && now - l.at >= WAIT_MS) { l.st = 'dunno'; hit = true; }
  return hit;
}
const WHY = { gone: '마을에 없어요', closed: '지금 1:1 을 받지 않아요', rate: '너무 빨라요', old: '상대 화면이 옛 판이에요' };
// 줄 곁 글 — 닿은 줄 · 받은 줄은 빈 글. 까닭 넷 밖의 것(크기 · 꼴 · 끊김 · 끄개)은 한 글이다
export function lineNote(l) {
  if (l.st === 'sent') return '보내는 중';
  if (l.st === 'dunno') return '전해졌는지 몰라요';
  return l.st === 'fail' ? (Object.hasOwn(WHY, l.code) ? WHY[l.code] : '보내지 못했어요') : '';
}
// 지금 마을 사람들([{ by, name }])에 대화를 맞춘다 — 바뀐 아이디를 따라 고치고, 떠난 때를 적고, 떠난 지 15초 안에 같은 아이디가 다른 사람 열쇠로
// 오면(서버가 다시 떠 열쇠가 바뀜) 그 사람으로 잇는다
export function seeTalks(book, people, now) {
  const at = new Map(people.map((p) => [p.by, p]));
  for (const t of book.talks) {
    let p = at.get(t.by);
    if (!p) {
      if (t.gone === null) t.gone = now;
      p = now - t.gone <= BACK_MS ? people.find((q) => q.name && foldName(q.name) === foldName(t.name) && !talkBy(book, q.by)) : null;
    }
    if (p) { t.by = p.by; t.name = p.name; t.gone = null; }
  }
}
// 떠난 지 10분이 지난 대화를 걷는다(보고 있는 것은 둔다) — 걷은 것이 있으면 참
export function dropGone(book, now) {
  const n = book.talks.length; book.talks = book.talks.filter((t) => t.id === book.open || t.gone === null || now - t.gone <= KEEP_MS);
  return book.talks.length < n;
}

// ---- 막은 아이디 ---------------------------------------------------------------
// 저장에는 아이디만 둔다. 사람 열쇠(by)는 서버가 다시 뜨면 바뀌므로 known(by → 목록에 적힌 아이디)은 메모리에만 둔다
export const foldName = (n) => n.toLowerCase();
export const holdsName = (list, name) => list.some((n) => foldName(n) === foldName(name));
// 저장된 목록을 하나씩 다시 맞춘다 — 글 · 열두 자까지 · 겹침 없이 · 50개까지
export function fixBlocked(list) {
  const out = [];
  for (const n of Array.isArray(list) ? list : []) if (typeof n === 'string' && n && n.length <= NAME_MAX && out.length < BLOCK_MAX && !holdsName(out, n)) out.push(n);
  return out;
}
// 온 사람들([{ by, name }])에 막은 목록을 맞춘다. 이미 아는 막은 사람의 아이디가 바뀌었으면 목록의 이름도 고치고(먼저 — 그가 놓은 아이디를 같은 때
// 남이 가져가도 그 남을 막지 않게), 처음 보는 사람은 아이디가 목록에 있으면 막은 사람이다. 목록이 바뀌었으면 새 목록, 아니면 null
export function followBlocked(list, known, people) {
  let out = null;
  for (const p of people) {
    const was = p.name ? known.get(p.by) : undefined; if (was === undefined || was === p.name) continue;
    known.set(p.by, p.name);
    const rest = out || list, k = rest.findIndex((n) => foldName(n) === foldName(was)); if (k < 0) continue;
    out = rest.slice(); out[k] = p.name; out = fixBlocked(out);
  }
  for (const p of people) if (p.name && !known.has(p.by) && holdsName(out || list, p.name)) known.set(p.by, p.name);
  return out;
}
// 목록에 없는 이름을 쥔 사람은 잊는다(풀었거나 다른 창이 풀었음)
export function forgetFreed(known, list) { for (const [by, n] of known) if (!holdsName(list, n)) known.delete(by); }

// ---- 허브에 맞출 설정 말 줄 -------------------------------------------------------
// 막기 · 풀기 · 받지 않기는 받음 확인을 받을 때까지 줄에 둔다(되풀이해도 같은 뜻이다). 같은 key 는 마지막 하나만 — 막자마자 풀면 풀기만 남는다.
// 말 하나 = { key, k, to, b, i: 보낸 번호(아직이면 null), at: 보낸 때, hold: 이때까지 쉼 }
export const newDesk = () => ({ jobs: [], tok: SET_TOKENS, tokT: 0 });
// first 면 맨 앞에 — 처음 이어져 막은 아이디 여럿을 맞추는 동안에도 지금 누른 것이 먼저 나간다
export function putJob(desk, key, k, to, b, first) {
  const job = { key, k, to, b, i: null, at: 0, hold: 0 }, rest = desk.jobs.filter((j) => j.key !== key);
  desk.jobs = first ? [job, ...rest] : [...rest, job];
}
// 다음에 보낼 말 — 통이 비었거나 보낼 것이 없으면 null. 보낸 지 6초가 지나도록 답이 없는 것은 다시 보낸다
export function nextJob(desk, now) {
  desk.tok = Math.min(SET_TOKENS, desk.tok + Math.max(0, now - desk.tokT) / SET_REFILL); desk.tokT = now;
  if (desk.tok < 1) return null;
  return desk.jobs.find((j) => now >= j.hold && (j.i === null || now - j.at >= WAIT_MS)) || null;
}
export function sentJob(desk, job, i, now) { job.i = i; job.at = now; desk.tok -= 1; }
// 받음 확인 — 너무 빠르다(rate) · 나가지 못했다(lost)면 잠깐 쉬고 다시 보내고, 그 밖은 걷는다. 이 줄의 말이면 참
export function ackJob(desk, i, ok, code, now) {
  const job = desk.jobs.find((j) => j.i === i); if (!job) return false;
  if (!ok && (code === 'rate' || code === 'lost')) { job.i = null; job.hold = now + SET_REFILL; if (code === 'rate') desk.tok = 0; } else desk.jobs.splice(desk.jobs.indexOf(job), 1);
  return true;
}
// 다시 이어졌다 — 답을 기다리던 말은 새로 보낸다
export function againJobs(desk) { for (const j of desk.jobs) { j.i = null; j.hold = 0; } }
