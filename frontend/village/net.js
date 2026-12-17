// Purpose: 텃밭마을 통로 — 부모 다리로 받은 이웃 상태(자세 po · se 포함)를 거르고, 내 presence 를 지어(기능마다 거는 덧칸 포함) 바뀐 칸만 보내고, 말 · 감정을 내고(막은 사람의 말은 거름), 1:1 · 놀이로 온 말을 넘기며, 이어질 때마다 앉아 있던 자리를 다시 보고 기능 이름표를 읽어 바깥 틀 · 허브와 판이 다르면 한 번 알린다.
import { clamp, bridgeCall, SAY_TOKENS, SAY_REFILL, MAIL_SLOTS, PRES_MAX, NAME_MAX, SAY_MAX, SEND_GAP } from './base.js';
import { BRIDGE, NET, S, SC, UI, store } from './state.js';
import { refarm, restage, sceneLabelOf, sceneStage, viewedStage } from './scenes.js';
import { onHidden } from './draw.js';
import { EMOTES } from './art/objects.js';
import { checkSeat } from './feats/sit.js';
import { dmCut, dmPeople, dmLinked, fitHub, isBlocked, knowPeople, onMail } from './feats/dm.js';
import { awayField, onPlayMail, playCut, playLinked } from './feats/play.js';
import { cleanText } from './rules/text.js';
import { validLook } from './rules/look.js';
import { FN } from './rules/farm.js';
import { HOUSE_MAX } from './rules/house.js';
import { readFarm, readHouse } from './rules/wide.js';
import { VILLAGE, FARM_STAGES, HOUSE_STAGES } from './rules/stages.js';
import { poseFields, poseIn } from './rules/pose.js';

// ---- 통로: 커뮤니티 화면(부모 문서)이 쥔 마을 방 위에 얹는다 ----------------------------
// 부모가 이 문서를 띄우기 전에 window.capaVillage 를 세운다. 보내는 것은 「내 상태 한 덩이」(presence), 받는 것은
// 「이웃마다 상태 한 덩이」(Peer). 이름 · 사람 열쇠(by) · 우편함 번호(sid)는 허브가 찍은 값만 쓴다.
// 장면 열쇠: 'v'(마을) · 'f:<사람 열쇠>'(농장) · 'h:<사람 열쇠>'(집)
const SC_MAX = 2 + 64;
// 몇 초마다 내 상태를 다 다시 보낸다 — 허브가 빈도로 버린 고침(장면 · 밭 · 집)이 그 칸이 다시 바뀔 때까지 이웃에게 어긋나 남지 않게.
// 바뀐 것 없는 다시 보냄은 허브가 이웃에게 퍼뜨리지 않는다
const PRES_REFRESH = 5000;
function numOr(v, d) { return Number.isFinite(v) ? v : d; }
const validSc = (sc) => typeof sc === 'string' && (sc === 'v' || (sc.length > 2 && sc.length <= SC_MAX && (sc[0] === 'f' || sc[0] === 'h') && sc[1] === ':'));
// 자리 · 자세의 칸을 거를 크기 — 보낸 사람이 선 곳은 남의 농장 · 집일 수 있어 그 단계를 모른다. 가장 넓은 단계로 본다
const BIG = { v: VILLAGE, f: FARM_STAGES[FARM_STAGES.length - 1], h: HOUSE_STAGES[HOUSE_STAGES.length - 1] };

// ---- 덧칸: 기능마다 presence 에 거는 칸 ------------------------------------------------
// addPres(칸 이름, { put, take, seen, land }) — 모듈이 읽히는 때나 입구가 부르는 시작 함수에서 한 번 건다
// put() 은 보낼 때마다 불린다 — 이미 지어 둔 값만 낸다. null 이나 빈 글이면 없는 칸: 이 문서가 보낸 적 있으면(NET.sent) null 을 실어 방에서 지우고, 없으면 칸째 안 싣는다
//   (아무도 새것을 안 가진 판의 바이트가 그대로다). 폴링은 잠깐 끊겼다 같은 세션으로 이어져 방에 옛 칸이 남아 있으므로 다시 이어져도 보낸 적을 잊지 않는다
// take(받은 값, 받은 presence) → 값 · null — 꼴(길이 · 글자)만 본다. 장면을 알아야 푸는 것은 글 그대로 두고 구경할 때 푼다
// seen(e, 값, 앞 값, 처음 봄) — 값이 바뀐 때(걷힌 때 포함 — null)와 그 사람을 처음 본 때만
// land: 1 은 그 농장의 땅을 바꾸는 칸 — 구경 중이면 한 묶음에 여러 칸이 바뀌어도 땅을 한 번만 다시 짓는다(seen 안에서 따로 부르지 않는다)
const PRES = [];
export function addPres(key, spec) { PRES.push({ key, ...spec }); }
// 넓힌 밭 · 집의 나머지 — 단계(fz · hz)와 나머지 칸 · 가구(fx · hx). 가장 넓은 단계를 가득 채운 글까지만 받는다
const stageIn = (list) => (z) => (Number.isInteger(z) && z > 0 && z < list.length ? z : null), textIn = (max) => (s) => (typeof s === 'string' ? s.slice(0, max) : null);
for (const [key, take] of [
  ['fz', stageIn(FARM_STAGES)], ['fx', textIn((BIG.f.field.w * BIG.f.field.h - FN) * 2)],
  ['hz', stageIn(HOUSE_STAGES)], ['hx', textIn(2 + 4 * BIG.h.max)],
]) addPres(key, { put: () => S.wideEnc[key] ?? null, take });
function sanitizePres(r) {
  if (!r || typeof r !== 'object' || r.v !== 1) return null;
  const sc = validSc(r.sc) ? r.sc : 'v';
  const dims = BIG[sc[0]];
  const o = {
    lk: validLook(r.lk) ? r.lk : '00000', sc,
    x: clamp(numOr(r.x, 0), 0, dims.w * 16), y: clamp(numOr(r.y, 0), 0, dims.h * 16),
    d: [0, 1, 2, 3].includes(r.d) ? r.d : 0, m: r.m ? 1 : 0,
    fa: typeof r.fa === 'string' ? r.fa.slice(0, FN * 2) : '', ho: typeof r.ho === 'string' ? r.ho.slice(0, 2 + 4 * HOUSE_MAX) : '',
  };
  // 말은 마지막 셋을 함께 싣는다 — 받는 쪽이 잠깐 멈춰 있어도 사이 말을 잃지 않게
  if (Array.isArray(r.sy)) o.sy = r.sy.slice(-3).map((s) => (s && typeof s === 'object' && Number.isFinite(s.i) ? { i: s.i, m: cleanText(s.m, SAY_MAX).trim(), t: numOr(s.t, 0) } : null)).filter((s) => s && s.m);
  if (r.em && typeof r.em === 'object' && Number.isFinite(r.em.i) && EMOTES.some((e) => e.k === r.em.k)) o.em = { i: r.em.i, k: r.em.k };
  if (r.ac && typeof r.ac === 'object' && Number.isFinite(r.ac.i) && Number.isInteger(r.ac.k) && r.ac.k >= 0 && r.ac.k < 6) o.ac = { i: r.ac.i, k: r.ac.k };
  // 자세 — po · se 를 모르는 옛 판 presence 는 서 있음. se 가 그 장면 자리 표의 칸인지는 그릴 때 본다
  const pz = poseIn(r, dims.w, dims.h); if (pz.po) o.po = pz.po; if (pz.se) o.se = pz.se;
  for (const { key, take } of PRES) if (r[key] != null) { const v = take(r[key], r); if (v != null) o[key] = v; }
  return o;
}
// 허브가 재는 바이트보다 작게 잡지 않는다 — ASCII 밖 글자는 모두 \uXXXX(6바이트)로 친다
function presBytes(p) { try { return JSON.stringify(p).replace(/[^\x20-\x7e]/g, '______').length; } catch { return PRES_MAX + 1; } }
function myPresence() {
  const p = { v: 1, sid: S.sidNum, lk: S.save.look, sc: S.sceneKey, x: Math.round(S.me.x), y: Math.round(S.me.y), d: S.me.dir, m: S.me.moving ? 1 : 0, fa: S.farmEnc, ho: S.houseEnc };
  // 말은 1분까지만 싣는다 — presence 는 모두에게 보이니까. null 이면 방에서 지운다
  const says = S.says.filter((s) => Date.now() - s.t < 60000);
  p.sy = says.length ? says : null; if (S.emo) p.em = S.emo; if (S.ac) p.ac = S.ac;
  // 자세 — 서 있으면 po · se 가 null 이라 방에서 지운다(서 있으면 칸 없음)
  Object.assign(p, poseFields(S.me.po, S.me.seat), awayField());
  for (const { key, put } of PRES) { const v = put(); if (v != null && v !== '') p[key] = v; else if (NET.sent.has(key)) p[key] = null; }
  // 한도를 넘으면 오래된 말부터 덜어 낸다(허브는 넘는 고침을 말없이 버린다)
  while (p.sy && presBytes(p) > PRES_MAX) { p.sy = p.sy.length > 1 ? p.sy.slice(1) : null; }
  return p;
}
// 바뀐 칸만 보낸다. 허브가 버린 고침은 알 길이 없으니 한도 안에서만 보내고, 몇 초마다 다 다시 보낸다 — 간격은 force 여도 지킨다
export function netTick() {
  if (!BRIDGE || !NET.connected || !S.save) return;
  const t = performance.now(); if (t - NET.lastSendT < SEND_GAP) return;
  const p = myPresence(); if (presBytes(p) > PRES_MAX) return;
  if (t - NET.fullT >= PRES_REFRESH) { NET.last = {}; NET.fullT = t; }
  const patch = {}; let n = 0;
  for (const k in p) { const v = JSON.stringify(p[k]); if (NET.last[k] !== v) { patch[k] = p[k]; NET.last[k] = v; n++; } }
  if (!n) return;
  NET.lastSendT = t; for (const { key } of PRES) if (patch[key] != null) NET.sent.add(key);
  bridgeCall(() => BRIDGE.room.presence(patch));
}
// 들은 말 열쇠 — 보낸 게임이 지은 번호 · 시각 · 글(허브는 고치지 않는다). 사람 열쇠(by)는 서버가 다시 뜨면 바뀌므로 쓰지 않는다
const heardKey = (s) => s.i + '|' + s.t + '|' + s.m;
// 구경하던 집 · 농장 주인은 사람 열쇠로만 안다. 서버가 다시 떠 열쇠가 모두 바뀌었을 때만 — 내 열쇠가 그가 떠날 때의 것(S.sid — 이어진 뒤에야 새로 읽는다)과
// 다르면 — 곧 같은 아이디로 온 사람에게 장면 주인을 옮긴다. 같은 서버에서 그 아이디로 온 사람은 놓은 아이디를 이어 가진 남이다.
// 15초는 떠난 것을 안 때(끊긴 사이 떠났으면 다시 이어진 때)부터 센다 — 서버가 오래 내려갔다 떠도 구경을 잇고, 그동안은 마을로 돌려보내지 않는다.
// 보이는 것은 누구나 구경하는 농장 · 집뿐이라, 둘만의 말인 1:1 대화(rules/dm.js 의 seeTalks — 끊긴 때부터)보다 넉넉히 잇는다
const OWNER_BACK_MS = 15000;
function followOwner(e) {
  const gone = NET.ownerLeft;
  if (!gone || gone.key !== S.owner || e.key === S.owner || !e.name || e.name !== gone.name) return;
  const me = bridgeCall(() => BRIDGE.me(), null); if (!me || typeof me.by !== 'string' || me.by === gone.hub) return;
  if (performance.now() - gone.at > OWNER_BACK_MS) { NET.ownerLeft = null; return; }
  NET.ownerLeft = null; S.owner = e.key; S.sceneKey = S.sceneKey[0] + ':' + e.key; S.ownerGone = 0; S.peopleDirty = true; UI.where();
}
// 서버가 다시 떠 구경하던 주인을 아직 기다리나 — 느린 돌림(draw.js)이 이때는 마을로 돌려보내지 않는다. 같은 서버에서 떠난 주인은 기다리지 않는다
export const ownerDue = () => { const g = NET.ownerLeft; return !!g && g.key === S.owner && g.hub !== S.sid && performance.now() - g.at <= OWNER_BACK_MS; };
function onPeers(ch) {
  if (!ch || typeof ch !== 'object') return;
  for (const p of Array.isArray(ch.left) ? ch.left : []) {
    if (!p || typeof p.peer !== 'string') continue;
    const gone = NET.peers.get(p.peer);
    if (gone && S.owner && S.owner !== S.sid && gone.key === S.owner && gone.name) NET.ownerLeft = { key: gone.key, name: gone.name, at: performance.now(), hub: S.sid };
    NET.peers.delete(p.peer);
  }
  const seen = [...(Array.isArray(ch.joined) ? ch.joined : []), ...(Array.isArray(ch.updated) ? ch.updated : [])];
  knowPeople(seen);
  for (const p of seen) {
    if (!p || typeof p !== 'object' || typeof p.peer !== 'string' || p.peer === NET.myPeer || p.isMe) continue;
    let e = NET.peers.get(p.peer);
    if (!e) { e = { peer: p.peer, rx: 0, ry: 0, p: null, farm: null, house: null, emo: null, mail: 0, bubble: null, act: null, cp: [], tok: SAY_TOKENS, tokT: performance.now() }; NET.peers.set(p.peer, e); }
    e.by = typeof p.by === 'string' && p.by ? p.by : null; e.key = e.by || 'peer:' + p.peer;
    e.name = cleanText(p.name, NAME_MAX).trim();
    // 허브가 찍은 그 사람 화면의 기능 이름표 — 옛 판 손님에게는 없다
    e.cp = Array.isArray(p.cp) ? p.cp.filter((c) => typeof c === 'string') : [];
    e.sid = Number.isInteger(p.sid) && p.sid >= 0 && p.sid < MAIL_SLOTS ? p.sid : -1;
    followOwner(e);
    const pr = sanitizePres(p.presence);
    if (!pr) { e.p = null; continue; }
    const prev = e.p; e.p = pr;
    // 장소 판은 주인 이름을 상태가 있는 이웃에서 찾는다 — 구경하는 곳의 주인이 (다시) 보이기 시작하면 이름을 되찾는다
    if (!prev && e.key === S.owner) UI.where();
    if (!prev || prev.sc !== pr.sc || Math.hypot(prev.x - pr.x, prev.y - pr.y) > 96) { e.rx = pr.x; e.ry = pr.y; }
    if (pr.sy) for (const s of pr.sy) {
      // 같은 말은 한 번만 — 다시 붙어 새 peer 로 와도 · 서버가 다시 떠 by 가 바뀌어도 다시 보이지 않는다. 기억은 받는 쪽 시계로 2분
      const k = heardKey(s); if (NET.heard.has(k)) continue; NET.heard.set(k, Date.now());
      // 처음 보는 사람의 지난 말은 15초 안 것만
      if (!prev && Math.abs(Date.now() - s.t) >= 15000) continue;
      // 한 사람 말은 0.7초에 한 줄, 몰아서 셋까지만 보인다(넘친 것은 건너뜀)
      const now = performance.now(); e.tok = Math.min(SAY_TOKENS, e.tok + (now - e.tokT) / SAY_REFILL); e.tokT = now;
      if (e.tok >= 1) { e.tok -= 1; heardSay(e, s.m); }
    }
    if (pr.em && prev && (!prev.em || prev.em.i !== pr.em.i)) e.emo = { k: pr.em.k, until: performance.now() + 2600 };
    if (pr.ac && prev && (!prev.ac || prev.ac.i !== pr.ac.i)) e.act = { k: pr.ac.k, until: performance.now() + 260 };
    const moved = (...keys) => !prev || keys.some((k) => pr[k] !== prev[k]), homeNew = moved('ho', 'hz', 'hx');
    if (moved('fa', 'fz', 'fx')) e.farm = readFarm(pr);
    if (homeNew) e.house = readHouse(pr);
    let landNew = false;
    for (const { key, seen: tell, land } of PRES) {
      const now = pr[key] ?? null, was = prev ? prev[key] ?? null : null; if (prev && JSON.stringify(now) === JSON.stringify(was)) continue;
      if (land) landNew = true; if (tell) tell(e, now, was, !prev);
    }
    // 구경 중인 곳이 바뀌면 부딪힘도 다시 — 가구가 내 위에 놓이거나 땅이 달라지면 비켜 선다. 넓혔으면 그 단계의 장면으로 갈아 낀다
    if (S.owner === e.key) { if ((S.scene === SC.h && homeNew) || viewedStage() !== sceneStage(S.scene)) restage(); else if (landNew) refarm(); }
  }
  checkSeat(); dmPeople();
  UI.people();
}
// 들은 말은 2분 뒤 잊되, 남아 있는 이웃의 지금 상태가 아직 그 말을 싣고 있으면 잊지 않는다
// (손을 놓은 이웃의 지난 말이 오래 숨었다 돌아온 뒤 다시 보이지 않게)
export function forgetHeard() {
  const now = Date.now(), carried = new Set();
  for (const e of NET.peers.values()) if (e.p && e.p.sy) for (const s of e.p.sy) carried.add(heardKey(s));
  for (const [k, t] of NET.heard) if (now - t > 120000 && !carried.has(k)) NET.heard.delete(k);
}
// 나: 사람 열쇠(by) · 아이디 · 우편함 번호는 다시 붙을 때마다 다시 읽는다(허브가 다시 뜨면 바뀔 수 있다)
export function syncMe() {
  const m = bridgeCall(() => BRIDGE.me(), null); if (!m || typeof m !== 'object') return;
  if (typeof m.peer === 'string') NET.myPeer = m.peer;
  S.name = cleanText(m.name, NAME_MAX).trim() || S.name;
  S.sidNum = Number.isInteger(m.sid) && m.sid >= 0 && m.sid < MAIL_SLOTS ? m.sid : -1;
  const key = typeof m.by === 'string' && m.by && m.by.length <= SC_MAX - 2 ? m.by : S.sid;
  if (key !== S.sid) {
    const old = S.sid; S.sid = key;
    if (S.owner === old) { S.owner = key; S.sceneKey = S.sceneKey[0] + ':' + key; }
  }
  if (S.saveKey && m.saveKey !== S.saveKey) { S.saveKey = null; S.srv = null; store.ok = false; UI.sys('다른 사람으로 바뀌었어요 — 커뮤니티 화면을 다시 열어 주세요.'); }
  S.peopleDirty = true; if (S.scene) UI.where();
}
// 기능 이름표 — 이어질 때마다 다리에서 다시 읽는다(되돌림 · 올림 사이에 허브 판이 바뀔 수 있다). features 를 모르는 바깥 틀이면 아는 기능 없음 —
// 그 바깥 틀은 허브에 이름표를 내지 않아 이웃의 새 칸(자세 등)이 오지 않는다. 바깥 틀이 이 게임보다 옛 판인지는 다리에 한 사람에게 보내기(room.send)가
// 있는지로 본다 — 탭을 연 뒤 배포되면 커뮤니티 탭만 다시 열어도 게임은 새 판, 바깥 틀은 옛 판이다
const NO_FEAT = { delta: false, dm: false, play: false, build: null };
const OTHER_BUILD = '판이 바뀌었어요 — 브라우저를 새로 고쳐 주세요';
function readFeatures() {
  const f = typeof BRIDGE.features === 'function' ? bridgeCall(() => BRIDGE.features(), null) : null, oldFrame = typeof BRIDGE.features !== 'function' || typeof BRIDGE.room.send !== 'function';
  NET.feat = f && typeof f === 'object' ? { delta: f.delta === true, dm: f.dm === true, play: f.play === true, build: typeof f.build === 'string' && f.build ? f.build : null } : NO_FEAT;
  // 판 알림 — 결과물 게임인데 바깥 틀이 옛 판이거나 허브가 아는 게임 파일 이름이 이 게임 파일과 다르면 한 번만. 이름만 견주므로 올린 판 · 되돌린
  // 판을 가리지 않는 글이다(자동 새로 고침은 없다 — 다른 화면에서 고치던 것을 잃지 않게)
  if (!NET.newTold && NET.build && (oldFrame || (NET.feat.build && NET.feat.build !== NET.build))) { NET.newTold = true; UI.sys(OTHER_BUILD); UI.toast(OTHER_BUILD); }
}
function onConnection(v) {
  NET.connected = !!v;
  // 다시 붙으면 다 보낸다 — 끊긴 동안 방이 내 상태를 잊었다. 앉아 있던 자리에 그사이 누가 앉았으면 일어선 상태로 보낸다(통로는 사람들을 먼저 준다)
  if (NET.connected) { syncMe(); readFeatures(); NET.last = {}; NET.lastSendT = -1e9; NET.fullT = performance.now(); checkSeat(true); netTick(); dmLinked(); playLinked(); } else { dmCut(); playCut(); }
  UI.net();
}
export function netInit() {
  // 막은 목록 · 받지 않기를 먼저 건넨다 — 이 뒤의 들어가기(join)부터 실린다. 1:1 · 놀이로 온 말은 사람들을 받은 뒤에
  // 듣는다 — 다리가 담아 둔 말은 처음 듣는 쪽에만 가므로 듣기는 하나다
  const r = BRIDGE.room, heard = (items) => { onMail(items); onPlayMail(items); }; fitHub();
  for (const off of [bridgeCall(() => r.onConnection(onConnection), null), bridgeCall(() => r.onPeers(onPeers), null), bridgeCall(() => r.onMessage(heard), null), bridgeCall(() => BRIDGE.onHidden(onHidden), null)]) if (typeof off === 'function') NET.unsub.push(off);
}
export function netClose() { for (const off of NET.unsub.splice(0)) bridgeCall(off); }
export const nameOf = (e) => e.name || '이웃';
export const myName = () => S.name || '나';
// 막은 사람의 말은 말풍선 · 대화창 · 게시판 어디에도 보이지 않는다
function heardSay(e, m) {
  if (isBlocked(e)) return;
  e.bubble = { m, until: performance.now() + Math.min(9000, 3500 + m.length * 120) };
  const where = e.p && e.p.sc !== S.sceneKey ? sceneLabelOf(e.p.sc) : '';
  UI.log(nameOf(e), m, where, true, e.by);
}
// 새 말은 허브와 같은 통(셋, 0.7초마다 하나) — 넘치면 보내지 않는다(허브가 버린 말이 내 화면에만 남지 않게)
export function say(m) {
  // 끊긴 동안 친 말은 보내지 않는다 — 내 화면에만 남고 다시 이어진 뒤 이웃에게 닿지 않을 수 있다(글은 칸에 둔다)
  if (!NET.connected) { UI.toast('연결이 끊겨 말을 보내지 못했어요 — 다시 이어지면 말해요'); return false; }
  const t = performance.now();
  S.sayTok = Math.min(SAY_TOKENS, S.sayTok + (t - S.sayTokT) / SAY_REFILL); S.sayTokT = t;
  if (S.sayTok < 1) { UI.toast('말이 너무 빨라요 — 잠깐 뒤에 말해요'); return false; }
  S.sayTok -= 1;
  S.me.bubble = { m, until: t + Math.min(9000, 3500 + m.length * 120) };
  S.says = [...S.says, { i: ++S.sayId, m, t: Date.now() }].slice(-3);
  UI.log(myName(), m); netTick();
  return true;
}
export function emote(k) { S.me.emo = { k, until: performance.now() + 2600 }; S.emo = { i: ++S.emoId, k }; netTick(); }
