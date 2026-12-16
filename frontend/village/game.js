// Purpose: 텃밭마을 게임 문서의 입구 — 꼴 변수 · 캔버스 · 부모 다리 · 자기 파일 이름을 맨 위에서 잡아 넘기고 게임을 세운다(부팅).
import { CSS_VARS } from './palette.js';
import { $, bridgeCall, holdClock } from './base.js';
import { holdStage, NET, S, SC, UI, store } from './state.js';
import { buildVillage, buildFarm, buildHouse, enter, refreshMail } from './scenes.js';
import { resize, loadSave, watchSave, checkDay, startLoops } from './draw.js';
import { syncMe, netInit } from './net.js';
import { el } from './ui.js';
import { bindInput } from './input.js';
import { buildArt } from './art/objects.js';
import { buildPeople } from './art/people.js';
import { encFarm } from './rules/farm.js';
import { encHouse } from './rules/house.js';
import { decoFarmInit } from './feats/deco_farm.js';
import { petInit } from './feats/pet.js';
import { ranchInit } from './feats/ranch.js';
import { stampWait } from './feats/stamp.js';
import { SAVE_PREFIX, SAVE_KEY_RE } from './rules/save.js';
import { VILLAGE } from './rules/stages.js';

// 모듈로 읽혀 엄격 모드다. 남이 보낸 글은 캔버스 fillText · textContent 로만 그린다(innerHTML 에 바깥 값을 넣지 않는다).
// 꼴 변수(색)를 문서 뿌리에 단다 — 꼴 파일에는 색 글자가 없다
for (const [k, v] of Object.entries(CSS_VARS)) document.documentElement.style.setProperty('--' + k, v);
const BRIDGE = (() => { try { const p = window.parent; return p && p !== window && p.capaVillage ? p.capaVillage : null; } catch { return null; } })();
// 이 게임 파일 이름 — 결과물의 입구 덩이(/assets/<지문 이름>.js)일 때만. 개발 서버의 원본 모듈(/village/game.js)은 null 이라 새 판 알림을 보지 않는다
const BUILD = (() => { try { const p = new URL(import.meta.url).pathname.split('/'); return p.length > 2 && p[p.length - 2] === 'assets' ? p[p.length - 1] : null; } catch { return null; } })();
const cv = $('#cv'); const ctx = cv.getContext('2d');
const LC = document.createElement('canvas'); const lx = LC.getContext('2d');
holdStage(cv, ctx, LC, lx, BRIDGE);

// 부모(커뮤니티 화면) 없이 열면 게임을 세우지 않는다
function showOutside() {
  document.body.textContent = '';
  document.body.append(el('p', 'outside', '커뮤니티 화면에서 열어 주세요'));
}
function boot() {
  if (!BRIDGE || !BRIDGE.room) { showOutside(); return; }
  buildArt(); buildPeople(); SC.v = buildVillage(); SC.f = buildFarm(); SC.h = buildHouse();
  syncMe();
  const me = bridgeCall(() => BRIDGE.me(), null);
  S.saveKey = me && typeof me.saveKey === 'string' && SAVE_KEY_RE.test(me.saveKey) ? me.saveKey : null;
  if (!S.saveKey) store.ok = false;
  try { localStorage.setItem(SAVE_PREFIX + 'probe', '1'); localStorage.removeItem(SAVE_PREFIX + 'probe'); } catch { store.ok = false; }
  if (typeof BRIDGE.store === 'function') S.srv = bridgeCall(() => BRIDGE.store(), null) || null;
  // 판을 다시 맞출 때부터 서버의 오늘로 — PC 시계가 늦은 사람의 오늘 도장이 어제로 잘리지 않게
  holdClock(() => (typeof BRIDGE.now === 'function' ? BRIDGE.now() : null));
  const fresh = loadSave();
  S.farmEnc = encFarm(S.save.farm.t); S.houseEnc = encHouse(S.save.house);
  UI.init();
  // 우리가 선 칸에는 꾸밈이 못 서므로 목장이 농장 꾸미기보다 먼저다
  ranchInit(); decoFarmInit(); petInit();
  bindInput(); refreshMail();
  S.scene = SC.v; resize();
  enter('v', ...VILLAGE.start, true);
  checkDay();
  if (fresh) stampWait(7000); // 처음 온 사람에게는 조작 알림 둘이 지나간 뒤
  startLoops();
  NET.build = BUILD;
  netInit();
  watchSave();
  if (!store.ok && !S.srv) UI.sys('이 브라우저에서는 저장이 안 돼요 — 화면을 닫으면 처음부터 다시 시작해요.');
  if (fresh) {
    UI.sys('마을 광장에 왔어요.');
    setTimeout(() => UI.toast('방향키(WASD)로 걷고, 땅을 누르면 걸어가요'), 900);
    setTimeout(() => UI.toast('동쪽 길로 가면 내 농장 · Enter로 말하기'), 4200);
  }
  cv.focus({ preventScroll: true });
}
boot();
