// Purpose: 텃밭마을 「내 모습」 창 — 모습 다섯 가지를 골라 걷는 미리보기로 보고 저장해 이웃에게 보낸다.
import { PAL } from '../palette.js';
import { S, UI } from '../state.js';
import { markDirty } from '../draw.js';
import { netTick, myName } from '../net.js';
import { el, btn } from '../ui.js';
import { charSprite } from '../art/people.js';
import { SKIN, HAIRS, HAIRC, SHIRT, PANTS, PERSON, randomLook } from '../rules/look.js';

UI.avatar = () => UI.open('내 모습', (card) => {
  const look = S.save.look.split('').map(Number); let dir = 0, fr = 0;
  const wrap = el('div', 'av'); const pv = document.createElement('canvas'); pv.width = 30; pv.height = 45; const px = pv.getContext('2d'); px.imageSmoothingEnabled = false;
  const right = el('div'); wrap.append(pv, right); card.append(wrap);
  const drawPv = () => { px.clearRect(0, 0, 30, 45); px.fillStyle = PAL.blackA13; px.beginPath(); px.ellipse(15, 37, 6, 2, 0, 0, Math.PI * 2); px.fill(); px.drawImage(charSprite(look.join(''), dir, fr), 15 - PERSON.ox, 36 - PERSON.oy); };
  const id = el('p', 'field'); id.append(el('span', null, '아이디 '), el('b', null, myName())); right.append(id);
  const rows = [['피부', SKIN.map((c) => ({ c }))], ['머리 모양', HAIRS.map((n) => ({ n }))], ['머리 색', HAIRC.map((c) => ({ c }))], ['윗옷', SHIRT.map((c) => ({ c }))], ['바지', PANTS.map((c) => ({ c }))]];
  const pickers = [];
  rows.forEach(([name, opts], ri2) => {
    right.append(el('h3', null, name)); const box = el('div', 'pick'); right.append(box);
    const paint = () => { box.textContent = ''; opts.forEach((o, i) => { const b = el('button', look[ri2] === i ? 'on' : '', o.n ? o.n[0] : ''); b.type = 'button'; b.title = o.n || name + ' ' + (i + 1); b.setAttribute('aria-label', b.title); b.setAttribute('aria-pressed', String(look[ri2] === i)); b.style.background = o.c || PAL.slot; b.onclick = () => { look[ri2] = i; paint(); drawPv(); }; box.append(b); }); };
    pickers.push(paint); paint();
  });
  const DIRS = [0, 3, 1, 2];
  const row = el('div', 'row'); row.style.marginTop = '14px';
  row.append(btn('돌려 보기', 'ghost', () => { dir = DIRS[(DIRS.indexOf(dir) + 1) % 4]; drawPv(); }),
    btn('아무렇게나', 'ghost', () => { randomLook().split('').forEach((v, i) => (look[i] = +v)); pickers.forEach((d) => d()); drawPv(); }),
    btn('이대로 하기', 'on', () => { S.save.look = look.join(''); markDirty(); S.peopleDirty = true; netTick(); UI.close(); UI.toast('모습을 바꿨어요'); }));
  card.append(row);
  drawPv(); let n = 0; const iv = setInterval(() => { if (!UI.modalOpen() || !pv.isConnected) return clearInterval(iv); fr = [1, 0, 2, 0][n++ % 4]; drawPv(); }, 180);
});
