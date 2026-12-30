'use strict';
const $ = (id) => document.getElementById(id);
const paths = {
  compose: 'M13 5H6a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h11a2 2 0 0 0 2-2v-7M18 3l3 3-10 10-4 1 1-4zM16 5l3 3',
  checkUser:
    'M15 20v-1.4a4.6 4.6 0 0 0-4.6-4.6H7a4.6 4.6 0 0 0-4.6 4.6V20M9 3a4 4 0 1 1 0 8 4 4 0 1 1 0-8M15 10l2.5 2.5 4.5-5',
  chart: 'M4 3v15a2 2 0 0 0 2 2h15M9 15v-4m5 4V6m5 9V9',
  gear: 'M9 4 10 2h4l1 2 2 1 2-.2 2 3.5-1.2 1.8v3.8l1.2 1.8-2 3.5-2-.2-2 1-1 2h-4l-1-2-2-1-2 .2-2-3.5 1.2-1.8v-3.8L3 8.3l2-3.5 2 .2ZM12 8.4a3.6 3.6 0 1 1 0 7.2 3.6 3.6 0 1 1 0-7.2',
  document: 'M14 3H5v18h14V8l-5-5v5h5M9 12h6m-6 4h5',
  stack: 'M3 7l9-4 9 4-9 4zM3 12l9 4 9-4M3 17l9 4 9-4',
  warning: 'M11 4a1.2 1.2 0 0 1 2 0l9 15q.6 1.5-1 1.5H3q-1.6 0-1-1.5zM12 9v4m0 3v.1',

  settings:
    'M3 6h7m4 0h7M3 12h2m4 0h12M3 18h12m4 0h2 M14 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0M9 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0M19 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
  moon: 'M20 15A9 9 0 0 1 9 3a9 9 0 1 0 11 12Z',
  sun: 'M12 2v2m0 16v2M2 12h2m16 0h2M5 5l2 2m10 10 2 2M5 19l2-2M17 7l2-2 M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0',
  clip: 'M21 11 12 20a6 6 0 1 1-8-9l9-9a4 4 0 0 1 6 6l-9 9a2 2 0 1 1-3-3l8-8',
  smile: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0 M8 14q4 6 8 0M9 9v1m6-1v1',
  undo: 'M9 5 3 11l6 6m-6-6h11q7 0 7 8',
  plus: 'M5 12h14M12 5v14',
  clipboard: 'M9 5H5v16h14V5h-4M9 3h6v4H9zM9 12h6m-6 4h4',
  trash: 'M3 6h18M6 6l1 15h10l1-15M9 6V3h6v3m-5 4v7m4-7v7',
  refresh: 'M20 11a8 8 0 0 0-14-5L3 9m0-6v6h6M4 13a8 8 0 0 0 14 5l3-3m0 6v-6h-6',
  next: 'M9 6l6 6-6 6',
  back: 'm15 6-6 6 6 6',
  down: 'm6 9 6 6 6-6',
  arrow: 'M4 12h16m-7-7 7 7-7 7',
  close: 'M6 6l12 12M6 18 18 6',
  user: 'M16 8a4 4 0 1 1-8 0 4 4 0 0 1 8 0M4 21a8 6 0 0 1 16 0',
  users:
    'M13 8a3.8 3.8 0 1 1-7.6 0 3.8 3.8 0 0 1 7.6 0M2 20a7.2 5.5 0 0 1 14.4 0M16 4a4 4 0 0 1 0 8m2 3q4 1 4 5',
  help: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 0 1 6 0c0 3-3 2-3 5m0 3h.01',
  power: 'M12 3v9m-6-6a9 9 0 1 0 12 0',
  reset: 'M4 4v6h6M4 10a8 8 0 1 1 2 8',
  excel: 'M6 8V3h15v18H6v-4M12 3v5m1 0h8m-8 5h8m-8 4h8M2 8h11v10H2zM6 11l3 4m-3 0 3-4',
  upload: 'M12 16V3m-5 5 5-5 5 5M4 15v5h16v-5',
  download: 'M12 3v13m-5-5 5 5 5-5M4 16v5h16v-5',
  message: 'M6 4h12q3 0 3 3v9q0 3-3 3H9l-6 3V7q0-3 3-3ZM8 10h8m-8 4h5',
  book: 'M5 19V5q0-2 2-2h12v18H7a2 2 0 0 1 0-4h12M9 7h6m-6 4h4',
  info: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 11v6m0-10h.01',
  eye: 'M1.5 12q10.5-16 21 0-10.5 16-21 0ZM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  lock: 'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3m-4 5v2',
  shield: 'M12 2 4 5v6q0 7 8 11 8-4 8-11V5ZM9 12l2 2 4-5',
  search: 'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6',
  copy: 'M9 9h11v12H9zM5 16H3V3h12v2',
  send: 'm3 10 18-7-6 18-4-8zm8 3L21 3',
  stop: 'M6 6h12v12H6z',
  edit: 'm3 21 5-1L21 7l-4-4L4 16ZM14 6l4 4',
};
function icon(el, key) {
  const ns = 'http://www.w3.org/2000/svg',
    s = document.createElementNS(ns, 'svg'),
    p = document.createElementNS(ns, 'path');
  s.setAttribute('viewBox', '0 0 24 24');
  s.setAttribute('aria-hidden', 'true');
  p.setAttribute('d', paths[key]);
  s.append(p);
  el.replaceChildren(s);
}
document.querySelectorAll('[data-icon]').forEach((el) => icon(el, el.dataset.icon));
const token = location.hash.slice(1) || sessionStorage.getItem('key');
if (token) sessionStorage.setItem('key', token);
history.replaceState(null, '', '/');
const node = (tag, value, cls) => {
  const n = document.createElement(tag);
  if (value !== undefined) n.textContent = value;
  if (cls) n.className = cls;
  return n;
};
function text(id, value) {
  $(id).textContent = value;
}
function show(id, yes) {
  $(id).hidden = !yes;
}
let model = { auth: 'off', rows: [], tag: '', rev: -1 },
  chosen = new Set(),
  step = 1,
  filter = 'all',
  page = 0,
  filtered = [];
let dirty = false,
  closed = false,
  busy = false,
  offline = false,
  timeout,
  authIntent = false,
  savedQr = '',
  pending = null,
  lastPoll = 0,
  pollTimer;
let draftIndex = 0,
  draftRev = 0,
  draftTimer,
  finished = false,
  exported = false;
const pageSize = 40;
const isReady = (r) => r.state === '전송 가능';
const isWaiting = (r) => ['미조회', '조회 전'].includes(r.state);
const isIssue = (r) =>
  ![
    '조회 전',
    '조회 중',
    '전송 대기',
    '전송 중',
    '전송 가능',
    '전송 완료',
    '중복 제외',
    '선택 제외',
    '기전송 제외',
  ].includes(r.state);
const isSent = (r) => r.state === '전송 완료';

const emoji = emojiTools();
const desk = desktop();
const grid = contactTable();
function form() {
  const rows = grid.data();
  return { text: rows, body: $('body').value, custom: emoji.data(rows) };
}
function alertUser(msg) {
  if ($('authdialog').open) {
    text('warning', msg);
    $('warning').scrollIntoView({ block: 'nearest' });
    return;
  }
  text('toast', msg);
  show('toast', true);
  clearTimeout(timeout);
  timeout = setTimeout(() => show('toast', false), 4600);
}
async function api(op, data = {}) {
  const res = await fetch('/api', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-One-Key': token || '' },
    body: JSON.stringify({ op, ...data }),
    cache: 'no-store',
  });
  if (res.status === 403) throw Error('실행 창에 표시된 주소로 다시 여세요.');
  const result = await res.json();
  if (!res.ok) throw Error(result.error || '요청에 실패했습니다.');
  return result;
}
function ask(title, message, action) {
  return new Promise((resolve) => {
    const d = $('ask');
    if (d.open) return resolve(false);
    text('askTitle', title);
    text('askText', message);
    text('yesBtn', action);
    // A dialog's close event can arrive after the next prompt has already opened.
    function finish(answer) {
      d.close();
      resolve(answer);
    }
    $('noBtn').onclick = () => finish(false);
    $('yesBtn').onclick = () => finish(true);
    d.oncancel = (event) => {
      event.preventDefault();
      finish(false);
    };
    d.showModal();
  });
}
function renderDraft(d) {
  const r = d.row;
  const sample = r ? r.body : $('body').value.trim();
  text('rcount', d.count + '명');
  text('index', (d.count ? d.index + 1 : 0) + ' / ' + d.count);
  $('prev').disabled = d.index === 0;
  $('next').disabled = d.index >= d.count - 1;
  text(
    'recipient',
    r ? [r.company, r.name || '이름 없음', r.title].filter(Boolean).join(' ') : '받는 사람',
  );
  text('rphone', r?.phone ? desk.hide(r.phone) : '연락처를 입력하세요');
  desk.meta(r);
  $('avatar').classList.toggle('filled', !!r?.name);
  if (r?.name) text('avatar', Array.from(r.name)[0]);
  else {
    let el = node('i');
    icon(el, 'user');
    $('avatar').replaceChildren(el);
  }
  show('sky', !sample && !desk.file());
  show('messageView', !!sample || !!desk.file());
  emoji.render($('bubble'), sample, r ? r.custom : emoji.data([])[0]);
  text('time', new Date().toLocaleTimeString('ko-KR', { hour: 'numeric', minute: '2-digit' }));
  $('messageView').scrollTop = 0;
  $('draftNote').classList.toggle('warn', !!r && r.state !== '조회 전');
  text('draftNote', r && r.state !== '조회 전' ? r.note : '명단을 확인한 뒤 전송할 수 있습니다.');
  grid.validate(d);
}
function edit(changed = true) {
  if (changed) {
    dirty = true;
    buttons();
  }
  const ticket = ++draftRev;
  text('chars', $('body').value.length.toLocaleString('ko-KR'));
  $('chars').classList.toggle('warn', $('body').value.length > 4096);
  clearTimeout(draftTimer);
  draftTimer = setTimeout(
    async () => {
      if (closed || step !== 1 || desk.blocked()) return;
      try {
        const d = await api('draft', { ...form(), index: draftIndex });
        if (ticket !== draftRev || step !== 1) return;
        draftIndex = d.index;
        renderDraft(d);
      } catch (e) {
        if (ticket !== draftRev) return;
        renderDraft({ count: 0, index: 0 });
        text('draftNote', e.message);
        $('draftNote').classList.add('warn');
      }
    },
    changed ? 190 : 0,
  );
}
function go(target) {
  step = target;
  show('compose', step === 1);
  show('review', step !== 1);
  text('title', ['', '메시지 작성', '대상 확인', '전송 결과'][step]);
  text(
    'sub',
    [
      '',
      '연락처를 입력하고 받는 사람별로 메시지를 확인하세요.',
      '전화번호를 조회한 뒤, 표시 이름과 문구를 대조하고 보낼 사람을 선택하세요.',
      '전송 내역과 추가 연락이 필요한 대상을 확인하세요.',
    ][step],
  );
  for (let n = 1; n <= 3; n++) {
    const b = $('step' + n);
    b.classList.toggle('current', step === n);
    b.classList.toggle('done', step > n);
    if (n === step) b.setAttribute('aria-current', 'step');
    else b.removeAttribute('aria-current');
  }
  show('empty', step === 1);
  show('save', step !== 1);
  if (step === 1) {
    edit(false);
  } else {
    filter = 'all';
    page = 0;
    $('search').value = '';
    $('sheet').scrollTop = 0;
    drawRows();
  }
  buttons();
  window.scrollTo(0, 0);
}
function buttons() {
  const idle = !model.job && !busy && !closed,
    valid = idle && !offline;
  const waiting = model.rows.some(isWaiting),
    ready = model.rows.some(isReady);
  for (const id of [
    'gridControls',
    'updates',
    'paste',
    'body',
    'insert',
    'emoticons',
    'load',
    'empty',
    'presets',
    'book',
    'attach',
    'detach',
    'company',
    'jobTitle',
    'team',
    'settings',
    'account',
    'quit',
  ])
    $(id).disabled = !idle;
  $('preview').disabled = !valid;
  $('save').disabled = !(valid && model.rows.length);
  $('step1').disabled = !idle;
  $('step2').disabled = !valid || !model.rows.length || finished || dirty;
  $('step3').disabled = !valid || !finished || dirty;
  show('stop', !!model.job);
  show('edit', !model.job && step === 2);
  show('restart', !model.job && step === 3);
  show('lookup', !model.job && step === 2 && waiting);
  show('send', !model.job && step === 2 && ready && filtered.some(isReady));
  $('lookup').className = ready ? 'outline' : 'primary';
  text(
    'lookupLabel',
    model.auth !== 'on' ? '계정 연결 후 조회' : ready ? '나머지 조회' : '전화번호 조회',
  );
  $('send').disabled = !(valid && chosen.size && model.auth === 'on' && !dirty);
  $('lookup').disabled = !valid || dirty;
  $('stop').disabled = busy;
  text('sendLabel', chosen.size ? chosen.size + '명에게 전송' : '전송 대상 선택');
  $('selected').classList.remove('warn');
  const visible = filtered.filter(isReady),
    picked = visible.filter((r) => chosen.has(r.idx));
  $('checkall').disabled = !valid || !visible.length;
  $('checkall').checked = !!picked.length && picked.length === visible.length;
  $('checkall').indeterminate = !!picked.length && picked.length < visible.length;
  show('checkall', step === 2 && ready);
  show('no', step === 3 || !ready);
  for (const b of $('items').querySelectorAll('input')) b.disabled = !valid;
  const listed = new Set(filtered.map((r) => r.idx));
  const hidden = [...chosen].filter((i) => !listed.has(i)).length;
  $('selected').classList.toggle('warn', hidden > 0);
  text(
    'selected',
    model.job
      ? model.done + ' / ' + model.total + '건 처리'
      : step === 3
        ? '전송 완료 ' +
          model.rows.filter(isSent).length +
          '건 · 확인 필요 ' +
          model.rows.filter(isIssue).length +
          '건'
        : ready
          ? '총 ' +
            chosen.size +
            '명 선택' +
            (hidden ? ' · 현재 목록에 보이지 않는 ' + hidden + '명 포함' : '')
          : waiting
            ? '조회할 번호 ' + model.rows.filter(isWaiting).length + '개 · 조회 간격 3초 이상'
            : '전송할 수 있는 대상이 없습니다.',
  );
  desk.buttons(valid);
  show('meter', !!model.job);
  $('meter').max = model.total || 1;
  $('meter').value = model.done || 0;
}
function details(r) {
  text('dtitle', r.idx + '. ' + (r.name || '이름 없음') + ' · ' + (desk.hide(r.phone) || '번호 없음'));
  text('dnote', [r.profile, r.state, r.note, r.when].filter(Boolean).join(' · '));
  emoji.render($('dmsg'), r.body || '메시지가 없습니다.', r.custom);
  $('detail').showModal();
}
function drawRows() {
  desk.groups();
  show('reason', filter === 'issues');
  const oldReason = $('reason').value;
  const reasons = [...new Set(model.rows.filter(isIssue).map((r) => r.state))];
  if (filter === 'issues' && $('reason').dataset.keys !== JSON.stringify(reasons)) {
    $('reason').replaceChildren(new Option('전체 사유', ''), ...reasons.map((r) => new Option(r, r)));
    $('reason').dataset.keys = JSON.stringify(reasons);
    if (reasons.includes(oldReason)) $('reason').value = oldReason;
  }
  if (filter !== 'issues') $('reason').value = '';
  const criteria = [
    ['all', '전체', () => true, 'total'],
    ['good', '전송 가능', isReady, 'good'],
    ['sent', '전송 완료', isSent, 'sent'],
    ['issues', '확인 필요', isIssue, 'issues'],
  ];
  if (step === 3) criteria[1] = ['skipped', '제외', (r) => !isSent(r) && !isIssue(r), 'skipped'];
  $('counts').replaceChildren();
  const q = $('search').value.trim().toLowerCase().replace(/[\s-]/g, '');
  for (const [key, label, predicate, id] of criteria) {
    const subset = model.rows.filter(predicate),
      item = node('button', label, key === filter ? 'active' : '');
    item.setAttribute('aria-pressed', key === filter);
    item.dataset.kind = key;
    const symbol = node('i');
    icon(
      symbol,
      { all: 'stack', good: 'checkUser', sent: 'send', issues: 'warning', skipped: 'stop' }[key],
    );
    item.prepend(symbol);
    const n = node('strong', subset.length);
    n.id = id;
    item.append(n);
    item.onclick = () => {
      filter = key;
      page = 0;
      $('sheet').scrollTop = 0;
      drawRows();
    };
    $('counts').append(item);
    if (key === filter) {
      filtered = subset.filter(
        (r) =>
          (filter !== 'issues' || !$('reason').value || r.state === $('reason').value) &&
          (!$('groupFilter').value || r.group === $('groupFilter').value) &&
          [r.name, r.phone, r.profile, r.company, r.group, r.title].some((v) =>
            v.toLowerCase().replace(/[\s-]/g, '').includes(q),
          ),
      );
      text('listTitle', label + ' 명단');
    }
  }
  const pages = Math.max(1, Math.ceil(filtered.length / pageSize));
  page = Math.min(page, pages - 1);
  text('pages', page + 1 + ' / ' + pages);
  $('pageBack').disabled = page === 0;
  $('pageNext').disabled = page === pages - 1;
  text(
    'summary',
    '총 ' +
      filtered.length +
      '건' +
      (pages > 1
        ? ' 중 ' + (page * pageSize + 1) + '–' + Math.min((page + 1) * pageSize, filtered.length) + '건'
        : ''),
  );
  const root = document.createDocumentFragment();
  for (const r of filtered.slice(page * pageSize, (page + 1) * pageSize)) {
    const tr = node('tr'),
      sel = node('td');
    if (isReady(r) && step === 2) {
      const cb = node('input');
      cb.type = 'checkbox';
      cb.checked = chosen.has(r.idx);
      cb.setAttribute('aria-label', r.idx + '번 선택');
      cb.onchange = () => {
        if (cb.checked) chosen.add(r.idx);
        else chosen.delete(r.idx);
        desk.remember();
        buttons();
      };
      sel.append(cb);
    } else sel.textContent = r.idx;
    const name = node('td', [r.company, r.name || '이름 없음', r.title].filter(Boolean).join(' '));
    name.append(node('small', [desk.hide(r.phone) || '번호 없음', r.group].filter(Boolean).join(' · ')));
    const state = node('td');
    state.append(
      node(
        'span',
        r.state,
        'badge ' + (isReady(r) ? 'blue' : isSent(r) ? 'green' : isIssue(r) ? 'orange' : ''),
      ),
    );
    const note = node('td');
    if (!r.note || isReady(r)) {
      const msg = node('div', undefined, 'clip');
      emoji.render(msg, r.body, r.custom);
      msg.title = r.body;
      note.append(msg);
    } else {
      note.textContent = r.note;
    }
    if (r.when && step === 3) note.append(node('small', r.when));
    const action = node('td'),
      view = node('button', '보기', 'link');
    view.onclick = () => details(r);
    action.append(view);
    const profile = node('td', r.profile || '—');
    if (r.mismatch) profile.append(node('small', '표시 이름 확인', 'different'));
    tr.append(sel, name, profile, state, note, action);
    root.append(tr);
  }
  $('items').replaceChildren(root);
  show('blank', !filtered.length);
  show(
    'only',
    !model.job && step === 2 && (q.length > 0 || $('groupFilter').value) && filtered.some(isReady),
  );
  show('copy', filter === 'issues' && filtered.some((r) => r.phone));
  buttons();
}
function accountUI() {
  const a = model.auth;
  text('who', a === 'on' ? model.who : a === 'off' ? '계정 연결' : '연결 중');
  $('account').classList.toggle('on', a === 'on');
  show('intro', a === 'off' && !model.saved);
  show('resume', a === 'off' && model.saved);
  show('online', a === 'on');
  text(
    'identity',
    model.who +
      ' 계정에 연결했습니다.' +
      (model.saved ? ' 이 PC에 로그인 정보를 저장했습니다.' : ' 종료할 때 연결을 해제합니다.'),
  );
  show('waiting', a !== 'on' && a !== 'off');
  show('twofa', a === 'password');
  show('qr', a === 'qr' && model.qr);
  text(
    'waitmsg',
    a === 'qr'
      ? '휴대폰 텔레그램에서 설정 → 기기 → 데스크톱 기기 연결을 누르고 QR 코드를 스캔하세요.'
      : a === 'password'
        ? '2단계 인증이 켜져 있습니다. 비밀번호는 저장하지 않습니다.'
        : (model.phase || '연결 준비') + ' 중입니다. 잠시만 기다려 주세요.',
  );
  if (model.qr) {
    const qr = JSON.stringify(model.qr);
    if (qr !== savedQr) {
      const canvas = $('qr'),
        ctx = canvas.getContext('2d'),
        scale = 6;
      canvas.width = canvas.height = model.qr.length * scale;
      ctx.fillStyle = '#fff';
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.fillStyle = '#102342';
      model.qr.forEach((row, y) =>
        row.forEach((dark, x) => {
          if (dark) ctx.fillRect(x * scale, y * scale, scale, scale);
        }),
      );
      savedQr = qr;
    }
  } else if (savedQr) {
    $('qr').width = 1;
    savedQr = '';
  }
  text('warning', model.warning || '');
  if (model.warning) $('authdialog').scrollTop = 0;
  if (a === 'on' && authIntent && !model.warning) {
    authIntent = false;
    $('authdialog').close();
    alertUser('내 텔레그램 계정에 연결했습니다.');
  }
  if (a === 'off') authIntent = false;
}
function update(next, op) {
  if (next.locked) {
    desk.block(next);
    return;
  }
  const prev = model;
  model = { ...prev, ...next };
  if (prev.auth === 'on' && model.auth !== 'on') emoji.disconnect();
  offline = false;
  show('offline', false);
  if (next.rows) {
    if (op === 'preview' || op === 'clear') {
      desk.setFile(next.file);
      $('groupFilter').value = '';
      dirty = false;
      chosen.clear();
      finished = false;
      exported = false;
    }
    desk.selection(prev);
    if (op === 'state' && prev.tag !== model.tag && 'text' in next && !dirty) {
      grid.set(next.text, next.custom);
      desk.setFile(next.file);
      emoji.assign($('body'), next.body, emoji.rawPositions(next.body, next.custom?.[0]));
    }
    if (prev.rev === -1 && model.rows.length) {
      finished = model.has_sent && !model.job;
      go(finished ? 3 : 2);
    } else if (prev.job === '전송' && !model.job) {
      finished = true;
      exported = false;
      go(3);
    } else if (op === 'state' && prev.tag !== model.tag && !prev.job && !model.job && step !== 1) {
      finished = model.has_sent;
      go(!model.rows.length ? 1 : finished ? 3 : 2);
    } else if (step !== 1) drawRows();
  }
  if (
    prev.auth !== model.auth ||
    prev.warning !== model.warning ||
    prev.phase !== model.phase ||
    next.qr ||
    op !== 'state' ||
    prev.saved !== model.saved
  )
    accountUI();
  text('progress', model.progress);
  buttons();
}
async function act(op, params = {}) {
  if (busy || closed) return false;
  busy = true;
  lastPoll++;
  buttons();
  try {
    update(await api(op, params), op);
    return true;
  } catch (e) {
    alertUser(e.message);
    return false;
  } finally {
    busy = false;
    buttons();
    clearTimeout(pollTimer);
    pollTimer = setTimeout(poll, 200);
  }
}
async function poll() {
  if (closed) return;
  if (!busy) {
    const id = ++lastPoll;
    try {
      const result = await api('state', { rev: model.rev, tag: model.tag });
      if (result.locked) {
        desk.block(result);
      }
      if (!closed && id === lastPoll) update(result, 'state');
    } catch (e) {
      if (!closed && id === lastPoll) {
        offline = true;
        show('offline', true);
        buttons();
      }
    }
  }
  if (!closed) {
    clearTimeout(pollTimer);
    pollTimer = setTimeout(
      poll,
      model.job || ['connecting', 'qr', 'password'].includes(model.auth) ? 600 : 4500,
    );
  }
}
$('body').oninput = () => edit();
$('prev').onclick = () => {
  draftIndex--;
  grid.preview(draftIndex);
  edit(false);
};
$('next').onclick = () => {
  draftIndex++;
  grid.preview(draftIndex);
  edit(false);
};
$('insert').onclick = () => {
  const b = $('body');
  emoji.insert(b, '{이름}');
  b.focus();
};
$('formatHelp').onclick = () => $('formatDialog').showModal();
$('presets').onclick = () => $('templates').showModal();
for (const [title, msg] of [
  [
    '회의 안내',
    '{이름}님, 안녕하세요.\n내일 오전 10시에 회의실에서 뵙겠습니다.\n참석 여부를 알려주시면 감사하겠습니다.',
  ],
  [
    '일정 변경',
    '{이름}님, 안녕하세요.\n회의 시간이 오전 10시에서 오후 2시로 변경되었습니다. 일정 확인 부탁드립니다.',
  ],
  ['감사 인사', '{이름}님, 오늘 귀한 시간 내주셔서 감사합니다.\n편안한 하루 보내세요.'],
  [
    '이름 없이 공통 안내',
    '안녕하세요.\n내일 오전 10시에 예정된 회의 일정을 안내드립니다. 참석 여부를 회신 부탁드립니다.',
  ],
]) {
  const b = node('button', title);
  b.append(node('span', msg));
  $('samples').append(b);
  b.onclick = async () => {
    $('templates').close();
    if (
      $('body').value.trim() &&
      !(await ask(
        '작성한 메시지를 바꿀까요?',
        '선택한 문구로 공통 메시지를 교체합니다. 개별 문구는 유지됩니다.',
        '문구 교체',
      ))
    )
      return;
    emoji.assign($('body'), msg);
    edit();
    $('body').focus();
  };
}
$('empty').onclick = $('restart').onclick = async () => {
  if (
    (grid.data().length || $('body').value || model.rows.length) &&
    !(await ask(
      '새로 작성할까요?',
      finished && !exported
        ? '저장하지 않은 전송 결과가 사라집니다. 필요한 결과는 엑셀로 먼저 저장하세요.'
        : '입력 내용과 명단을 비웁니다.',
      '새로 작성',
    ))
  )
    return;
  if (await act('clear', { tag: model.tag })) {
    grid.set([]);
    emoji.assign($('body'), '');
    desk.setFile(null);
    draftIndex = 0;
    go(1);
    grid.focus(0, 0);
  }
};
$('step1').onclick = $('edit').onclick = () => go(1);
$('step2').onclick = () => go(2);
$('step3').onclick = () => go(3);
$('preview').onclick = async () => {
  if (!dirty && model.rows.length) {
    go(finished ? 3 : 2);
    return;
  }
  if (
    model.rows.some((r) => r.when) &&
    !(await ask(
      '새 명단을 확인할까요?',
      '현재 화면의 이전 조회 및 전송 결과가 교체됩니다. 필요하면 먼저 엑셀로 저장해 주세요.',
      '새 명단 확인',
    ))
  )
    return;
  if (await act('preview', { ...form(), attachment: desk.file(), tag: model.tag })) go(2);
};
$('load').onclick = () => $('file').click();
async function importFile(file) {
  if (!file || busy || model.job) return;
  if (file.size > 5242880) {
    alertUser('5MB 이하 파일을 선택하세요.');
    return;
  }
  if (
    grid.data().length &&
    !(await ask(
      '기존 연락처를 바꿀까요?',
      '새 파일의 첫 시트로 연락처를 교체합니다. XLSX에 숨김으로 저장된 행은 제외합니다.',
      '불러오기',
    ))
  )
    return;
  busy = true;
  buttons();
  try {
    const bytes = new Uint8Array(await file.arrayBuffer());
    let data = '';
    for (let i = 0; i < bytes.length; i += 16384)
      data += String.fromCharCode(...bytes.subarray(i, i + 16384));
    const res = await api('import', { ext: file.name.split('.').pop().toLowerCase(), data: btoa(data) });
    if (!res.cells.length) throw Error('파일에 연락처가 없습니다.');
    grid.set(res.cells);
    draftIndex = 0;
    edit();
    alertUser(
      res.cells.length +
        '명 불러옴' +
        (res.hidden ? ' · 숨김 ' + res.hidden + '행 제외' : '') +
        ' · 명단과 개별 문구를 확인하세요.',
    );
  } catch (e) {
    alertUser(e.message);
  } finally {
    busy = false;
    buttons();
  }
}
$('file').onchange = (e) => {
  importFile(e.target.files[0]);
  e.target.value = '';
};
for (const event of ['dragover', 'dragleave', 'drop']) {
  $('dropzone').addEventListener(event, (e) => {
    if (!Array.from(e.dataTransfer.types).includes('Files')) return;
    e.preventDefault();
    $('dropzone').classList.toggle('over', event === 'dragover');
    if (event === 'drop') importFile(e.dataTransfer.files[0]);
  });
}
$('checkall').onchange = () => {
  for (const r of filtered.filter(isReady))
    if ($('checkall').checked) chosen.add(r.idx);
    else chosen.delete(r.idx);
  desk.remember();
  drawRows();
};
$('only').onclick = () => {
  chosen = new Set(filtered.filter(isReady).map((r) => r.idx));
  desk.remember();
  drawRows();
};
$('reason').onchange = () => {
  page = 0;
  $('sheet').scrollTop = 0;
  drawRows();
};
$('search').oninput = () => {
  page = 0;
  drawRows();
};
$('pageBack').onclick = () => {
  page--;
  drawRows();
  $('sheet').scrollTop = 0;
};
$('pageNext').onclick = () => {
  page++;
  drawRows();
  $('sheet').scrollTop = 0;
};
$('copy').onclick = async () => {
  const phones = [...new Set(filtered.map((r) => r.phone).filter(Boolean))];
  try {
    await navigator.clipboard.writeText(phones.join('\n'));
    alertUser(phones.length + '건을 복사했습니다. 번호 형식과 전송 결과를 확인하세요.');
  } catch {
    alertUser('클립보드에 복사하지 못했습니다. 엑셀 결과에서 확인하세요.');
  }
};
$('lookup').onclick = async () => {
  if (model.auth !== 'on') {
    $('authdialog').showModal();
    return;
  }
  const count = model.rows.filter(isWaiting).length,
    tag = model.tag;
  if (
    await ask(
      '전화번호 ' + count + '건을 조회할까요?',
      '검색 필터와 관계없이 미조회 번호 전체를 텔레그램에 보냅니다. 주소록에 추가하지 않습니다.\n\n연락을 기다리는 분들의 번호인지 확인하세요. 이 단계에서는 메시지를 보내지 않습니다.',
      '조회 시작',
    )
  ) {
    filter = 'all';
    page = 0;
    $('search').value = '';
    await act('lookup', { tag });
  }
};
$('send').onclick = () => {
  const rows = model.rows.filter((r) => isReady(r) && chosen.has(r.idx));
  if (!rows.length || dirty) return;
  pending = { tag: model.tag, ids: rows.map((r) => r.idx), confirm: true };
  text('count', rows.length + '명에게 각각 전송할까요?');
  const other = rows.length - filtered.filter((r) => chosen.has(r.idx)).length;
  text(
    'from',
    '보내는 계정 · ' +
      model.who +
      '\n' +
      (other
        ? '검색 결과 밖의 ' + other + '명이 포함되어 있습니다.'
        : '아래 명단과 개인별 메시지를 확인하세요.'),
  );
  const root = document.createDocumentFragment();
  for (const r of rows) {
    const article = node('article');
    const message = node('p');
    emoji.render(message, r.body, r.custom);
    article.append(
      node('b', (r.name || '이름 없음') + ' · ' + desk.hide(r.phone) + ' → ' + r.profile),
      message,
    );
    root.append(article);
  }
  $('names').replaceChildren(root);
  $('names').scrollTop = 0;
  $('consent').checked = false;
  $('confirm').disabled = true;
  desk.approval(rows, other);
  $('approval').showModal();
};
$('consent').onchange = () => {
  desk.consent();
};
$('confirm').onclick = () => {
  if (pending && !$('confirm').disabled && $('consent').checked && !dirty) {
    if (!desk.timing(pending)) return;
    $('approval').close();
    filter = 'all';
    page = 0;
    $('search').value = '';
    $('sheet').scrollTop = 0;
    $('groupFilter').value = '';
    act('send', pending);
    pending = null;
  }
};
$('stop').onclick = () => act('stop');
$('save').onclick = async () => {
  try {
    const res = await api('report', { tag: model.tag });
    const url = URL.createObjectURL(
      new Blob([Uint8Array.from(atob(res.data), (c) => c.charCodeAt(0))], {
        type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
      }),
    );
    const a = node('a');
    a.href = url;
    a.download = '개별전송_결과_' + new Date().toLocaleDateString('sv-SE') + '.xlsx';
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
    exported = true;
    alertUser('엑셀 파일을 내려받았습니다. 다운로드 폴더를 확인하세요.');
  } catch (e) {
    alertUser(e.message);
  }
};
$('account').onclick = () => {
  accountUI();
  $('authdialog').showModal();
};
$('help').onclick = () => $('guide').showModal();
document
  .querySelectorAll('[data-close]')
  .forEach((b) => (b.onclick = () => b.closest('dialog').close()));
$('authdialog').onclose = () => {
  $('apiid').value = $('pw').value = $('apihash').value = '';
  if (['qr', 'connecting', 'password'].includes(model.auth) && !busy) act('cancel');
};
$('qrstart').onclick = () => {
  const p = {
    api_id: $('apiid').value.trim(),
    api_hash: $('apihash').value.trim(),
    remember: $('remember').checked,
  };
  if (!/^[1-9][0-9]{0,9}$/.test(p.api_id) || Number(p.api_id) >= 2 ** 31) {
    alertUser('App api_id의 숫자를 확인하세요.');
    $('apiid').focus();
    return;
  }
  if (!/^[a-fA-F0-9]{32}$/.test(p.api_hash)) {
    alertUser('App api_hash를 32자리 모두 복사하세요.');
    $('apihash').focus();
    return;
  }
  $('apihash').value = '';
  authIntent = true;
  act('login', p);
};
$('connect').onclick = () => {
  authIntent = true;
  act('login', { resume: true });
};
$('password').onclick = () => {
  const pw = $('pw').value;
  $('pw').value = '';
  act('password', { pw });
};
$('cancel').onclick = () => {
  authIntent = false;
  act('cancel');
};
$('logout').onclick = () => {
  if (confirm('이 프로그램에서 로그아웃하고 저장한 연결을 삭제할까요?')) act('logout');
};
$('forget').onclick = () => {
  if (confirm('PC의 저장 정보를 삭제할까요? 휴대폰 설정 → 기기에서도 해당 세션을 종료하세요.'))
    act('forget');
};
window.addEventListener('beforeunload', (e) => {
  if (model.job && !closed) {
    e.preventDefault();
    e.returnValue = true;
  }
});
$('quit').onclick = async () => {
  if (!(await ask('프로그램을 종료할까요?', '저장하지 않은 입력 내용과 결과는 사라집니다.', '종료')))
    return;
  try {
    await api('quit');
    closed = true;
    clearTimeout(pollTimer);
    sessionStorage.removeItem('key');
    document.body.replaceChildren(node('h2', '종료했습니다. 이 탭을 닫으세요.', 'shell heading'));
  } catch (e) {
    alertUser(e.message);
  }
};
desk.start();
