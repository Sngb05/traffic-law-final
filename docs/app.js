'use strict';
/* 교통규범이해 기말 노트 · 빈칸 · 문제 · 진도 (의존성 없는 단일 스크립트) */

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => Array.from(el.querySelectorAll(s));
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const shuffle = (a) => { a = a.slice(); for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
const pct = (a, b) => (b ? Math.round((a / b) * 100) : 0);

const ICON = {
  notes: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5z"/><path d="M4 20.5A2.5 2.5 0 0 0 6.5 23H20v-5"/><path d="M9 8h7M9 12h5"/></svg>',
  blank: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="7" width="18" height="10" rx="2" stroke-dasharray="3 2.5"/><path d="M8 12h8"/></svg>',
  quiz: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.7.3-1 .9-1 1.7"/><path d="M12 17h.01"/></svg>',
  progress: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/></svg>',
  check: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>',
};
const TABS = [
  { id: 'notes', label: '노트', href: '#/notes' },
  { id: 'blank', label: '빈칸', href: '#/blank' },
  { id: 'quiz', label: '문제', href: '#/quiz' },
  { id: 'progress', label: '진도', href: '#/progress' },
];
const SRC_LABEL = { all: '전체', hand: '손필기', q: '토론 질문', emph: '강조', core: '핵심', title: '조문 제목' };
const UNIT_IDS = ['def', 'a3', 'a43', 'tc'];

/* ---------------- 저장소 ---------------- */
const KEY = 'tl-final-v1';
function defaultState() {
  return {
    v: 1, studied: {}, blank: {}, mcq: {}, essay: {}, draft: {},
    ui: { unit: 'def', theme: 'auto', bmode: 'emph', bunits: UNIT_IDS.slice(), bcount: 20, shuffle: true, qtab: 'mcq', qunits: UNIT_IDS.slice(), qsrc: 'all', qcount: 10 },
  };
}
function loadState() {
  const d = defaultState();
  try {
    const s = JSON.parse(localStorage.getItem(KEY) || '{}');
    return { ...d, ...s, ui: { ...d.ui, ...(s.ui || {}) } };
  } catch (e) { return d; }
}
let ST = loadState();
function save() { try { localStorage.setItem(KEY, JSON.stringify(ST)); } catch (e) { /* 저장 불가 환경 */ } }

/* ---------------- 데이터 ---------------- */
const D = { notes: null, cards: [], qs: { mcq: [], essay: [], pairs: [] }, sec: {}, unit: {}, secText: {} };
/* ---------------- 잠금(암호화) ---------------- */
const LOCK = { mode: 'plain', aes: null, mac: null, info: null };
const KEYSTORE = 'tl-final-key';
const u8 = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
const b64 = (a) => btoa(String.fromCharCode(...a));
async function importKeys(bits) {
  LOCK.aes = await crypto.subtle.importKey('raw', bits.slice(0, 32), { name: 'AES-CBC' }, false, ['decrypt']);
  LOCK.mac = await crypto.subtle.importKey('raw', bits.slice(32, 64), { name: 'HMAC', hash: 'SHA-256' }, false, ['verify']);
  return crypto.subtle.verify('HMAC', LOCK.mac, u8(LOCK.info.check), new TextEncoder().encode('tl-final-check'));
}
async function deriveBits(pw) {
  const base = await crypto.subtle.importKey('raw', new TextEncoder().encode(pw), 'PBKDF2', false, ['deriveBits']);
  return new Uint8Array(await crypto.subtle.deriveBits({ name: 'PBKDF2', hash: 'SHA-256', salt: u8(LOCK.info.salt), iterations: LOCK.info.iter }, base, 512));
}
async function decryptBuf(buf) {
  const a = new Uint8Array(buf);
  const body = a.slice(0, a.length - 32), tag = a.slice(a.length - 32);
  if (!(await crypto.subtle.verify('HMAC', LOCK.mac, tag, body))) throw new Error('잘못된 키');
  return crypto.subtle.decrypt({ name: 'AES-CBC', iv: body.slice(0, 16) }, LOCK.aes, body.slice(16));
}
async function fetchBin(path) {
  const r = await fetch(path, { cache: 'no-cache' });
  if (!r.ok) throw new Error(path);
  return decryptBuf(await r.arrayBuffer());
}
async function getJSON(n) {
  if (LOCK.mode === 'enc') return JSON.parse(new TextDecoder().decode(await fetchBin(`data/${n}.bin`)));
  const r = await fetch(`data/${n}.json`, { cache: 'no-cache' });
  if (!r.ok) throw new Error(n);
  return r.json();
}
const IMG_CACHE = new Map();
function imgSrc(name) {
  if (LOCK.mode !== 'enc') return Promise.resolve(`img/${name}`);
  if (!IMG_CACHE.has(name)) {
    IMG_CACHE.set(name, fetchBin(`img/${name.replace(/\.jpg$/, '.bin')}`).then((buf) => URL.createObjectURL(new Blob([buf], { type: 'image/jpeg' }))));
  }
  return IMG_CACHE.get(name);
}
const imgObserver = 'IntersectionObserver' in window ? new IntersectionObserver((es) => {
  for (const e of es) if (e.isIntersecting) { imgObserver.unobserve(e.target); loadImgEl(e.target); }
}, { rootMargin: '600px 0px' }) : null;
function loadImgEl(el) { imgSrc(el.dataset.src).then((u) => { el.src = u; }).catch(() => { el.alt = '이미지를 불러오지 못했어요'; }); }
function hydrateImgs(root) { $$('img[data-src]', root).forEach((el) => (imgObserver ? imgObserver.observe(el) : loadImgEl(el))); }

async function unlock() {
  let info = null;
  try { const r = await fetch('data/lock.json', { cache: 'no-cache' }); if (r.ok) info = await r.json(); } catch (e) { /* 평문 모드 */ }
  if (!info) return;
  LOCK.mode = 'enc'; LOCK.info = info;
  try {
    const saved = localStorage.getItem(KEYSTORE);
    if (saved && (await importKeys(u8(saved)))) return;
  } catch (e) { /* 저장된 키 없음 */ }
  await new Promise((resolve) => {
    $('#tabbar').hidden = true; $('.side').hidden = true; document.body.classList.add('locked');
    $('#main').innerHTML = `
      <div class="lock card">
        <div class="brand-mark" aria-hidden="true">§</div>
        <h1>교통규범 기말노트</h1>
        <p class="muted small">교수님 자료(외부 유출금지)를 담고 있어서 잠가 뒀어요. 기기마다 처음 한 번만 입력하면 돼요.</p>
        <form id="lockForm">
          <input class="search" id="pw" type="password" autocomplete="current-password" placeholder="비밀번호" autofocus>
          <button class="btn block" type="submit" id="pwBtn" style="margin-top:10px">열기</button>
          <p class="small" id="pwMsg" style="min-height:1.4em;margin:8px 0 0"></p>
        </form>
      </div>`;
    $('#lockForm').onsubmit = async (e) => {
      e.preventDefault();
      const pw = $('#pw').value.trim(); if (!pw) return;
      $('#pwBtn').disabled = true; $('#pwMsg').textContent = '확인 중…'; $('#pwMsg').style.color = '';
      try {
        const bits = await deriveBits(pw);
        if (await importKeys(bits)) {
          try { localStorage.setItem(KEYSTORE, b64(bits)); } catch (err) { /* 저장 불가 */ }
          $('#tabbar').hidden = false; $('.side').hidden = false; document.body.classList.remove('locked');
          $('#main').innerHTML = '<div class="loading">불러오는 중…</div>';
          resolve();
          return;
        }
        $('#pwMsg').textContent = '비밀번호가 달라요.';
      } catch (err) { $('#pwMsg').textContent = '이 브라우저에서는 열 수 없어요 (https 필요).'; }
      $('#pwMsg').style.color = 'var(--ng)'; $('#pwBtn').disabled = false;
    };
  });
}

async function loadData() {
  const get = getJSON;
  const [notes, cards, qs] = await Promise.all([get('notes'), get('cards'), get('questions').catch(() => ({ mcq: [], essay: [], pairs: [] }))]);
  D.notes = notes; D.cards = cards; D.qs = qs;
  D.essayById = Object.fromEntries((qs.essay || []).map((e) => [e.id, e]));
  for (const u of notes.units) {
    D.unit[u.id] = u;
    for (const s of u.sections) {
      s.u = u.id;
      D.sec[s.id] = s;
      D.secText[s.id] = (s.no + ' ' + s.title + ' ' + s.blocks.map((b) => (b.r ? runsText(b.r) : b.t || b.txt || (b.em || []).join(' '))).join(' ')).replace(/\s+/g, '');
    }
  }
}
const runsText = (runs) => runs.map((r) => r[0]).join('');

/* ---------------- 공통 렌더 ---------------- */
function flagClass(f) {
  let c = '';
  if (f.includes('b')) c += ' f-b';
  if (f.includes('u')) c += ' f-u';
  if (f.includes('r')) c += ' f-r';
  else if (f.includes('g')) c += ' f-g';
  else if (f.includes('c') || f.includes('l')) c += ' f-c';
  if (f.includes('h')) c += ' f-h';
  if (f.includes('s')) c += ' f-s';
  return c.trim();
}
function runsHTML(runs) {
  return runs.map(([t, f]) => { const c = flagClass(f); return c ? `<span class="${c}">${esc(t)}</span>` : esc(t); }).join('');
}
function sliceRuns(runs, a, b) {
  const out = []; let pos = 0;
  for (const [t, f] of runs) {
    const s = pos, e = pos + t.length;
    const lo = Math.max(a, s), hi = Math.min(b, e);
    if (lo < hi) out.push([t.slice(lo - s, hi - s), f]);
    pos = e;
  }
  return out;
}
const HEAD_RE = /^\s*제\d+조(?:의\d+)?\s*\([^)]*\)\s*/;
function blockHTML(b, sec) {
  if (b.k === 'w') return `<div class="callout warn"><span class="lbl">⚠️ 자료끼리 다른 곳</span>${esc(b.t)}</div>`;
  if (b.k === 'n') {
    return `<div class="callout note"><span class="lbl">✍️ 내 필기</span>${esc(b.t)}${b.d ? ` <button class="ghost small" data-page="${b.p}" data-unit="${sec.u}" type="button">원본에서 보기</button>` : ''}</div>`;
  }
  if (b.k === 't') {
    const em = (b.em || []).filter((x) => x.length > 1);
    return `<div class="tbl"><button class="img" type="button" data-img="${esc(b.img)}" data-title="${esc(D.unit[sec.u].short)} ${b.p}쪽 표"><img data-src="${esc(b.img)}" alt="표: ${esc((b.txt || '').slice(0, 80))}"></button>
      ${em.length ? `<div class="em"><span class="lbl">표에서 강조된 부분</span><div class="em-list">${em.map((x) => `<span>${esc(x)}</span>`).join('')}</div></div>` : ''}</div>`;
  }
  let runs = b.r;
  const text = runsText(runs).trim();
  if (b.h) {
    const m = text.match(HEAD_RE);
    if (m) {
      const full = runsText(runs);
      const off = full.indexOf(m[0].trim()) + m[0].trim().length;
      runs = sliceRuns(runs, off, full.length);
      if (!runsText(runs).trim()) return '';
    }
  }
  if (text.startsWith('※')) {
    const isQ = /\?/.test(text);
    return `<div class="callout q"><span class="lbl">${isQ ? '💬 토론 질문 (서술형 후보)' : '📌 교수님 메모'}</span>${runsHTML(runs)}</div>`;
  }
  const cls = [b.sm ? 'sm' : '', b.q ? 'quote' : ''].filter(Boolean).join(' ');
  return `<p${cls ? ` class="${cls}"` : ''}>${runsHTML(runs)}</p>`;
}
function secStats(s) {
  let hand = 0, q = 0;
  for (const b of s.blocks) {
    if (b.k === 'n') hand++;
    else if (b.k === 'p') {
      if (b.r.some((r) => r[1].includes('h'))) hand++;
      const t = runsText(b.r).trim();
      if (t.startsWith('※') && t.includes('?')) q++;
    }
  }
  return { hand, q };
}
function checkBtn(id) {
  const on = !!ST.studied[id];
  return `<button class="check ${on ? 'on' : ''}" type="button" data-check="${id}" aria-pressed="${on}" aria-label="공부함 표시">${ICON.check}</button>`;
}
function secLabel(s) { return s.no ? `${s.no} ${s.title}` : s.title; }

function toast(msg) {
  const t = document.createElement('div');
  t.className = 'toast'; t.textContent = msg; document.body.appendChild(t);
  setTimeout(() => t.remove(), 1800);
}

/* ---------------- 이미지 보기 ---------------- */
let zoom = 1;
function openImg(name, title) {
  const m = $('#imgModal');
  const v = $('#imgView');
  v.removeAttribute('src'); v.alt = title; $('#imgTitle').textContent = title + ' (불러오는 중)';
  zoom = 1; v.style.width = '100%'; v.style.maxWidth = '';
  m.hidden = false; document.body.style.overflow = 'hidden';
  imgSrc(name).then((u) => { v.src = u; $('#imgTitle').textContent = title; }).catch(() => { $('#imgTitle').textContent = title + ' — 불러오지 못했어요'; });
}
function closeImg() { $('#imgModal').hidden = true; document.body.style.overflow = ''; }
$('#imgClose').addEventListener('click', closeImg);
$$('[data-zoom]').forEach((b) => b.addEventListener('click', () => {
  zoom = Math.min(3, Math.max(1, zoom + Number(b.dataset.zoom) * 0.5));
  $('#imgView').style.width = `${zoom * 100}%`; $('#imgView').style.maxWidth = zoom > 1 ? 'none' : '';
}));
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') { closeImg(); closeToc(); } });
function pageImg(unit, page) { openImg(`${unit}-p${page}.jpg`, `${D.unit[unit].short} 원본 ${page}쪽`); }

/* ---------------- 내비게이션 ---------------- */
function renderNav(tab) {
  const html = TABS.map((t) => `<a href="${t.href}" class="${t.id === tab ? 'on' : ''}" ${t.id === tab ? 'aria-current="page"' : ''}>${ICON[t.id]}<span>${t.label}</span></a>`).join('');
  $('#tabbar').innerHTML = html; $('#sideNav').innerHTML = html;
}
function tocHTML(unitId) {
  const u = D.unit[unitId];
  return `<div class="toc"><div class="toc-unit">${esc(u.name)}</div>${u.sections.map((s) => `<a href="#/notes/${u.id}?sec=${s.id}" class="${s.small ? 'sm' : ''} ${ST.studied[s.id] ? 'done' : ''}" data-toc="${s.id}"><span class="n">${esc(s.no || '·')}</span><span>${esc(s.title)}</span></a>`).join('')}</div>`;
}
function openToc() { $('#tocSheetBody').innerHTML = tocHTML(ST.ui.unit); $('#tocSheet').hidden = false; }
function closeToc() { $('#tocSheet').hidden = true; }
$('#tocClose').addEventListener('click', closeToc);
$('#tocSheet').addEventListener('click', (e) => { if (e.target.id === 'tocSheet' || e.target.closest('a')) closeToc(); });

/* ---------------- 라우터 ---------------- */
function parseHash() {
  const h = location.hash.slice(1) || '/notes';
  const [path, q] = h.split('?');
  return { parts: path.split('/').filter(Boolean), params: new URLSearchParams(q || '') };
}
const VIEWS = {};
function route() {
  const { parts, params } = parseHash();
  const tab = VIEWS[parts[0]] ? parts[0] : 'notes';
  renderNav(tab);
  document.onkeydown = null;
  VIEWS[tab](parts, params);
  $('#sideToc').innerHTML = tab === 'notes' ? tocHTML(ST.ui.unit) : '';
}
window.addEventListener('hashchange', route);

/* ---------------- 노트 ---------------- */
VIEWS.notes = (parts, params) => {
  const unitId = D.unit[parts[1]] ? parts[1] : ST.ui.unit;
  ST.ui.unit = unitId; save();
  const u = D.unit[unitId];
  const main = $('#main');
  main.innerHTML = `
    <div class="view-head"><h1>필기노트</h1><p>보통 글씨는 전부 · 작은 글씨 조문은 제목만 · 표는 강조된 부분 위주</p></div>
    <div class="sticky-tools">
      <div class="chips unit-chips">${D.notes.units.map((x) => {
        const n = x.sections.filter((s) => !s.small && s.no).length;
        const d = x.sections.filter((s) => !s.small && s.no && ST.studied[s.id]).length;
        return `<a class="chip ${x.id === unitId ? 'on' : ''}" href="#/notes/${x.id}">${esc(x.short)}<span class="cnt">${d}/${n}</span></a>`;
      }).join('')}</div>
      <div class="row"><input class="search grow" id="q" type="search" placeholder="이 단원에서 찾기 (예: 서행, 경찰서장)" autocomplete="off"><button class="ghost" id="ansToggle" type="button">답안 ${ST.ui.ansOpen !== false ? '접기' : '펴기'}</button><button class="ghost only-mobile" id="tocBtn" type="button">목차</button></div>
      <div class="legend"><span class="f-b">굵게</span><span class="f-u">밑줄</span><span class="f-r">빨간 글씨</span><span class="f-h">내 손밑줄</span><span class="f-s">작은 글씨</span></div>
    </div>
    <div id="secList">${u.sections.map(secHTML).join('')}</div>`;
  bindNotes(main);
  hydrateImgs(main);
  const target = params.get('sec');
  if (target) {
    const el = document.getElementById('sec-' + target);
    if (el) requestAnimationFrame(() => el.scrollIntoView({ block: 'start' }));
  } else window.scrollTo(0, 0);
};
function secHTML(s) {
  const st = secStats(s);
  const badges = [
    s.small ? '<span class="pill small-p">작은 글씨 · 제목만</span>' : '',
    st.hand ? `<span class="pill hand">✍️ 손필기 ${st.hand}</span>` : '',
    st.q ? `<span class="pill q">💬 토론 ${st.q}</span>` : '',
  ].join('');
  const head = `<div class="sec-head"><div class="t">${s.no ? `<div class="sec-no">${esc(s.no)}</div>` : ''}<h2 class="sec-title">${esc(s.title)}</h2>${badges ? `<div class="sec-badges">${badges}</div>` : ''}</div>${s.no ? checkBtn(s.id) : ''}</div>`;
  const pages = [...new Set(s.blocks.map((b) => b.p))];
  const foot = `<div class="sec-foot">${pages.map((p) => `<button class="ghost small" type="button" data-page="${p}" data-unit="${s.u}">원본 ${p}쪽</button>`).join('')}${!s.small && s.no ? `<a class="ghost small" style="display:inline-flex;align-items:center;border:1px solid var(--line);border-radius:10px;padding:4px 10px;font-size:13px;color:var(--text)" href="#/blank?sec=${s.id}">이 조문 빈칸</a>` : ''}</div>`;
  const tail = s.ans?.length ? `<div class="sec-ans"><div class="field-label">📝 이 조문 서술형 대비</div>${ansHTML(s.ans, true)}</div>` : '';
  if (s.small) {
    const keep = s.blocks.filter((b) => b.k === 'n' || b.ans || (b.k === 'p' && runsText(b.r).trim().startsWith('※')) || b.k === 't');
    const rest = s.blocks.filter((b) => !keep.includes(b));
    return `<article class="card sec small-sec ${ST.studied[s.id] ? 'done' : ''}" id="sec-${s.id}">${head}
      ${keep.length ? `<div class="law">${keep.map((b) => blockWithAns(b, s)).join('')}</div>` : ''}
      <details><summary>본문 펼치기 (작은 글씨 — 제목만 보면 됨)</summary><div class="law">${rest.map((b) => blockHTML(b, s)).join('')}</div></details>
      ${tail}${foot}</article>`;
  }
  return `<article class="card sec ${ST.studied[s.id] ? 'done' : ''}" id="sec-${s.id}">${head}<div class="law">${s.blocks.map((b) => blockWithAns(b, s)).join('')}</div>${tail}${foot}</article>`;
}
/* 토론 질문·메모 아래에 붙는 서술형 대비 답안 */
function ansHTML(ids, showQ) {
  const open = ST.ui.ansOpen !== false ? ' open' : '';
  return ids.map((id) => {
    const e = D.essayById[id];
    if (!e) return '';
    return `<details class="ans"${open}><summary>📝 서술형 대비 답안</summary>
      ${showQ ? `<div class="ans-q">Q. ${esc(e.q)}</div>` : ''}
      ${e.prof ? `<div class="ans-prof"><span class="lbl">✍️ 내 필기 · 교수님 견해</span>${esc(e.prof)}</div>` : ''}
      <div class="model-text">${esc(e.model)}</div>
      ${e.points?.length ? `<div class="ans-pts"><span class="lbl">꼭 넣을 키워드</span>${e.points.map((p) => `<span class="kw">${esc(p)}</span>`).join('')}</div>` : ''}
    </details>`;
  }).join('');
}
function blockWithAns(b, s) {
  const html = blockHTML(b, s);
  if (!b.ans?.length) return html;
  const isCallout = b.k === 'p' && runsText(b.r).trim().startsWith('※') && runsText(b.r).includes('?');
  return html + ansHTML(b.ans, !isCallout);
}
function bindNotes(root) {
  root.addEventListener('click', (e) => {
    const c = e.target.closest('[data-check]');
    if (c) {
      const id = c.dataset.check;
      if (ST.studied[id]) delete ST.studied[id]; else ST.studied[id] = Date.now();
      save();
      c.classList.toggle('on', !!ST.studied[id]); c.setAttribute('aria-pressed', !!ST.studied[id]);
      c.closest('.sec')?.classList.toggle('done', !!ST.studied[id]);
      $('#sideToc').innerHTML = tocHTML(ST.ui.unit);
      return;
    }
    const p = e.target.closest('[data-page]');
    if (p) { pageImg(p.dataset.unit, p.dataset.page); return; }
    const im = e.target.closest('[data-img]');
    if (im) openImg(im.dataset.img, im.dataset.title);
  });
  const q = $('#q', root);
  q?.addEventListener('input', () => {
    const v = q.value.replace(/\s+/g, '');
    $$('.sec', root).forEach((el) => { el.hidden = !!v && !D.secText[el.id.slice(4)].includes(v); });
  });
  $('#tocBtn', root)?.addEventListener('click', openToc);
  $('#ansToggle', root)?.addEventListener('click', (e) => {
    ST.ui.ansOpen = ST.ui.ansOpen === false; save();
    $$('details.ans', root).forEach((d) => { d.open = ST.ui.ansOpen; });
    e.currentTarget.textContent = ST.ui.ansOpen ? '답안 접기' : '답안 펴기';
  });
}

/* ---------------- 빈칸 ---------------- */
const BMODES = [
  { id: 'emph', label: '강조 빈칸', desc: '굵게·밑줄·색·손밑줄 부분이 빈칸 (교수님 출제 1순위)' },
  { id: 'trap', label: '허 찌르기', desc: '숫자·주체·위임(대통령령 등)·이상/이하·의무 표현 + 아무 단어나 무작위 빈칸' },
  { id: 'new', label: '안 푼 문장', desc: '아직 한 번도 안 푼 문장만 — 전 범위 커버용' },
  { id: 'wrong', label: '틀린 것만', desc: '마지막에 틀렸다고 표시한 문장만' },
  { id: 'title', label: '조문 제목', desc: '작은 글씨 조문 포함, 조문 제목의 핵심어 빈칸' },
];
let BS = null; // 진행 중인 빈칸 세션

function blankPool(mode, units, secId) {
  let cs = D.cards.filter((c) => units.includes(c.u));
  if (secId) cs = cs.filter((c) => c.s === secId);
  if (mode === 'emph') return cs.filter((c) => c.k === 'law' && c.e.length);
  if (mode === 'trap') return cs.filter((c) => c.k === 'law' && c.c.length);
  if (mode === 'title') return cs.filter((c) => c.k === 'title');
  if (mode === 'new') return cs.filter((c) => c.k === 'law' && !ST.blank[c.id]);
  if (mode === 'wrong') return cs.filter((c) => ST.blank[c.id] && ST.blank[c.id].last === 'ng');
  return cs;
}
function pickTrap(card) {
  const len = runsText(card.r).length;
  const want = len < 45 ? 1 : len < 110 ? 2 : 3;
  const typed = shuffle(card.c.filter((x) => x[2] !== 'word'));
  const words = shuffle(card.c.filter((x) => x[2] === 'word'));
  const out = [];
  const free = (x) => !out.some((y) => x[0] < y[1] && y[0] < x[1]);
  for (const x of typed) { if (out.length >= Math.min(2, want)) break; if (free(x)) out.push(x); }
  for (const x of words) { if (out.length >= want) break; if (free(x)) out.push(x); }
  return out.map((x) => [x[0], x[1]]).sort((a, b) => a[0] - b[0]);
}
function spansFor(card, mode) {
  if (card.k === 'title') {
    const c = shuffle(card.c);
    const n = c.length >= 3 && Math.random() < 0.4 ? 2 : 1;
    return c.slice(0, n).map((x) => [x[0], x[1]]).sort((a, b) => a[0] - b[0]);
  }
  if (mode === 'trap') return pickTrap(card);
  if (card.e.length) return card.e;
  return pickTrap(card);
}
function sentHTML(runs, spans, open) {
  let html = '', pos = 0;
  spans.forEach(([a, b], k) => {
    html += runsHTML(sliceRuns(runs, pos, a));
    const ans = runsText(sliceRuns(runs, a, b));
    html += `<button class="blank ${open ? 'open' : ''}" type="button" data-k="${k}"><span class="num">${k + 1}</span><span class="ans">${esc(ans)}</span></button>`;
    pos = b;
  });
  html += runsHTML(sliceRuns(runs, pos, runsText(runs).length));
  return html;
}

VIEWS.blank = (parts, params) => {
  if (parts[1] === 'go' && BS) return blankSession();
  if (parts[1] === 'go') { location.replace('#/blank'); return; }
  const secId = params.get('sec');
  const presetMode = params.get('mode');
  if (presetMode && BMODES.some((m) => m.id === presetMode)) { ST.ui.bmode = presetMode; save(); }
  const main = $('#main');
  const draw = () => {
    const pool = blankPool(ST.ui.bmode, ST.ui.bunits, secId);
    main.innerHTML = `
      <div class="view-head"><h1>빈칸 연습</h1><p>교수님 주력 유형: 자료 문장을 그대로 넣고 빈칸 뚫기</p></div>
      ${secId && D.sec[secId] ? `<div class="card" style="margin-bottom:12px"><div class="small muted">선택한 조문만</div><strong>${esc(secLabel(D.sec[secId]))}</strong> <a class="small" href="#/blank">전체로 돌아가기</a></div>` : ''}
      <div class="card">
        <div class="field-label" style="margin-top:0">모드</div>
        <div class="chips" id="bmode">${BMODES.map((m) => `<button type="button" class="chip ${ST.ui.bmode === m.id ? 'on' : ''}" data-m="${m.id}">${m.label}</button>`).join('')}</div>
        <p class="small muted" style="margin:8px 0 0">${esc(BMODES.find((m) => m.id === ST.ui.bmode).desc)}</p>
        ${secId ? '' : `<div class="field-label">범위</div>
        <div class="chips" id="bunits">${D.notes.units.map((u) => `<button type="button" class="chip ${ST.ui.bunits.includes(u.id) ? 'on' : ''}" data-u="${u.id}">${esc(u.short)}</button>`).join('')}</div>`}
        <div class="field-label">문장 수</div>
        <div class="seg" id="bcount">${[10, 20, 50, 0].map((n) => `<button type="button" class="${ST.ui.bcount === n ? 'on' : ''}" data-n="${n}">${n || '전부'}</button>`).join('')}</div>
        <div class="row" style="margin-top:14px"><label class="row small" style="gap:8px"><input type="checkbox" id="bshuf" ${ST.ui.shuffle ? 'checked' : ''} style="width:20px;height:20px"> 순서 섞기</label><span class="grow"></span><span class="small muted">해당 문장 ${pool.length}개</span></div>
        <button class="btn block" id="bstart" type="button" style="margin-top:14px" ${pool.length ? '' : 'disabled'}>시작하기</button>
      </div>
      <p class="small muted" style="margin-top:14px">빈칸을 누르면 하나씩, <b>정답 보기</b>를 누르면 전부 열려요. 맞았는지 스스로 체크하면 진도에 기록돼요. 맥에서는 <b>Space</b> 정답 보기 · <b>←</b> 틀림 · <b>→</b> 맞음.</p>`;
    $('#bmode').onclick = (e) => { const b = e.target.closest('[data-m]'); if (b) { ST.ui.bmode = b.dataset.m; save(); draw(); } };
    const bu = $('#bunits');
    if (bu) bu.onclick = (e) => {
      const b = e.target.closest('[data-u]'); if (!b) return;
      const set = new Set(ST.ui.bunits); set.has(b.dataset.u) ? set.delete(b.dataset.u) : set.add(b.dataset.u);
      if (!set.size) return; ST.ui.bunits = UNIT_IDS.filter((x) => set.has(x)); save(); draw();
    };
    $('#bcount').onclick = (e) => { const b = e.target.closest('[data-n]'); if (b) { ST.ui.bcount = Number(b.dataset.n); save(); draw(); } };
    $('#bshuf').onchange = (e) => { ST.ui.shuffle = e.target.checked; save(); };
    $('#bstart').onclick = () => {
      let list = blankPool(ST.ui.bmode, ST.ui.bunits, secId);
      if (ST.ui.shuffle) list = shuffle(list);
      if (ST.ui.bcount) list = list.slice(0, ST.ui.bcount);
      startBlank(list, ST.ui.bmode);
    };
  };
  draw();
  window.scrollTo(0, 0);
};
function startBlank(cards, mode) {
  BS = { mode, items: cards.map((c) => ({ c, spans: spansFor(c, mode) })), i: 0, res: [] };
  if (location.hash === '#/blank/go') route(); else location.hash = '#/blank/go';
}
function blankSession() {
  const main = $('#main');
  if (BS.i >= BS.items.length) return blankSummary();
  const it = BS.items[BS.i];
  const s = D.sec[it.c.s];
  const u = D.unit[it.c.u];
  main.innerHTML = `
    <div class="row"><button class="ghost small" id="bquit" type="button">그만하기</button><span class="grow"></span><span class="small muted">${BS.i + 1} / ${BS.items.length}</span></div>
    <div class="progress"><i style="width:${pct(BS.i, BS.items.length)}%"></i></div>
    <div class="card stage">
      <div class="card-meta"><span class="pill">${esc(u.short)}</span><a href="#/notes/${u.id}?sec=${s.id}">${esc(secLabel(s))}</a><button class="ghost small" type="button" id="bpage">원본 ${it.c.p}쪽</button>${it.c.sm ? '<span class="pill small-p">작은 글씨 조문</span>' : ''}</div>
      <p class="sent law" id="sent">${sentHTML(it.c.r, it.spans, false)}</p>
      <div id="bact" style="margin-top:16px"><button class="btn block secondary" id="breveal" type="button">정답 보기</button></div>
      <div class="grade" id="bgrade" hidden><button class="btn ng" type="button" id="bng">틀림</button><button class="btn ok" type="button" id="bok">맞음</button></div>
      <div class="kbd-hint only-desktop">Space 정답 보기 · ← 틀림 · → 맞음</div>
    </div>`;
  const showGrade = () => { $('#bact').hidden = true; $('#bgrade').hidden = false; };
  const revealAll = () => { $$('.blank', main).forEach((b) => b.classList.add('open')); showGrade(); };
  $('#sent').onclick = (e) => {
    const b = e.target.closest('.blank'); if (!b) return;
    b.classList.toggle('open');
    if ($$('.blank', main).every((x) => x.classList.contains('open'))) showGrade();
  };
  $('#breveal').onclick = revealAll;
  const grade = (ok) => {
    const rec = ST.blank[it.c.id] || { ok: 0, ng: 0 };
    rec[ok ? 'ok' : 'ng']++; rec.last = ok ? 'ok' : 'ng'; rec.t = Date.now();
    ST.blank[it.c.id] = rec; save();
    BS.res.push({ it, ok }); BS.i++; blankSession(); window.scrollTo(0, 0);
  };
  $('#bok').onclick = () => grade(true);
  $('#bng').onclick = () => grade(false);
  $('#bquit').onclick = () => { BS.items = BS.items.slice(0, BS.i); blankSummary(); };
  $('#bpage').onclick = () => pageImg(it.c.u, it.c.p);
  document.onkeydown = (e) => {
    if (!$('#imgModal').hidden || e.target.matches('input,textarea')) return;
    const graded = !$('#bgrade').hidden;
    if (!graded && (e.key === ' ' || e.key === 'Enter')) { e.preventDefault(); revealAll(); }
    else if (graded && (e.key === 'ArrowRight' || e.key === 'o')) { e.preventDefault(); grade(true); }
    else if (graded && (e.key === 'ArrowLeft' || e.key === 'x')) { e.preventDefault(); grade(false); }
  };
}
function blankSummary() {
  document.onkeydown = null;
  const main = $('#main');
  const ok = BS.res.filter((r) => r.ok).length;
  const wrong = BS.res.filter((r) => !r.ok);
  main.innerHTML = `
    <div class="view-head"><h1>빈칸 결과</h1></div>
    <div class="card"><div class="result-big">${ok} / ${BS.res.length}</div><div class="muted">정답률 ${pct(ok, BS.res.length)}%</div>
      <div class="row" style="margin-top:14px">${wrong.length ? '<button class="btn" id="bretry" type="button">틀린 것 다시</button>' : ''}<a class="btn secondary" href="#/blank">새로 시작</a></div></div>
    ${wrong.length ? `<div class="section-title">틀린 문장</div><div class="card"><ul class="list-plain">${wrong.map((r) => `<li><div class="small muted">${esc(secLabel(D.sec[r.it.c.s]))} · ${r.it.c.p}쪽</div><div class="law">${sentHTML(r.it.c.r, r.it.spans, true)}</div></li>`).join('')}</ul></div>` : ''}`;
  const rb = $('#bretry');
  if (rb) rb.onclick = () => { BS = { mode: BS.mode, items: wrong.map((r) => r.it), i: 0, res: [] }; blankSession(); };
  window.scrollTo(0, 0);
}

/* ---------------- 문제 (객관식 · 서술형 · 헷갈리는 짝) ---------------- */
let QS = null;
function qPool(kind) {
  const src = ST.ui.qsrc;
  return (D.qs[kind] || []).filter((q) => ST.ui.qunits.includes(q.u) && (src === 'all' || q.src === src || kind === 'pairs'));
}
VIEWS.quiz = (parts) => {
  if (parts[1] === 'go' && QS) return mcqSession();
  const tab = ['mcq', 'essay', 'pairs'].includes(parts[1]) ? parts[1] : ST.ui.qtab;
  ST.ui.qtab = tab; save();
  const main = $('#main');
  const total = D.qs.mcq.length + D.qs.essay.length + D.qs.pairs.length;
  const draw = () => {
    const pool = qPool(tab);
    const srcs = ['all', ...new Set((D.qs[tab] || []).map((q) => q.src).filter(Boolean))];
    main.innerHTML = `
      <div class="view-head"><h1>예상 문제</h1><p>손필기·강조·토론 질문으로 만든 객관식과 서술형 (자료 근거 쪽수 표시)</p></div>
      <div class="seg" id="qtab" style="margin-bottom:12px">
        <button type="button" data-t="mcq" class="${tab === 'mcq' ? 'on' : ''}">객관식 ${D.qs.mcq.length}</button>
        <button type="button" data-t="essay" class="${tab === 'essay' ? 'on' : ''}">서술형 ${D.qs.essay.length}</button>
        <button type="button" data-t="pairs" class="${tab === 'pairs' ? 'on' : ''}">헷갈리는 짝 ${D.qs.pairs.length}</button>
      </div>
      ${!total ? '<div class="card empty">문제를 준비 중이에요.</div>' : `
      <div class="card">
        <div class="field-label" style="margin-top:0">범위</div>
        <div class="chips" id="qunits">${D.notes.units.map((u) => `<button type="button" class="chip ${ST.ui.qunits.includes(u.id) ? 'on' : ''}" data-u="${u.id}">${esc(u.short)}</button>`).join('')}</div>
        ${tab !== 'pairs' ? `<div class="field-label">출처</div><div class="chips" id="qsrc">${srcs.map((s) => `<button type="button" class="chip ${ST.ui.qsrc === s ? 'on' : ''}" data-s="${s}">${SRC_LABEL[s] || s}</button>`).join('')}</div>` : ''}
        ${tab === 'mcq' ? `<div class="field-label">문제 수</div><div class="seg" id="qcount">${[10, 20, 0].map((n) => `<button type="button" class="${ST.ui.qcount === n ? 'on' : ''}" data-n="${n}">${n || '전부'}</button>`).join('')}</div>
        <div class="row" style="margin-top:14px">
          <button class="btn grow" id="qstart" type="button" ${pool.length ? '' : 'disabled'}>시작 (${pool.length}문제 중)</button>
          <button class="btn secondary" id="qwrong" type="button" ${pool.some((q) => ST.mcq[q.id]?.last === 'ng') ? '' : 'disabled'}>틀린 것만</button>
        </div>` : ''}
      </div>
      <div id="qbody" style="margin-top:14px"></div>`}`;
    if (!total) return;
    $('#qtab').onclick = (e) => { const b = e.target.closest('[data-t]'); if (b) location.hash = '#/quiz/' + b.dataset.t; };
    $('#qunits').onclick = (e) => {
      const b = e.target.closest('[data-u]'); if (!b) return;
      const set = new Set(ST.ui.qunits); set.has(b.dataset.u) ? set.delete(b.dataset.u) : set.add(b.dataset.u);
      if (!set.size) return; ST.ui.qunits = UNIT_IDS.filter((x) => set.has(x)); save(); draw();
    };
    const qs = $('#qsrc'); if (qs) qs.onclick = (e) => { const b = e.target.closest('[data-s]'); if (b) { ST.ui.qsrc = b.dataset.s; save(); draw(); } };
    if (tab === 'mcq') {
      $('#qcount').onclick = (e) => { const b = e.target.closest('[data-n]'); if (b) { ST.ui.qcount = Number(b.dataset.n); save(); draw(); } };
      const go = (list) => { list = shuffle(list); if (ST.ui.qcount) list = list.slice(0, ST.ui.qcount); QS = { list, i: 0, res: [], picked: null }; location.hash = '#/quiz/go'; };
      $('#qstart').onclick = () => go(qPool('mcq'));
      $('#qwrong').onclick = () => go(qPool('mcq').filter((q) => ST.mcq[q.id]?.last === 'ng'));
      $('#qbody').innerHTML = `<p class="small muted">보기를 누르면 바로 채점되고 해설과 근거 쪽수가 나와요. 맥에서는 <b>1~4</b>로 고르고 <b>Enter</b>로 다음.</p>`;
    } else if (tab === 'essay') renderEssays(pool);
    else renderPairs(pool);
  };
  draw();
  window.scrollTo(0, 0);
};
function srcPill(q) { return q.src ? `<span class="pill ${q.src === 'hand' ? 'hand' : q.src === 'q' ? 'q' : ''}">${SRC_LABEL[q.src] || q.src}</span>` : ''; }
function qMeta(q) {
  const s = D.sec[q.sec]; const u = D.unit[q.u];
  return `<div class="card-meta"><span class="pill">${esc(u.short)}</span>${srcPill(q)}<a href="#/notes/${u.id}?sec=${s.id}">${esc(secLabel(s))}</a><button class="ghost small" type="button" data-page="${q.page}" data-unit="${q.u}">원본 ${q.page}쪽</button></div>`;
}
function mcqSession() {
  const main = $('#main');
  if (QS.i >= QS.list.length) return mcqSummary();
  const q = QS.list[QS.i];
  const answered = QS.picked !== null;
  main.innerHTML = `
    <div class="row"><button class="ghost small" id="qquit" type="button">그만하기</button><span class="grow"></span><span class="small muted">${QS.i + 1} / ${QS.list.length}</span></div>
    <div class="progress"><i style="width:${pct(QS.i, QS.list.length)}%"></i></div>
    <div class="card">
      ${qMeta(q)}
      <p class="q-text">${esc(q.q)}</p>
      <div class="choices">${q.choices.map((c, k) => {
        let cls = '';
        if (answered) { if (k === q.answer) cls = 'right'; else if (k === QS.picked) cls = 'wrong'; }
        return `<button class="choice ${cls}" type="button" data-k="${k}" ${answered ? 'disabled' : ''}><span class="cn">${'①②③④'[k]}</span><span>${esc(c)}</span></button>`;
      }).join('')}</div>
      ${answered ? `<div class="explain"><div class="verdict ${QS.picked === q.answer ? 'ok' : 'ng'}">${QS.picked === q.answer ? '정답!' : `오답 — 정답은 ${'①②③④'[q.answer]}`}</div>${esc(q.explain)}</div>
      <button class="btn block" id="qnext" type="button" style="margin-top:14px">${QS.i + 1 < QS.list.length ? '다음 문제' : '결과 보기'}</button>` : ''}
    </div>`;
  main.querySelector('.card').addEventListener('click', (e) => {
    const p = e.target.closest('[data-page]'); if (p) pageImg(p.dataset.unit, p.dataset.page);
  });
  const pick = (k) => {
    if (QS.picked !== null) return;
    QS.picked = k;
    const ok = k === q.answer;
    const rec = ST.mcq[q.id] || { ok: 0, ng: 0 }; rec[ok ? 'ok' : 'ng']++; rec.last = ok ? 'ok' : 'ng'; rec.t = Date.now();
    ST.mcq[q.id] = rec; save(); QS.res.push({ q, ok, k });
    mcqSession();
  };
  $$('.choice', main).forEach((b) => (b.onclick = () => pick(Number(b.dataset.k))));
  const next = () => { QS.i++; QS.picked = null; mcqSession(); window.scrollTo(0, 0); };
  if ($('#qnext')) $('#qnext').onclick = next;
  $('#qquit').onclick = () => { QS.list = QS.list.slice(0, QS.i + (answered ? 1 : 0)); QS.i = QS.list.length; mcqSummary(); };
  document.onkeydown = (e) => {
    if (!$('#imgModal').hidden) return;
    if (!answered && /^[1-4]$/.test(e.key)) pick(Number(e.key) - 1);
    else if (answered && (e.key === 'Enter' || e.key === 'ArrowRight')) { e.preventDefault(); next(); }
  };
}
function mcqSummary() {
  document.onkeydown = null;
  const ok = QS.res.filter((r) => r.ok).length;
  const wrong = QS.res.filter((r) => !r.ok);
  $('#main').innerHTML = `
    <div class="view-head"><h1>객관식 결과</h1></div>
    <div class="card"><div class="result-big">${ok} / ${QS.res.length}</div><div class="muted">정답률 ${pct(ok, QS.res.length)}%</div>
    <div class="row" style="margin-top:14px">${wrong.length ? '<button class="btn" id="qretry" type="button">틀린 것 다시</button>' : ''}<a class="btn secondary" href="#/quiz/mcq">돌아가기</a></div></div>
    ${wrong.length ? `<div class="section-title">틀린 문제</div>${wrong.map((r) => `<div class="card" style="margin-bottom:10px">${qMeta(r.q)}<p class="q-text">${esc(r.q.q)}</p><div class="small">내 답: ${'①②③④'[r.k]} ${esc(r.q.choices[r.k])}</div><div class="explain"><div class="verdict ok">정답 ${'①②③④'[r.q.answer]} ${esc(r.q.choices[r.q.answer])}</div>${esc(r.q.explain)}</div></div>`).join('')}` : ''}`;
  $('#main').onclick = (e) => { const p = e.target.closest('[data-page]'); if (p) pageImg(p.dataset.unit, p.dataset.page); };
  const rb = $('#qretry');
  if (rb) rb.onclick = () => { QS = { list: wrong.map((r) => r.q), i: 0, res: [], picked: null }; mcqSession(); };
  window.scrollTo(0, 0);
}
const RATE = [['good', '잘 썼음', 'ok'], ['meh', '애매함', 'secondary'], ['bad', '다시 봐야 함', 'ng']];
function renderEssays(pool) {
  const body = $('#qbody');
  if (!pool.length) { body.innerHTML = '<div class="card empty">해당하는 서술형 문제가 없어요.</div>'; return; }
  body.innerHTML = `<p class="small muted">먼저 머릿속으로(또는 아래 칸에) 답을 써보고 모범답안과 비교하세요. 쓴 답은 이 기기에 저장돼요.</p>` +
    pool.map((q, i) => `
    <div class="card essay" id="es-${esc(q.id)}">
      ${qMeta(q)}
      <p class="q-text">${i + 1}. ${esc(q.q)}</p>
      <textarea class="answer" data-draft="${esc(q.id)}" placeholder="내 답 써보기 (선택)">${esc(ST.draft[q.id] || '')}</textarea>
      <div class="row" style="margin-top:10px"><button class="btn secondary" type="button" data-show="${esc(q.id)}">모범답안 보기</button><span class="grow"></span>${ST.essay[q.id] ? `<span class="pill ${ST.essay[q.id] === 'good' ? 'done' : ''}">${RATE.find((r) => r[0] === ST.essay[q.id])[1]}</span>` : ''}</div>
      <div class="model" hidden>
        ${q.prof ? `<div class="callout note"><span class="lbl">✍️ 내 필기 · 교수님 견해</span>${esc(q.prof)}</div>` : ''}
        <div class="explain"><div class="verdict">모범답안</div><div class="model-text">${esc(q.model)}</div></div>
        ${q.points?.length ? `<div class="field-label">채점 키워드 — 내 답에 들어갔으면 체크</div><ul class="points">${q.points.map((p, k) => `<li><label><input type="checkbox" data-pt="${esc(q.id)}:${k}">${esc(p)}</label></li>`).join('')}</ul>` : ''}
        <div class="field-label">스스로 평가</div>
        <div class="row">${RATE.map(([v, l, c]) => `<button class="btn ${c}" type="button" data-rate="${esc(q.id)}:${v}" style="flex:1">${l}</button>`).join('')}</div>
      </div>
    </div>`).join('');
  body.onclick = (e) => {
    const s = e.target.closest('[data-show]');
    if (s) { const m = s.closest('.essay').querySelector('.model'); m.hidden = !m.hidden; s.textContent = m.hidden ? '모범답안 보기' : '모범답안 접기'; return; }
    const r = e.target.closest('[data-rate]');
    if (r) { const [id, v] = r.dataset.rate.split(':'); ST.essay[id] = v; save(); toast('기록했어요'); return; }
    const p = e.target.closest('[data-page]'); if (p) pageImg(p.dataset.unit, p.dataset.page);
  };
  body.oninput = (e) => { const t = e.target.closest('[data-draft]'); if (t) { ST.draft[t.dataset.draft] = t.value; save(); } };
}
function renderPairs(pool) {
  const body = $('#qbody');
  if (!pool.length) { body.innerHTML = '<div class="card empty">해당하는 짝이 없어요.</div>'; return; }
  body.innerHTML = `<p class="small muted">카드를 누르면 구분 포인트가 나와요. 먼저 차이를 말해보고 확인하세요.</p><div class="pairs">${pool.map((p) => `
    <button class="pair" type="button" data-pair="${esc(p.id)}">
      <div class="small muted">${esc(D.unit[p.u].short)} · ${esc(secLabel(D.sec[p.sec]))} · ${p.page}쪽</div>
      <div class="vs">${esc(p.a)}<em>vs</em>${esc(p.b)}</div>
      <div class="diff" hidden>${esc(p.diff)}</div>
      <div class="tap">눌러서 확인</div>
    </button>`).join('')}</div>`;
  body.onclick = (e) => {
    const c = e.target.closest('[data-pair]'); if (!c) return;
    const d = c.querySelector('.diff'); d.hidden = !d.hidden; c.querySelector('.tap').hidden = !d.hidden;
  };
}

/* ---------------- 진도 ---------------- */
VIEWS.progress = () => {
  const main = $('#main');
  const normSecs = Object.values(D.sec).filter((s) => !s.small && s.no);
  const studied = normSecs.filter((s) => ST.studied[s.id]).length;
  const law = D.cards.filter((c) => c.k === 'law');
  const tried = law.filter((c) => ST.blank[c.id]);
  const bOk = tried.filter((c) => ST.blank[c.id].last === 'ok').length;
  const bWrong = law.filter((c) => ST.blank[c.id]?.last === 'ng').length;
  const mTried = D.qs.mcq.filter((q) => ST.mcq[q.id]);
  const mOk = mTried.filter((q) => ST.mcq[q.id].last === 'ok').length;
  const mWrong = mTried.length - mOk;
  const eGood = D.qs.essay.filter((q) => ST.essay[q.id] === 'good').length;
  const eDone = D.qs.essay.filter((q) => ST.essay[q.id]).length;
  main.innerHTML = `
    <div class="view-head"><h1>진도</h1><p>이 기기에 저장된 기록이에요. 맥↔폰은 아래 '진도 옮기기'로 맞출 수 있어요.</p></div>
    <div class="card" style="margin-bottom:12px">
      <div class="field-label" style="margin-top:0">추천 공부 순서</div>
      <ol class="small" style="margin:0;padding-left:20px;line-height:1.9">
        <li><a href="#/notes">노트</a>로 조문을 읽고 다 본 조문은 ✓ 체크 (손필기·💬 토론 표시 먼저)</li>
        <li><a href="#/blank?mode=emph">빈칸 · 강조 빈칸</a>으로 전 범위 한 바퀴 → <a href="#/blank?mode=new">안 푼 문장</a>이 0이 될 때까지</li>
        <li><a href="#/blank?mode=trap">빈칸 · 허 찌르기</a>로 숫자·주체·대통령령/행정안전부령·이상/이하 점검</li>
        <li><a href="#/quiz/mcq">객관식</a> → <a href="#/quiz/essay">서술형</a>(토론 질문) → <a href="#/quiz/pairs">헷갈리는 짝</a></li>
        <li>시험 전날: <a href="#/blank?mode=wrong">틀린 빈칸</a> + 틀린 객관식 + 작은 글씨 <a href="#/blank?mode=title">조문 제목</a></li>
      </ol>
    </div>
    <div class="stats">
      <div class="card stat"><div class="v">${pct(studied, normSecs.length)}%</div><div class="l">노트 공부함 ${studied}/${normSecs.length}조</div></div>
      <div class="card stat"><div class="v">${pct(tried.length, law.length)}%</div><div class="l">빈칸 커버 ${tried.length}/${law.length}문장</div></div>
      <div class="card stat"><div class="v">${pct(mTried.length, D.qs.mcq.length)}%</div><div class="l">객관식 ${mTried.length}/${D.qs.mcq.length} · 정답 ${pct(mOk, mTried.length)}%</div></div>
      <div class="card stat"><div class="v">${eGood}/${D.qs.essay.length}</div><div class="l">서술형 '잘 썼음' (평가 ${eDone})</div></div>
    </div>
    <div class="section-title">단원별</div>
    <div class="card">${D.notes.units.map((u) => {
      const ss = u.sections.filter((s) => !s.small && s.no);
      const sd = ss.filter((s) => ST.studied[s.id]).length;
      const lc = law.filter((c) => c.u === u.id);
      const lt = lc.filter((c) => ST.blank[c.id]).length;
      return `<div class="bar-row"><div class="lab"><strong>${esc(u.name)}</strong><span class="muted small">노트 ${sd}/${ss.length} · 빈칸 ${lt}/${lc.length}</span></div>
        <div class="bar" title="노트"><i style="width:${pct(sd, ss.length)}%"></i></div>
        <div class="bar" style="margin-top:4px" title="빈칸"><i style="width:${pct(lt, lc.length)}%;background:var(--accent)"></i></div></div>`;
    }).join('')}
      <div class="legend"><span><i style="display:inline-block;width:10px;height:10px;border-radius:3px;background:var(--ok)"></i> 노트</span><span><i style="display:inline-block;width:10px;height:10px;border-radius:3px;background:var(--accent)"></i> 빈칸 커버</span></div>
    </div>
    <div class="section-title">오답 다시 보기</div>
    <div class="card row">
      <a class="btn ${bWrong ? '' : 'secondary'}" href="#/blank?mode=wrong">틀린 빈칸 ${bWrong}개</a>
      <a class="btn ${mWrong ? '' : 'secondary'}" href="#/quiz/mcq">틀린 객관식 ${mWrong}개</a>
      <a class="btn secondary" href="#/blank?mode=new">안 푼 문장 ${law.length - tried.length}개</a>
    </div>
    <div class="section-title">진도 옮기기 (맥 ↔ 폰)</div>
    <div class="card">
      <p class="small muted" style="margin-top:0">한 기기에서 '복사'한 코드를 메모나 에어드롭으로 보내서 다른 기기의 칸에 붙여넣고 '가져오기'를 누르세요. 가져오면 두 기기 기록이 합쳐져요.</p>
      <div class="row"><button class="btn secondary" id="exp" type="button">내 진도 코드 복사</button></div>
      <textarea class="answer" id="impText" placeholder="여기에 진도 코드 붙여넣기" style="margin-top:10px;min-height:80px"></textarea>
      <div class="row" style="margin-top:8px"><button class="btn" id="imp" type="button">가져오기</button><span class="grow"></span><button class="ghost small" id="reset" type="button">진도 초기화</button></div>
    </div>
    ${LOCK.mode === 'enc' ? '<div class="row" style="margin-top:16px"><button class="ghost small" id="relock" type="button">이 기기 잠그기 (비밀번호 다시 입력)</button></div>' : ''}`;
  const rl = $('#relock');
  if (rl) rl.onclick = () => { try { localStorage.removeItem(KEYSTORE); } catch (e) { /* 무시 */ } location.reload(); };
  $('#exp').onclick = async () => {
    const { ui, ...rest } = ST;
    const code = btoa(unescape(encodeURIComponent(JSON.stringify(rest))));
    try { await navigator.clipboard.writeText(code); toast('복사했어요'); }
    catch (e) { $('#impText').value = code; $('#impText').select(); toast('아래 칸의 코드를 직접 복사하세요'); }
  };
  $('#imp').onclick = () => {
    try {
      const d = JSON.parse(decodeURIComponent(escape(atob($('#impText').value.trim()))));
      const mergeRec = (a, b) => { for (const k in b) { if (!a[k] || (b[k].t || 0) > (a[k].t || 0)) a[k] = b[k]; } };
      for (const k in d.studied || {}) ST.studied[k] = ST.studied[k] || d.studied[k];
      mergeRec(ST.blank, d.blank || {}); mergeRec(ST.mcq, d.mcq || {});
      Object.assign(ST.essay, d.essay || {}); for (const k in d.draft || {}) if (!ST.draft[k]) ST.draft[k] = d.draft[k];
      save(); toast('가져왔어요'); route();
    } catch (e) { toast('코드가 올바르지 않아요'); }
  };
  $('#reset').onclick = () => {
    if (confirm('이 기기의 진도 기록(노트 체크·빈칸·문제·서술형 답)을 모두 지울까요? 되돌릴 수 없어요.')) {
      const ui = ST.ui; ST = defaultState(); ST.ui = ui; save(); route();
    }
  };
  window.scrollTo(0, 0);
};

/* ---------------- 테마 ---------------- */
const THEMES = ['auto', 'light', 'dark'];
const THEME_LABEL = { auto: '자동', light: '라이트', dark: '다크' };
function applyTheme() {
  const t = ST.ui.theme;
  if (t === 'auto') document.documentElement.removeAttribute('data-theme'); else document.documentElement.setAttribute('data-theme', t);
  $('#themeBtn').textContent = `테마: ${THEME_LABEL[t]}`;
}
$('#themeBtn').addEventListener('click', () => { ST.ui.theme = THEMES[(THEMES.indexOf(ST.ui.theme) + 1) % 3]; save(); applyTheme(); });

/* ---------------- 시작 ---------------- */
(async function init() {
  applyTheme();
  await unlock();
  try { await loadData(); }
  catch (e) { $('#main').innerHTML = '<div class="empty">자료를 불러오지 못했어요. 새로고침해 주세요.</div>'; return; }
  route();
  if ('serviceWorker' in navigator && location.protocol === 'https:') navigator.serviceWorker.register('sw.js').catch(() => {});
})();
