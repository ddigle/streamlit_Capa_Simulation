// Purpose: 1:1 대화 규칙 — 대화 묶음(여덟 · 대화마다 40줄) · 줄 상태(받음 확인 · 까닭 · 6초 무답) · 20초 알림 · 떠난 상대 · 막은 아이디 목록 · 허브에 맞출 설정 말 줄(순수 — DOM · 캔버스 · 다리 0, 시계는 부르는 쪽이 줌).
import { NAME_MAX } from '../base.js';

// 대화 수 · 대화마다 줄 수 · 받음 확인을 기다리는 시간 · 대화마다 알림 사이 · 머리 위 편지 표 · 떠난 상대의 대화를 두는 시간 · 같은 아이디로 돌아온
// 사람에게 잇는 시간 · 막은 사람 수
export const TALKS = 8, LINES = 40, WAIT_MS = 6000, TOAST_GAP = 20000, MARK_MS = 10000, KEEP_MS = 600000, BACK_MS = 15000, BLOCK_MAX = 50;
// 허브의 설정 통(막기 · 풀기 · 받지 않기) — 열 개까지 잇달아, 그 뒤 하나씩. 채움은 허브(1초)보다 조금 느리게 센다
export const SET_TOKENS = 10, SET_REFILL = 1100;

// ---- 대화 묶음 ---------------------------------------------------------------
// 글은 메모리에만 둔다. 대화 하나 = { id: 화면이 쥐는 열쇠, by · name: 상대, hub: 그 by 를 안 서버, lines, unread: 안 읽은 수, draft: 쓰던 글, at: 마지막으로 오간
// 때, heard: 온 말 차례(마지막으로 온 것이 가장 크다), gone: 마을을 떠난 때(있으면 null), told: 마지막 알림 때 }. open 은 지금 보고 있는 대화의 id(없으면 0), hub 는 지금 서버를 가르는 내 사람 열쇠(서버가 다시
// 뜨면 모두의 열쇠가 바뀐다), cut 은 연결이 끊긴 때(이어져 있으면 null), near 는 놀이 판 아래에 대화를 펴 둔 상대의 열쇠(없으면 null — 보던 대화와 같이 읽은 것으로 친다)
export const newBook = () => ({ talks: [], last: 0, heard: 0, open: 0, hub: null, cut: null, near: null });
export const talkOf = (book, id) => book.talks.find((t) => t.id === id) || null;
export const talkBy = (book, by) => book.talks.find((t) => t.by === by) || null;
export const unreadOf = (book) => book.talks.reduce((n, t) => n + t.unread, 0);
// 안 읽은 말이 있는 대화 가운데 가장 최근에 온 것(없으면 null) — 막은 사람(his(사람 열쇠, 아이디) 가 참)의 것은 치지 않는다
export const lastUnread = (book, his) => book.talks.reduce((a, t) => (t.unread && !his(t.by, t.name) && (!a || t.heard > a.heard) ? t : a), null);
// 그 사람과의 대화 — 없으면 새로. 여덟이 찼으면 보고 있지 않은 것 가운데 가장 오래 말이 없던 것을 걷는다
export function talkWith(book, by, name, now) {
  let t = talkBy(book, by);
  if (!t) {
    while (book.talks.length >= TALKS) {
      const old = book.talks.filter((x) => x.id !== book.open).reduce((a, b) => (b.at < a.at ? b : a));
      book.talks.splice(book.talks.indexOf(old), 1);
    }
    t = { id: ++book.last, by, name, hub: book.hub, lines: [], unread: 0, heard: 0, draft: '', at: now, gone: null, told: null };
    book.talks.push(t);
  }
  t.name = name; t.hub = book.hub; t.at = now; return t;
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
  t.heard = ++book.heard; if (here && (book.open === t.id || book.near === by)) return { talk: t, toast: false };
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
// 지금 마을 사람들([{ by, name }])에 대화를 맞춘다 — 바뀐 아이디를 따라 고치고, 떠난 때를 적는다. 연결이 끊긴 사이 떠났으면 떠난 때는 끊긴 때다(언제 떠났는지
// 모른다). 같은 서버에서 열쇠가 다르면 아이디가 같아도 남이라 잇지 않고, 서버가 다시 떠 열쇠가 모두 바뀌었을 때만 떠난 지 15초 안에 온 같은 아이디로 잇는다
export function seeTalks(book, people, now) {
  const at = new Map(people.map((p) => [p.by, p])), left = book.cut === null ? now : Math.min(now, book.cut);
  for (const t of book.talks) {
    let p = at.get(t.by);
    if (!p) {
      if (t.gone === null) t.gone = left;
      p = t.hub !== book.hub && now - t.gone <= BACK_MS ? people.find((q) => q.name && foldName(q.name) === foldName(t.name) && !talkBy(book, q.by)) : null;
    }
    if (p) { t.by = p.by; t.name = p.name; t.hub = book.hub; t.gone = null; }
  }
}
// 막은 사람(his(사람 열쇠, 아이디) 가 참)의 안 읽은 수를 걷는다
export function dropUnread(book, his) { for (const t of book.talks) if (his(t.by, t.name)) t.unread = 0; }
// 떠난 지 10분이 지난 대화를 걷는다(보고 있는 것은 둔다) — 걷은 것이 있으면 참
export function dropGone(book, now) {
  const n = book.talks.length; book.talks = book.talks.filter((t) => t.id === book.open || t.gone === null || now - t.gone <= KEEP_MS);
  return book.talks.length < n;
}

// ---- 막은 아이디 ---------------------------------------------------------------
// 목록(blk)은 아이디이고, known(사람 열쇠 by → 목록에 적힌 아이디)은 그 아이디가 누구인지다. 열쇠는 서버가 떠 있는 동안만 같아서 저장에는 그때의 내 열쇠와
// 함께 두고(blkBy = { me, of: [[by, 아이디], …] }), 내 열쇠가 달라졌으면 버리고 아이디로 다시 맞춘다
export const foldName = (n) => n.toLowerCase();
export const holdsName = (list, name) => list.some((n) => foldName(n) === foldName(name));
// 그 아이디로 막은 사람들의 열쇠
export const tiedTo = (known, name) => [...known].filter(([, n]) => foldName(n) === foldName(name)).map(([by]) => by);
// 그 사람이 막은 사람인가 — 열쇠를 아는 막은 사람의 아이디는 그 사람만 가리킨다(그가 놓은 아이디를 새로 가진 남은 막지 않는다)
export const isShut = (list, known, by, name) => known.has(by) || (holdsName(list, name) && !tiedTo(known, name).length);
export function readKnown(raw, me, list) {
  const ok = (it) => Array.isArray(it) && it.length === 2 && it.every((v) => typeof v === 'string' && v && v.length <= 64) && holdsName(list, it[1]);
  return new Map(me && raw && typeof raw === 'object' && raw.me === me && Array.isArray(raw.of) ? raw.of.filter(ok).slice(0, BLOCK_MAX * 2) : []);
}
export const writeKnown = (known, me) => (me && known.size ? { me, of: [...known].sort(([a], [b]) => (a < b ? -1 : 1)) } : null);
// 저장된 목록을 하나씩 다시 맞춘다 — 글 · 열두 자까지 · 겹침 없이 · 50개까지
export function fixBlocked(list) {
  const out = [];
  for (const n of Array.isArray(list) ? list : []) if (typeof n === 'string' && n && n.length <= NAME_MAX && out.length < BLOCK_MAX && !holdsName(out, n)) out.push(n);
  return out;
}
// 온 사람들([{ by, name }])에 막은 목록을 맞춘다. 이미 아는 막은 사람의 아이디가 바뀌었으면 목록의 이름도 고치고(같은 아이디로 막은 사람이 더 있으면 그 줄은
// 두고 새 아이디를 더함), 처음 보는 사람은 아이디가 목록에 있고 그 아이디의 임자를 모르면 막은 사람이다. 목록이 바뀌었으면 새 목록, 아니면 null
export function followBlocked(list, known, people) {
  let out = null;
  for (const p of people) {
    const was = p.name ? known.get(p.by) : undefined; if (was === undefined || was === p.name) continue;
    known.set(p.by, p.name);
    const rest = out || list, k = rest.findIndex((n) => foldName(n) === foldName(was)); if (k < 0) continue;
    out = rest.slice(); if (tiedTo(known, was).some((by) => by !== p.by)) out.push(p.name); else out[k] = p.name;
    out = fixBlocked(out);
  }
  for (const p of people) if (p.name && isShut(out || list, known, p.by, p.name)) known.set(p.by, p.name);
  return out;
}
// 목록에 없는 이름을 쥔 사람은 잊는다(풀었거나 다른 창이 풀었음)
export function forgetFreed(known, list) { for (const [by, n] of known) if (!holdsName(list, n)) known.delete(by); }

// ---- 허브에 맞출 설정 말 줄 -------------------------------------------------------
// 막기 · 풀기 · 받지 않기는 받음 확인을 받을 때까지 줄에 둔다(되풀이해도 같은 뜻이다). 같은 key 는 마지막 하나만 — 막자마자 풀면 풀기만 남는다.
// 말 하나 = { key, k, to, b, i: 보낸 번호(아직이면 null), at: 보낸 때, hold: 이때까지 쉼 }
export const newDesk = () => ({ jobs: [], tok: SET_TOKENS, tokT: 0 });
// first 면 맨 앞에(같은 아이디의 앞선 막기 · 풀기는 함께 데려온다) — 처음 이어져 막은 아이디 여럿을 맞추는 동안에도 지금 누른 것이 먼저 나간다
export function putJob(desk, key, k, to, b, first) {
  const job = { key, k, to, b, i: null, at: 0, hold: 0 }, rest = desk.jobs.filter((j) => j.key !== key);
  desk.jobs = first ? [...rest.filter((j) => sameBlock(j, job)), job, ...rest.filter((j) => !sameBlock(j, job))] : [...rest, job];
}
// 같은 아이디의 막기 · 풀기는 넣은 차례를 지킨다 — 풀기는 허브가 그 아이디로 쥔 이를 모두 풀므로, 뒤에 넣은 막기보다 늦게 닿으면 그 막기까지 푼다
const sameBlock = (a, b) => a.k === 'blk' && b.k === 'blk' && foldName(a.b.n) === foldName(b.b.n);
// 그 아이디를 막으려던 말을 걷는다 — 이제 푼다
export function dropBlocks(desk, name) { desk.jobs = desk.jobs.filter((j) => j.k !== 'blk' || !j.b.on || foldName(j.b.n) !== foldName(name)); }
// 다음에 보낼 말 — 통이 비었거나 보낼 것이 없으면 null. 보낸 지 6초가 지나도록 답이 없는 것은 다시 보낸다
export function nextJob(desk, now) {
  desk.tok = Math.min(SET_TOKENS, desk.tok + Math.max(0, now - desk.tokT) / SET_REFILL); desk.tokT = now;
  if (desk.tok < 1) return null;
  return desk.jobs.find((j, n) => now >= j.hold && (j.i === null || now - j.at >= WAIT_MS) && !desk.jobs.slice(0, n).some((o) => sameBlock(o, j))) || null;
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
