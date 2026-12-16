// Purpose: 텃밭마을 게임이 함께 고쳐 쓰는 상태 물건(S · NET · V · SC · UI · ART · 저장소)과 입구가 잡은 캔버스 · 부모 다리를 둔다.
import { SAY_TOKENS } from './base.js';

// 입구(game.js)가 맨 위에서 잡은 캔버스 · 빛 캔버스 · 부모 다리. 다른 모듈은 이 이름을 그대로 읽는다(내보낸 let 은 산 묶임이라 단 뒤 값이 보인다)
export let cv = null, ctx = null, LC = null, lx = null, BRIDGE = null;
export function holdStage(canvas, context, light, lightContext, bridge) { cv = canvas; ctx = context; LC = light; lx = lightContext; BRIDGE = bridge; }

export const ART = { ch: new Map(), crop: [], fence: new Map(), furn: new Map(), mail: new Map(), icon: {}, emo: {}, ground: new Map() };
// sent: 이 문서가 보낸 적 있는 덧칸 이름(net.js addPres) · build: 이 게임 파일 이름(입구가 단다) · feat: 다리가 준 기능 이름표(이어질 때마다 새로) · newTold: 새 판 알림을 띄웠나
export const NET = { connected: false, myPeer: null, peers: new Map(), last: {}, lastSendT: -1e9, fullT: -1e9, heard: new Map(), unsub: [], sent: new Set(), ownerLeft: null, build: null, feat: null, newTold: false };

// 보이는 농장의 덧땅 — 장면 위에 목장 · 꾸밈이 더 막는 칸(solid) · 장면 물건이 걷힌 칸(free) · 장면 울타리와 이어 그릴 우리 울타리 칸(fence [x, y]) · 앉는 자리(seats) · 선
// 우리(open). 칸 번호는 y × 장면 폭 + x. 농장에 들 때와 땅이 바뀔 때마다 새로 짓는다(scenes.js overlay)
export const bareOver = () => ({ solid: new Set(), free: new Set(), fence: [], seats: [], open: { hen: 0, big: 0 } });

// ---- 판 상태 ---------------------------------------------------------------
// sid: 내 사람 열쇠(허브의 by — 장면 열쇠 'f:<sid>' · 'h:<sid>' 에 쓴다), sidNum: 우편함 번호(0 ~ 15, 없으면 -1)
export const S = {
  sid: 'me', sidNum: -1, name: '', saveKey: null, save: null,
  // 보낼 밭 · 집 글(draw.js encSave) — farmEnc · houseEnc 는 앞 판도 아는 몫(fa · ho), 넓힌 몫의 칸(fz · fx · hz · hx)은 있을 때만 wideEnc 에
  scene: null, owner: null, sceneKey: '', farmEnc: '', houseEnc: '', wideEnc: {},
  // po: 자세(0 섬 · 1 바닥 · 2 자리 — rules/pose.js 의 PO), seat: 앉은 자리(po 2 일 때만)
  me: { x: 0, y: 0, dir: 0, moving: false, anim: 0, path: null, pending: null, stuck: 0, act: null, emo: null, bubble: null, po: 0, seat: null },
  // 말 번호는 다시 열어도 앞 번호보다 크게(받는 쪽이 사람 · 번호로 겹친 말을 거른다)
  tool: 0, says: [], sayId: Date.now(), sayTok: SAY_TOKENS, sayTokT: 0, emo: null, emoId: 0, ac: null, acId: 0,
  // pan: 꾸미는 동안 화면을 민 만큼(세상 점)
  deco: { on: false, hold: null, pan: [0, 0] }, hover: null, fx: [], floats: [], cool: 0, dirty: false,
  mail: [], mailSolid: new Set(), houseSolid: new Set(), farmOver: bareOver(), lastHerd: null, drawn: 0, hidden: false, raf: 0, slowT: 0, actT: -1e9,
};
export const TOOLS = [{ k: 'hand', n: '손' }, { k: 'hoe', n: '괭이' }, { k: 'can', n: '물뿌리개' }, { k: 'seed0', n: '무 씨앗', seed: 0 }, { k: 'seed1', n: '딸기 씨앗', seed: 1 }, { k: 'seed2', n: '해바라기 씨앗', seed: 2 }];
export const SC = {};
export const V = { S: 3, cw: 1, ch: 1, dpr: 1, camX: 0, camY: 0, vw: 1, vh: 1, insL: 0, insB: 0 };
export const UI = {};
export const store = {
  ok: true,
  get(k) { try { return localStorage.getItem(k); } catch { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch { store.ok = false; /* 저장 못 해도 판은 돈다 */ } },
};
S.talk = []; S.peopleDirty = true; S.peopleSig = ''; S.saveGen = 0; S.saveBig = false;
// srv: 다리의 서버 저장(입구가 한 번 읽는다 — 없으면 이 브라우저에 저장) · hand: 바뀐 것에 사람이 손댄 것이 있나(날 넘김만이면 거짓)
S.srv = null; S.hand = false;
