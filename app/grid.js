'use strict';
// Only render the current page, even when an Excel file contains 10,000 rows.
function contactTable() {
  const blank = () => ['', '', '', '', '', '', ''];
  const cols = [0, 1, 2, 3, 4, 5, 6];
  const labels = ['이름', '전화번호', '개별 문구', '회사명', '직급', '그룹', '방식'];
  const asRow = (values) => Object.assign(blank(), values);
  const filled = (row) => row.slice(0, 6).some((cell) => cell.trim());
  const pageSize = 50,
    minimum = 5,
    limit = 10000;
  const root = $('contacts');
  let rows = [],
    offset = 0,
    active = 0,
    issues = new Map();
  const indexes = () => rows.map((row, i) => (filled(row) ? i : -1)).filter((i) => i >= 0);
  const data = () => rows.filter(filled);
  function cell(i, j) {
    return root.querySelector('[data-row="' + i + '"] [data-col="' + j + '"]');
  }
  function focus(i, j) {
    if (i < 0 || i >= rows.length) return;
    const page = Math.floor(i / pageSize) * pageSize;
    if (page !== offset) {
      offset = page;
      paint();
    }
    const input = cell(i, j);
    input.focus({ preventScroll: true });
    input.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  }
  function select(i) {
    active = i;
    const n = indexes().indexOf(i);
    if (n >= 0 && n !== draftIndex) {
      draftIndex = n;
      edit(false);
    }
    highlight();
  }
  function highlight() {
    for (const tr of root.children) tr.classList.toggle('picked', +tr.dataset.row === active);
  }
  function preview(i) {
    const addr = indexes()[i];
    if (addr === undefined) return;
    active = addr;
    if (!cell(addr, 0)) {
      offset = Math.floor(addr / pageSize) * pageSize;
      paint();
    }
    highlight();
    cell(addr, 0).scrollIntoView({ block: 'nearest', inline: 'nearest' });
  }
  function badges() {
    for (const tr of root.children) {
      const i = +tr.dataset.row,
        issue = issues.get(i);
      const status = tr.querySelector('.rowState');
      const kind = issue
        ? issue[0] === '중복 제외'
          ? 'duplicate'
          : 'invalid'
        : filled(rows[i])
          ? 'normal'
          : '';
      status.className = 'rowState ' + kind;
      status.textContent = { duplicate: '중복', invalid: '오류', normal: '정상' }[kind] || '–';
      status.title = issue?.[1] || '';
      tr.classList.toggle('problem', !!issue);
    }
  }
  function validate(d) {
    const ids = indexes();
    issues = new Map((d.issues || []).map(([n, state, note]) => [ids[n], [state, note]]));
    if (d.errors != null) badges();
    text('validCount', d.ready || 0);
    text('dupCount', d.repeated || 0);
    text('badCount', d.errors || 0);
    $('toDup').disabled = !d.repeated;
    $('toBad').disabled = !d.errors;
  }
  function findIssue(kind) {
    const group = [...issues.keys()].filter((k) => issues.get(k)[0] === kind);
    if (!group.length) return;
    const i = group.find((i) => i > active) ?? group[0];
    focus(i, 1);
    alertUser(issues.get(i)[1]);
  }
  $('toDup').onclick = () => findIssue('중복 제외');
  $('toBad').onclick = () => findIssue('입력 오류');
  function changed(i) {
    active = i;
    const ids = indexes();
    draftIndex = Math.max(0, ids.indexOf(i));
    text('rcount', ids.length + '명');
    issues.clear();
    for (const status of root.querySelectorAll('.rowState')) {
      status.className = 'rowState';
      status.textContent = '–';
      status.title = '';
    }
    highlight();
    edit();
  }
  function paint() {
    while (rows.length < minimum) rows.push(blank());
    offset = Math.min(offset, Math.floor((rows.length - 1) / pageSize) * pageSize);
    const fragment = document.createDocumentFragment();
    for (let i = offset; i < Math.min(offset + pageSize, rows.length); i++) {
      const row = rows[i],
        tr = node('tr');
      tr.dataset.row = i;
      tr.append(node('td', i + 1, 'serial'));
      cols.forEach((j) => {
        const label = labels[j];
        const td = node('td'),
          field = node(j === 2 ? 'textarea' : j === 6 ? 'select' : 'input');
        if (j === 6) {
          for (const mode of ['자동', '추가', '대체'])
            field.add(new Option(mode, mode === '자동' ? '' : mode));
          field.title = '자동 방식은 이모티콘만 있으면 공통 문구에 추가합니다. 글이 있으면 대체합니다.';
          if (row[j] === '자동') row[j] = '';
          if (row[j] && !['추가', '대체'].includes(row[j])) field.add(new Option('확인', row[j]));
        }
        field.dataset.col = j;
        field.autocomplete = 'off';
        field.spellcheck = false;
        field.setAttribute('aria-label', i + 1 + '행 ' + label);
        if (j === 1) {
          field.type = 'tel';
          td.className = 'phoneCell';
          td.dataset.safe = desk.hide(row[j], true);
        }
        if (j === 2) field.rows = 1;
        field.value = row[j];
        if (i === 0 && j !== 6)
          field.placeholder = ['이름', '010-0000-0000', '공통 문구 사용', '회사명', '직급', '그룹'][j];
        field.onfocus = () => select(i);
        field.oninput = () => {
          row[j] = field.value;
          if (j === 1) td.dataset.safe = desk.hide(row[j], true);
          changed(i);
        };
        field.onpaste = (e) => {
          const t = e.clipboardData.getData('text/plain');
          // Individual text may itself contain commas or newlines.
          if (j === 2 || j === 6) return;
          if (!/[\r\n\t,]/.test(t) && !(j === 0 && /\d[\d .()-]{7,}$/.test(t))) return;
          e.preventDefault();
          paste(t, i, j);
        };
        field.onkeydown = (e) => {
          if (e.isComposing || e.keyCode === 229 || e.altKey || e.ctrlKey || e.metaKey) return;
          if (j === 6 && e.key !== 'Tab') return;
          if (e.key === 'Enter' && !(j === 2 && e.shiftKey)) {
            e.preventDefault();
            const next = i + (e.shiftKey ? -1 : 1);
            if (next === rows.length) append(j);
            else focus(next, j);
          } else if (e.key === 'Tab') {
            const next = i * cols.length + cols.indexOf(j) + (e.shiftKey ? -1 : 1);
            if (next >= 0 && next < rows.length * cols.length) {
              e.preventDefault();
              focus(Math.floor(next / cols.length), cols[next % cols.length]);
            }
          } else if (j !== 2 && (e.key === 'ArrowUp' || e.key === 'ArrowDown')) {
            e.preventDefault();
            focus(i + (e.key === 'ArrowUp' ? -1 : 1), j);
          }
        };
        td.append(field);
        if (j === 2) {
          td.className = 'individual';
          td.append(emoji.attach(field, row, i));
        }
        tr.append(td);
      });
      const status = node('td'),
        del = node('td'),
        b = node('button', undefined, 'icon remove'),
        x = node('i');
      status.append(node('span', '–', 'rowState'));
      icon(x, 'trash');
      b.append(x);
      b.title = i + 1 + '행 삭제';
      b.setAttribute('aria-label', b.title);
      b.onclick = async () => {
        if (
          filled(row) &&
          !(await ask(
            '연락처를 삭제할까요?',
            (row[0] || '이름 없음') + ' · ' + desk.hide(row[1]) + ' 행을 지웁니다.',
            '행 삭제',
          ))
        )
          return;
        rows.splice(i, 1);
        issues.clear();
        paint();
        changed(Math.min(i, rows.length - 1));
      };
      del.append(b);
      tr.append(status, del);
      tr.onclick = (e) => {
        if (e.target.closest('button,textarea,input')) return;
        const issue = issues.get(i);
        focus(i, 1);
        if (issue) alertUser(issue[1]);
      };
      fragment.append(tr);
    }
    root.replaceChildren(fragment);
    highlight();
    badges();
    show('gridPage', rows.length > pageSize);
    text('gridPages', 1 + offset / pageSize + ' / ' + Math.ceil(rows.length / pageSize));
    $('gridBack').disabled = offset === 0;
    $('gridNext').disabled = offset + pageSize >= rows.length;
    $('gridScroll').scrollTop = 0;
    $('gridScroll').scrollLeft = 0;
  }
  function append(j = 0) {
    if (rows.length >= limit) return alertUser('최대 10,000행까지 입력할 수 있습니다.');
    rows.push(blank());
    offset = Math.floor((rows.length - 1) / pageSize) * pageSize;
    paint();
    focus(rows.length - 1, j);
  }
  function set(values, custom = {}) {
    rows = Array.isArray(values) ? values.map(asRow) : [];
    rows.forEach((row, i) => emoji.restore(row, emoji.rawPositions(row[2], custom?.[i + 1])));
    issues.clear();
    active = offset = draftIndex = 0;
    paint();
  }
  async function paste(t, start, col, bulk = false) {
    if (!t.trim() || busy || model.job || closed) return;
    const rev = draftRev;
    try {
      const { cells } = await api('paste', { text: t });
      if (!cells.length) throw Error('붙여넣을 연락처가 없습니다.');
      if (start + cells.length > limit) throw Error('한 번에 10,000행까지 입력할 수 있습니다.');
      if (rev !== draftRev || step !== 1 || busy || model.job)
        throw Error('표가 바뀌었습니다. 다시 붙여넣어 주세요.');
      const singleColumn = !/[\t,]/.test(t) && cells.every((r) => !r[0] && !r[2]);
      const names = !bulk && singleColumn && col === 0 && cells.every((r) => !/[0-9]/.test(r[1]));
      const updates = cells.map((r, k) => {
        if (!singleColumn || bulk) return asRow(r);
        const merged = (rows[start + k] || blank()).slice();
        merged[col >= 3 ? col : names ? 0 : 1] = r[1];
        if (rows[start + k]) emoji.restore(merged, emoji.get(rows[start + k]));
        return merged;
      });
      if (bulk) $('bulkDialog').close();
      const conflict = updates.some((r, k) => rows[start + k]?.some((v, j) => v.trim() && r[j] !== v));
      if (
        conflict &&
        !(await ask(
          '입력한 내용을 바꿀까요?',
          start + 1 + '행부터 ' + cells.length + '개 행에 붙여넣습니다. 기존 값이 바뀌는 칸이 있습니다.',
          '붙여넣기',
        ))
      )
        return;
      updates.forEach((r, k) => {
        rows[start + k] = r;
      });
      offset = Math.floor(start / pageSize) * pageSize;
      issues.clear();
      paint();
      changed(start);
      focus(start, names ? 0 : 1);
      alertUser(cells.length + '개 행을 붙여넣었습니다.');
    } catch (e) {
      if ($('bulkDialog').open) text('pasteError', e.message);
      else alertUser(e.message);
    }
  }
  $('paste').onclick = () => {
    $('pasteArea').value = '';
    text('pasteError', '');
    $('bulkDialog').showModal();
  };
  $('applyPaste').onclick = () => {
    const t = $('pasteArea').value;
    if (!t.trim()) return text('pasteError', '먼저 연락처를 붙여넣으세요.');
    paste(t, (indexes().at(-1) ?? -1) + 1, 0, true);
  };
  $('bulkDialog').onclose = () => {
    $('pasteArea').value = '';
  };
  $('addRow').onclick = () => append();
  $('gridBack').onclick = () => {
    offset -= pageSize;
    paint();
  };
  $('gridNext').onclick = () => {
    offset += pageSize;
    paint();
  };
  set([]);
  return { data, set, focus, preview, validate };
}
