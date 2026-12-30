'use strict';
// Browser owns unsaved edits and checked row numbers. The local service owns the
// validated send snapshot, encrypted storage and all authentication decisions.
function desktop() {
  let prefs = { mask: true },
    attachment = null,
    list = null,
    locked = true,
    initialized = false;
  let lastTouch = Date.now(),
    lastPing = 0;
  function hide(phone, always = false) {
    if (!phone || (!prefs.mask && !always)) return phone;
    const digits = phone.replace(/\D/g, '');
    if (digits.length < 8) return '••••';
    return (phone.startsWith('+') ? '+' : '') + digits.slice(0, 3) + '-••••-' + digits.slice(-4);
  }
  function remember() {
    if (step !== 2 || model.job || !model.tag || !model.rows.some(isReady)) return;
    try {
      sessionStorage.setItem('checked', JSON.stringify({ tag: model.tag, ids: [...chosen] }));
    } catch {}
  }
  function selection(prev) {
    const old = new Set(prev.rows.filter(isReady).map((r) => r.idx));
    const eligible = model.rows.filter(isReady);
    const restart = prev.rev === -1 || (prev.tag !== model.tag && !prev.job && !model.job && !old.size);
    let saved;
    try {
      saved = JSON.parse(sessionStorage.getItem('checked'));
    } catch {}
    if (restart && eligible.length) {
      const ids = new Set(saved?.tag === model.tag ? saved.ids : []);
      chosen = new Set(eligible.filter((r) => ids.has(r.idx)).map((r) => r.idx));
    } else {
      chosen = new Set(
        eligible.filter((r) => (old.has(r.idx) ? chosen.has(r.idx) : !r.mismatch)).map((r) => r.idx),
      );
    }
    if (!model.job && !model.has_sent) remember();
  }
  function filename(f) {
    return f
      ? f.name + ' · ' + Math.max(1, Math.ceil(f.size / 1024)).toLocaleString('ko-KR') + ' KB'
      : '';
  }
  function setFile(f) {
    attachment = f || null;
    text('fileSummary', filename(f));
    show('filePreview', !!f);
    text('fileCaption', filename(f));
    show('fileStrip', !!f);
    text('attach', f ? '첨부 변경' : '파일 첨부');
    const ico = node('i');
    icon(ico, 'clip');
    $('attach').prepend(ico);
    $('chars').nextSibling.textContent = f ? ' / 1,024' : ' / 4,096';
  }
  function meta(r) {
    const notes = [
      r?.group,
      r?.mode === '추가' ? '공통 + 개별 문구' : r?.mode === '대체' ? '개별 문구로 대체' : '',
    ].filter(Boolean);
    text('previewMeta', notes.join('  ·  '));
    show('previewMeta', notes.length);
  }
  $('attach').onclick = () => $('mediaFile').click();
  $('mediaFile').onchange = async (e) => {
    const file = e.target.files[0];
    e.target.value = '';
    if (!file || busy || model.job) return;
    if (
      file.size < 1 ||
      file.size > 5242880 ||
      !/[.](png|jpe?g|pdf|xlsx|docx|pptx|csv|txt)$/i.test(file.name)
    )
      return alertUser('사진, PDF, XLSX, DOCX, PPTX, CSV 또는 TXT 파일 1개를 5MB 이내로 선택하세요.');
    busy = true;
    buttons();
    try {
      const bytes = new Uint8Array(await file.arrayBuffer());
      let raw = '';
      for (let i = 0; i < bytes.length; i += 16384)
        raw += String.fromCharCode(...bytes.subarray(i, i + 16384));
      setFile({ name: file.name, size: file.size, data: btoa(raw) });
      edit();
    } catch {
      alertUser('첨부파일을 읽을 수 없습니다. 다시 선택하세요.');
    } finally {
      busy = false;
      buttons();
    }
  };
  $('detach').onclick = () => {
    setFile(null);
    edit();
  };
  for (const [id, word] of [
    ['company', '회사명'],
    ['jobTitle', '직급'],
    ['team', '그룹'],
  ]) {
    $(id).onclick = () => {
      emoji.insert($('body'), '{' + word + '}');
      $('body').focus();
    };
  }
  function groups() {
    const values = [...new Set(model.rows.map((r) => r.group).filter(Boolean))];
    const el = $('groupFilter'),
      prev = el.value;
    if (el.dataset.options !== JSON.stringify(values)) {
      el.replaceChildren(new Option('전체 그룹', ''), ...values.map((v) => new Option(v, v)));
      if (values.includes(prev)) el.value = prev;
      el.dataset.options = JSON.stringify(values);
    }
    show('groupFilter', values.length);
  }
  $('groupFilter').onchange = () => {
    page = 0;
    drawRows();
  };
  const duration = (s) => (s < 60 ? Math.ceil(s) + '초' : Math.ceil(s / 60) + '분');
  const kst = (t) => new Date(t + 9 * 3600000).toISOString().slice(0, 16);
  function controls(valid) {
    const has =
      step === 2 &&
      model.auth === 'on' &&
      !model.job &&
      model.rows.some((r) => r.body && r.state !== '입력 오류');
    show('testSend', has);
    $('testSend').disabled = !valid || dirty;
    const wait = model.scheduled && model.scheduled * 1000 > Date.now();
    text('stop', wait ? '예약 취소' : '진행 중지');
    let info = [];
    if (model.file) info.push('첨부 ' + filename(model.file));
    if (wait) info.push(kst(model.scheduled * 1000).replace('T', ' ') + ' (한국) 시작');
    const seconds = model.job
      ? model.seconds
      : step === 2
        ? (chosen.size
            ? Math.max(0, chosen.size - 1)
            : Math.max(0, model.rows.filter(isWaiting).length - 1)) * 3.2
        : 0;
    if (seconds) info.push('예상 소요 ' + duration(seconds) + ' 이상');
    text('reviewNote', info.join('  ·  '));
    $('chars').classList.toggle('warn', $('body').value.length > (attachment ? 1024 : 4096));
  }
  $('testSend').onclick = async () => {
    const ok = (r) => r && r.body && r.state !== '입력 오류';
    const row = filtered.find((r) => chosen.has(r.idx) && ok(r)) || filtered.find(ok);
    if (!row) return alertUser('현재 목록에서 유효한 문구를 선택하세요.');
    const tag = model.tag;
    if (
      !(await ask(
        '내 저장한 메시지로 시험 전송할까요?',
        row.idx +
          '번 문구만 내 텔레그램에 전송합니다. 상대방에게는 전송하지 않습니다.\n\n' +
          row.body +
          (model.file ? '\n\n첨부 ' + filename(model.file) : ''),
        '나에게 전송',
      ))
    )
      return;
    if (await act('test_send', { tag, id: row.idx, confirm: true }))
      alertUser('내 텔레그램의 저장한 메시지로 보냈습니다.');
  };
  function consent() {
    $('confirm').disabled =
      !$('consent').checked ||
      (!$('outsideWarning').hidden && !$('acceptOutside').checked) ||
      (!$('nameWarning').hidden && !$('acceptNames').checked);
  }
  function approval(rows, other) {
    show('outsideWarning', other);
    text('outsideCount', '검색 또는 그룹 필터에서 보이지 않는 ' + other + '명에게도 보냅니다.');
    $('acceptOutside').checked = false;
    const n = rows.filter((r) => r.mismatch).length;
    show('nameWarning', n);
    text('nameCount', '입력한 이름과 표시 이름이 다른 ' + n + '명의 계정을 직접 확인했습니다.');
    $('acceptNames').checked = false;
    [...$('names').children].forEach((article, i) => {
      if (rows[i].mismatch) article.classList.add('mismatch');
    });
    show('approvalFile', model.file);
    text('approvalFile', '모두에게 같은 파일 첨부 · ' + filename(model.file));
    $('scheduleOn').checked = false;
    $('scheduleAt').value = kst(Date.now() + 600000);
    $('scheduleAt').min = kst(Date.now() + 60000);
    $('scheduleAt').max = kst(Date.now() + 604800000);
    $('scheduleOn').onchange();
  }
  $('acceptNames').onchange = consent;
  $('acceptOutside').onchange = consent;
  $('scheduleOn').onchange = () => {
    const timed = $('scheduleOn').checked;
    show('scheduleAt', timed);
    text(
      'scheduleNote',
      timed
        ? '7일 안에 순차 전송을 시작합니다. 프로그램과 PC를 켜 두세요. 잠금 중에도 전송되며 1분 넘게 늦어지면 취소됩니다.'
        : '지금부터 한 명씩 순서대로 보냅니다.',
    );
    text('confirm', timed ? '예약 확정' : '개별 전송 시작');
    text('approvalError', '');
  };
  function timing(payload) {
    const t = $('scheduleOn').checked ? Date.parse($('scheduleAt').value + '+09:00') : 0;
    if ($('scheduleOn').checked && (!t || t < Date.now() + 3000 || t > Date.now() + 604800000)) {
      text('approvalError', '현재보다 늦은 시각을 7일 이내로 지정하세요.');
      return false;
    }
    payload.scheduled = Math.floor(t / 1000);
    payload.acceptNames = $('acceptNames').checked;
    return true;
  }
  function skin() {
    document.documentElement.classList.toggle('dark', !!prefs.dark);
    document.documentElement.classList.toggle('masked', !!prefs.mask);
    icon($('theme').querySelector('i'), prefs.dark ? 'sun' : 'moon');
    show('lockNow', prefs.hasPassword);
    if (step === 1) edit(false);
    else drawRows();
  }
  function block(info = {}) {
    locked = true;
    if ($('locked').open) return;
    document.documentElement.classList.add('shielded');
    $('pw').value = $('apihash').value = $('apiid').value = '';
    for (const id of ['oldPw', 'newPw', 'repeatPw', 'unlockPw']) $(id).value = '';
    $('locked').showModal();
    text(
      'lockError',
      info.failed ? 'Windows 보호 데이터를 읽을 수 없습니다. 원래 Windows 계정을 확인하세요.' : '',
    );
    $('unlockPw').focus();
  }
  function opened(info) {
    if (info.locked) {
      block(info);
      return;
    }
    prefs = info;
    locked = false;
    lastTouch = Date.now();
    document.documentElement.classList.remove('shielded');
    if ($('locked').open) $('locked').close();
    if (!initialized) {
      initialized = true;
      go(1);
      poll();
      updateCenter();
    }
    skin();
  }
  $('locked').oncancel = (e) => e.preventDefault();
  $('unlockPw').onkeydown = (e) => {
    if (e.key === 'Enter' && !e.isComposing) $('unlock').click();
  };
  $('unlock').onclick = async () => {
    const password = $('unlockPw').value;
    $('unlockPw').value = '';
    $('unlock').disabled = true;
    try {
      opened(await api('unlock', { password }));
    } catch (e) {
      text('lockError', e.message);
      $('unlockPw').focus();
    } finally {
      $('unlock').disabled = false;
    }
  };
  $('lockNow').onclick = async () => {
    try {
      block(await api('lock'));
    } catch (e) {
      alertUser(e.message);
    }
  };
  async function start() {
    try {
      opened(await api('guard'));
    } catch (e) {
      block();
      text('lockError', '실행 창에 다시 연결하세요. ' + e.message);
      return;
    }
    for (const name of ['pointerdown', 'keydown', 'input', 'wheel', 'pointermove']) {
      document.addEventListener(
        name,
        (event) => {
          if (!event.isTrusted || locked || closed || !prefs.hasPassword) return;
          const now = Date.now();
          lastTouch = now;
          if (now - lastPing > 4000) {
            lastPing = now;
            api('active')
              .then((r) => {
                if (r.locked) block(r);
              })
              .catch(() => block());
          }
        },
        { passive: true },
      );
    }
    setInterval(() => {
      if (locked || closed || !prefs.hasPassword) return;
      if (Date.now() - lastTouch >= prefs.idle * 60000) {
        block();
        api('lock').catch(() => {});
      }
    }, 1000);
  }
  function pwControls() {
    const on = $('setPw').checked;
    show('pwOptions', on || prefs.hasPassword);
    show('oldWrap', prefs.hasPassword);
    for (const id of ['newWrap', 'repeatWrap', 'idleWrap']) show(id, on);
  }
  $('setPw').onchange = pwControls;
  $('settings').onclick = async () => {
    try {
      const p = await api('guard');
      if (p.locked) return block(p);
      prefs = p;
      $('maskNumbers').checked = p.mask;
      $('useDark').checked = p.dark;
      $('setPw').checked = p.hasPassword;
      $('idleMins').value = String(p.idle);
      $('keepDays').value = String(p.days);
      text('storedCount', p.history + '건 · 본문과 번호 원문 미보관');
      text(
        'storageHint',
        p.persistent
          ? '이 Windows 계정에 주소록, 저장한 문구와 중복 방지 기록을 암호화해 보관합니다.'
          : '이 환경에서는 종료 시 저장한 내용과 설정이 사라집니다.',
      );
      text('prefError', '');
      pwControls();
      $('protect').showModal();
    } catch (e) {
      alertUser(e.message);
    }
  };
  $('protect').onclose = () => {
    for (const key of ['oldPw', 'newPw', 'repeatPw']) $(key).value = '';
  };
  $('savePrefs').onclick = async () => {
    const password = $('newPw').value,
      on = $('setPw').checked;
    if (on && password !== $('repeatPw').value)
      return text('prefError', '새 비밀번호를 동일하게 입력하세요.');
    $('savePrefs').disabled = true;
    try {
      prefs = await api('preferences', {
        change: on !== prefs.hasPassword || (on && !!password),
        disable: !on,
        password,
        old: $('oldPw').value,
        mask: $('maskNumbers').checked,
        dark: $('useDark').checked,
        days: Number($('keepDays').value),
        idle: Number($('idleMins').value),
      });
      lastTouch = Date.now();
      skin();
      $('protect').close();
      alertUser('설정을 저장했습니다.');
    } catch (e) {
      text('prefError', e.message);
    } finally {
      $('savePrefs').disabled = false;
    }
  };
  $('eraseHistory').onclick = async () => {
    if (
      !(await ask(
        '보관 기록을 지울까요?',
        '다음 실행부터 기존 전송 건의 중복 여부를 확인할 수 없습니다. 현재 실행 중인 전송 방지 기록은 유지됩니다.',
        '삭제',
      ))
    )
      return;
    try {
      prefs = await api('erase_history', { confirm: true });
      text('storedCount', '보관 기록을 삭제했습니다.');
    } catch (e) {
      text('prefError', e.message);
    }
  };
  $('theme').onclick = async () => {
    if (model.job || busy) {
      prefs.dark = !prefs.dark;
      skin();
      return;
    }
    try {
      prefs = await api('preferences', {
        mask: prefs.mask,
        dark: !prefs.dark,
        idle: prefs.idle,
        days: prefs.days,
      });
      skin();
    } catch (e) {
      alertUser(e.message);
    }
  };
  function libraryError(box, msg) {
    let label = box.querySelector('.libraryError');
    if (!label) {
      label = node('p', '', 'lineError libraryError');
      label.setAttribute('role', 'alert');
      box.querySelector('.libraryBar').after(label);
    }
    label.textContent = msg;
  }
  function library(kind) {
    const group = kind === 'groups',
      box = $(group ? 'address' : 'templates'),
      input = $(group ? 'listName' : 'templateName'),
      target = $(group ? 'myGroups' : 'myTemplates');
    const warn = (msg) => libraryError(box, msg);
    async function load(name) {
      try {
        const { value } = await api('load_item', { kind, name });
        if (group) {
          list = value;
          const options = [...new Set(value.map((r) => r[5]).filter(Boolean))];
          $('selectTeam').replaceChildren(
            new Option('전체 · ' + value.length + '명', ''),
            ...options.map((g) => new Option(g, g)),
          );
          show('listChoice', true);
          $('loadTeam').scrollIntoView({ block: 'nearest' });
        } else {
          if ($('body').value.trim() && !(await ask('공통 문구를 바꿀까요?', value, '불러오기'))) return;
          emoji.assign($('body'), value);
          edit();
          box.close();
          $('body').focus();
        }
      } catch (e) {
        warn(e.message);
      }
    }
    function paint() {
      if (group) {
        list = null;
        show('listChoice', false);
      }
      target.replaceChildren();
      const names = group ? Object.keys(prefs.groups) : prefs.templates;
      if (!names.length) {
        target.append(node('p', group ? '저장한 명단이 없습니다.' : '저장한 문구가 없습니다.', 'fine'));
        return;
      }
      for (const name of names) {
        const row = node('div', undefined, 'row');
        const item = node(
          'button',
          name + (group ? ' · ' + prefs.groups[name] + '명' : ''),
          'pickSaved',
        );
        item.onclick = () => load(name);
        const del = node('button', undefined, 'icon');
        del.setAttribute('aria-label', name + ' 삭제');
        const ic = node('i');
        icon(ic, 'trash');
        del.append(ic);
        del.onclick = async () => {
          if (!(await ask('저장한 항목을 삭제할까요?', name, '삭제'))) return;
          try {
            prefs = await api('delete_item', { kind, name, confirm: true });
            paint();
          } catch (e) {
            warn(e.message);
          }
        };
        row.append(item, del);
        target.append(row);
      }
    }
    $(group ? 'saveList' : 'saveTemplate').onclick = async () => {
      const name = input.value.trim(),
        replace = group ? Object.hasOwn(prefs.groups, name) : prefs.templates.includes(name);
      if (!name) return warn('저장할 이름을 입력하세요.');
      if (replace && !(await ask('기존 항목을 바꿀까요?', name, '덮어쓰기'))) return;
      try {
        prefs = await api('save_item', {
          kind,
          name,
          replace,
          value: group ? grid.data() : $('body').value,
        });
        input.value = '';
        warn('');
        paint();
      } catch (e) {
        warn(e.message);
      }
    };
    $(group ? 'book' : 'presets').onclick = async () => {
      try {
        const p = await api('guard');
        if (p.locked) return block(p);
        prefs = p;
        input.value = '';
        warn('');
        paint();
        box.showModal();
      } catch (e) {
        alertUser(e.message);
      }
    };
    if (group)
      $('loadTeam').onclick = async () => {
        if (!list) return;
        const g = $('selectTeam').value;
        const rows = list.filter((r) => !g || r[5] === g);
        if (
          grid.data().length &&
          !(await ask('연락처를 교체할까요?', rows.length + '명으로 현재 표 전체를 교체합니다.', '교체'))
        )
          return;
        grid.set(rows);
        edit();
        box.close();
      };
  }
  return {
    start: () => {
      library('groups');
      library('templates');
      start();
    },
    blocked: () => locked,
    block,
    hide,
    remember,
    selection,
    buttons: controls,
    groups,
    meta,
    approval,
    consent,
    timing,
    file: () => attachment,
    setFile,
  };
}
