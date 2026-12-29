'use strict';
// Textareas use UTF-16 offsets. Track custom emoji separately from visible text,
// so ordinary emoji, typing, and pasting do not introduce formatting syntax.
function emojiTools() {
  const modal = $('emojiDialog'),
    tiles = $('emojiTiles'),
    search = $('emojiSearch');
  const common = $('body'),
    spans = new WeakMap(),
    thumbs = new Map();
  const groupNames = [
    '추천',
    '표정과 감정',
    '사람과 손짓',
    '동물과 자연',
    '음식과 음료',
    '여행과 장소',
    '활동',
    '물건',
    '기호',
    '깃발',
  ];
  const glyphs = ['⭐', '😀', '👋', '🐻', '🍎', '🚗', '⚽', '💡', '🔔', '🏁'];
  const quick = ['😊', '👍', '🙏', '❤️', '🎉'];
  const suggested = [
    ...quick,
    '👏',
    '🤝',
    '🙌',
    '🥰',
    '💪',
    '🙇',
    '😄',
    '😁',
    '🤣',
    '😅',
    '😉',
    '😍',
    '🤗',
    '😂',
    '🥹',
    '😢',
    '😌',
    '😎',
    '🤔',
    '👋',
    '👌',
    '✌️',
    '🫶',
    '💕',
    '💙',
    '💚',
    '💜',
    '💯',
    '✨',
    '🎂',
    '🎁',
    '🎊',
    '🎈',
    '💐',
    '🌹',
    '🌸',
    '☀️',
    '🍀',
    '☕',
    '📢',
    '📣',
    '🔔',
    '📌',
    '📍',
    '✅',
    '✔️',
    '⚠️',
    '📝',
    '🗓️',
    '⏰',
    '📞',
    '✉️',
    '💼',
    '🚧',
    '🏗️',
    '🚆',
    '🚢',
    '✈️',
    '🏆',
  ];
  const synonyms = {
    감사: ['🙏', '🙇', '💐', '🤝', '❤️', '😊'],
    고마워: ['🙏', '💐', '❤️'],
    축하: ['🎉', '🎂', '🎊', '🥳', '👏', '💐', '🎁'],
    확인: ['✅', '☑️', '👍', '👌', '✔️'],
    공지: ['📣', '📢', '📌', '🔔', '⚠️'],
    인사: ['👋', '🙇', '🤗', '🤝', '😊'],
    회의: ['🗓️', '⏰', '📌', '💼', '✍️'],
    화이팅: ['💪', '🙌', '👏', '🔥'],
    파이팅: ['💪', '🙌', '👏', '🔥'],
    사랑: ['❤️', '🥰', '😘', '💕', '🫶'],
    최고: ['👍', '👏', '💯'],
    웃음: ['😁', '😄', '😊', '😆', '🤣', '😂'],
  };
  const recent = [],
    directory = new Map();
  let catalog = null,
    loading = null,
    target = null,
    group = 0,
    tone = 0,
    seq = 0,
    mode = 'basic',
    packPage = 0,
    packPages = 0,
    undo = [];
  const get = (key) => spans.get(key) || [];
  function track(field, key = field) {
    field.emojiKey = key;
    let previous = field.value,
      range = null;
    field.addEventListener('beforeinput', () => {
      range = [field.selectionStart, field.selectionEnd];
    });
    field.addEventListener(
      'input',
      () => {
        const now = field.value;
        if (now !== previous && get(key).length) {
          let a = 0,
            b = previous.length,
            end = now.length;
          while (a < b && a < end && a < (range?.[0] ?? Infinity) && previous[a] === now[a]) a++;
          while (b > a && end > a && b > (range?.[1] ?? 0) && previous[b - 1] === now[end - 1]) {
            b--;
            end--;
          }
          // Backspace/delete with a collapsed selection can remove the prior grapheme.
          if (range && range[0] === range[1] && now.length < previous.length) {
            const cut = previous.length - now.length;
            const x = range[0];
            if (
              field.selectionStart === x - cut &&
              now === previous.slice(0, x - cut) + previous.slice(x)
            ) {
              a = x - cut;
              b = x;
            } else if (now === previous.slice(0, x) + previous.slice(x + cut)) {
              a = x;
              b = x + cut;
            }
          }
          shift(key, a, b, now.length - previous.length);
        }
        previous = now;
        range = null;
      },
      true,
    );
    field.syncEmoji = () => {
      previous = field.value;
      range = null;
    };
  }
  function shift(key, a, b, delta) {
    spans.set(
      key,
      get(key).flatMap(([start, alt, id]) => {
        if (start + alt.length <= a) return [[start, alt, id]];
        if (start >= b) return [[start + delta, alt, id]];
        return [];
      }),
    );
  }
  function assign(field, value, marks = []) {
    field.value = value;
    spans.set(field.emojiKey, marks);
    field.syncEmoji();
  }
  function insert(field, value, id) {
    if (!field?.isConnected || field.matches(':disabled') || closed || busy || model.job || step !== 1)
      return false;
    const a = field.selectionStart,
      b = field.selectionEnd,
      key = field.emojiKey;
    if (id && get(key).length >= 100) {
      text('emojiFeedback', '커스텀 이모티콘은 문구당 100개까지 넣을 수 있습니다.');
      return false;
    }
    if (modal.open) undo.push([field.value, get(key), a, b]);
    field.setRangeText(value, a, b, 'end');
    shift(key, a, b, value.length - (b - a));
    if (id)
      spans.set(
        key,
        [...get(key), [a, value, id]].sort((x, y) => x[0] - y[0]),
      );
    field.syncEmoji();
    field.dispatchEvent(new Event('input', { bubbles: true }));
    return true;
  }
  function data(rows) {
    const custom = {};
    function add(key, index, value) {
      const marks = get(key);
      if (!marks.length) return;
      const left = value.length - value.trimStart().length;
      custom[index] = marks.map(([pos, alt, id]) => [pos - left, alt, id]);
    }
    add(common, 0, common.value);
    rows.forEach((r, i) => add(r, i + 1, r[2]));
    return custom;
  }
  function rawPositions(value, marks = []) {
    const left = value.length - value.trimStart().length;
    return marks.map(([pos, alt, id]) => [pos + left, alt, id]);
  }
  function restore(key, marks = []) {
    spans.set(key, marks);
  }
  function render(el, source, marks = []) {
    if (!marks?.length) {
      el.textContent = source;
      return;
    }
    el.replaceChildren();
    let cursor = 0;
    for (const [at, alt, key] of marks) {
      if (at < cursor || source.slice(at, at + alt.length) !== alt) continue;
      const tile = node('span', alt, 'inTextEmoji');
      tile.title = '텔레그램 커스텀 이모티콘';
      const img = thumbs.get(key);
      if (img) {
        const pic = node('img');
        pic.alt = alt;
        pic.src = img;
        pic.onerror = () => tile.replaceChildren(alt);
        tile.replaceChildren(pic);
      }
      el.append(source.slice(cursor, at), tile);
      cursor = at + alt.length;
    }
    el.append(source.slice(cursor));
  }
  function updateSample() {
    const sample = $('emojiSample');
    $('emojiUndo').disabled = !undo.length;
    render(sample, target.value || '선택한 이모티콘이 여기에 표시됩니다.', get(target.emojiKey));
    sample.scrollTop = sample.scrollHeight;
    text('emojiFeedback', target.value.length.toLocaleString('ko-KR') + ' / 4,096');
    $('emojiFeedback').classList.toggle('warn', target.value.length > 4096);
  }
  function choose(cp, id) {
    if (!insert(target, cp, id)) return;
    if (!id) remember(cp);
    updateSample();
  }
  function remember(cp) {
    const i = recent.indexOf(cp);
    if (i >= 0) recent.splice(i, 1);
    recent.unshift(cp);
    recent.length = Math.min(8, recent.length);
  }
  function tile(cp, title, id, image, locked = false) {
    const b = node('button', cp, 'emojiTile');
    b.type = 'button';
    b.title = title;
    b.setAttribute('aria-label', title);
    if (image) {
      const img = node('img');
      img.src = image;
      img.alt = cp;
      img.onerror = () => b.replaceChildren(cp);
      b.replaceChildren(img);
    }
    b.disabled = locked;
    b.onclick = () => choose(cp, id);
    return b;
  }
  function normalized(s) {
    return s.toLowerCase().replace(/[\s\ufe0f]/g, '');
  }
  async function load() {
    if (!loading)
      loading = fetch('/emoji-data.json')
        .then((r) => {
          if (!r.ok) throw Error();
          return r.json();
        })
        .then((groups) => {
          catalog = groups.map((items, i) =>
            items.map(([cp, name, ko, en, variants = []]) => {
              const row = {
                cp,
                name,
                variants,
                words: normalized([cp, name, ko, en, groupNames[i + 1], ...variants].join(' ')),
              };
              directory.set(cp, row);
              for (const v of variants) directory.set(v, row);
              return row;
            }),
          );
        })
        .catch(() => {
          loading = null;
        });
    await loading;
  }
  function renderBasic() {
    if (mode !== 'basic') return;
    const query = normalized(search.value);
    const fragment = document.createDocumentFragment();
    const label = (s) => fragment.append(node('div', s, 'emojiSection'));
    function option(row, forced) {
      const cp =
        forced ||
        (tone && row.variants.length
          ? row.variants[(tone - 1) * (row.variants.length === 25 ? 6 : 1)]
          : row.cp);
      const b = tile(cp, row.name);
      if (row.variants.length) b.classList.add('variants');
      fragment.append(b);
    }
    function add(cp) {
      option(directory.get(cp) || { cp, name: cp, variants: [] }, cp);
    }
    for (const [i, b] of Array.from($('emojiGroups').children).entries())
      b.setAttribute('aria-pressed', !query && group === i);
    if (!catalog) {
      label('자주 쓰는 이모티콘');
      suggested.forEach(add);
    } else if (query) {
      const matches = new Map();
      for (const [word, values] of Object.entries(synonyms))
        if (query.includes(word) || word.includes(query))
          for (const cp of values) if (directory.has(cp)) matches.set(cp, directory.get(cp));
      for (const row of catalog.flat()) if (row.words.includes(query)) matches.set(row.cp, row);
      label(
        matches.size
          ? '검색 결과 · ' + matches.size + '개'
          : '검색 결과가 없습니다. 다른 단어로 찾아보세요.',
      );
      for (const row of matches.values())
        option(
          row,
          row.variants.find((v) => normalized(v) === query),
        );
    } else if (group) {
      label(groupNames[group]);
      for (const r of catalog[group - 1]) option(r);
    } else {
      if (recent.length) {
        label('최근 사용');
        recent.forEach(add);
      }
      label('자주 쓰는 이모티콘');
      for (const cp of suggested) option(directory.get(cp) || { cp, name: cp, variants: [] });
    }
    tiles.replaceChildren(fragment);
    tiles.scrollTop = 0;
  }
  function hint(message) {
    tiles.replaceChildren(node('p', message, 'packHint'));
  }
  async function page(n) {
    const rev = ++seq;
    packPage = n;
    hint('이모티콘을 불러오고 있습니다.');
    show('emojiPager', false);
    try {
      const res = await api('emoji_page', { pack: $('emojiPack').value, page: n });
      if (rev !== seq) return;
      packPages = res.pages;
      if (!res.items.length) {
        hint('사용할 수 있는 이모티콘이 없습니다.');
        return;
      }
      const fragment = document.createDocumentFragment();
      res.items.forEach(({ id, alt, image, enabled }, index) => {
        if (image && enabled) thumbs.set(id, image);
        const title = alt + ' · 팩 ' + (n * 18 + index + 1) + '번' + (enabled ? '' : ' · 프리미엄 전용');
        fragment.append(tile(alt, title, id, image, !enabled));
      });
      tiles.replaceChildren(fragment);
      tiles.scrollTop = 0;
      show('emojiPager', packPages > 1);
      text('emojiPage', n + 1 + ' / ' + packPages);
      $('packPrev').disabled = !n;
      $('packNext').disabled = n + 1 >= packPages;
    } catch (e) {
      if (rev === seq) hint(e.message);
    }
  }
  async function packs() {
    const rev = ++seq;
    show('emojiPack', false);
    show('emojiPager', false);
    if (model.auth !== 'on') {
      hint('계정을 연결하면 내 텔레그램에 추가한 커스텀 이모티콘 팩을 여기서 선택할 수 있습니다.');
      const b = node('button', '계정 연결', 'outline');
      b.id = 'emojiLogin';
      b.onclick = () => {
        modal.close();
        $('account').click();
      };
      tiles.append(b);
      return;
    }
    hint('내 텔레그램 팩을 확인하고 있습니다.');
    try {
      const { packs } = await api('emoji_packs');
      if (rev !== seq) return;
      if (!packs.length) {
        hint('추가한 커스텀 이모티콘 팩이 없습니다. 텔레그램 앱에서 팩을 먼저 추가하세요.');
        return;
      }
      $('emojiPack').replaceChildren(...packs.map(([key, title]) => new Option(title, key)));
      show('emojiPack', true);
      page(0);
    } catch (e) {
      if (rev === seq) hint(e.message);
    }
  }
  function switchMode(next) {
    mode = next;
    seq++;
    const basic = mode === 'basic';
    show('emojiFilters', basic);
    show('telegramFilters', !basic);
    $('emojiBasic').setAttribute('aria-pressed', basic);
    $('emojiTelegram').setAttribute('aria-pressed', !basic);
    tiles.classList.toggle('customTiles', !basic);
    if (basic) {
      renderBasic();
      search.focus();
      load().then(renderBasic);
    } else packs();
  }
  function open(field, label) {
    target = field;
    undo = [];
    group = 0;
    search.value = '';
    text('emojiTarget', label);
    modal.showModal();
    updateSample();
    switchMode('basic');
  }
  function attach(field, row, index) {
    track(field, row);
    const b = node('button', undefined, 'icon rowEmoji');
    const face = node('i');
    icon(face, 'smile');
    b.append(face);
    b.title = index + 1 + '행 이모티콘';
    b.setAttribute('aria-label', b.title);
    b.setAttribute('aria-haspopup', 'dialog');
    b.onclick = () => {
      field.focus({ preventScroll: true });
      open(field, index + 1 + '행 · 개별 문구');
    };
    return b;
  }
  function disconnect() {
    thumbs.clear();
    $('emojiPack').replaceChildren();
    if (modal.open && mode === 'telegram') switchMode('basic');
  }
  track(common);
  quick.forEach((cp) => {
    const b = node('button', cp, 'quickEmoji');
    b.title = cp + ' 삽입';
    b.setAttribute('aria-label', b.title);
    b.onclick = () => {
      if (insert(common, cp)) remember(cp);
      common.focus();
    };
    $('emojiQuick').append(b);
  });
  glyphs.forEach((cp, i) => {
    const b = node('button', cp);
    b.title = groupNames[i];
    b.setAttribute('aria-label', b.title);
    b.onclick = () => {
      group = i;
      search.value = '';
      renderBasic();
    };
    $('emojiGroups').append(b);
  });
  $('emoticons').onclick = () => open(common, '공통 메시지');
  $('emojiBasic').onclick = () => switchMode('basic');
  $('emojiTelegram').onclick = () => {
    if (mode !== 'telegram') switchMode('telegram');
  };
  $('emojiPack').onchange = () => page(0);
  $('packPrev').onclick = () => page(packPage - 1);
  $('packNext').onclick = () => page(packPage + 1);
  $('emojiTone').onchange = (e) => {
    tone = Number(e.target.value);
    renderBasic();
  };
  search.oninput = renderBasic;
  $('emojiUndo').onclick = () => {
    if (!undo.length) return;
    const [v, marks, a, b] = undo.pop();
    assign(target, v, marks);
    target.setSelectionRange(a, b);
    target.dispatchEvent(new Event('input', { bubbles: true }));
    updateSample();
  };
  modal.onclose = () => {
    if (modal.open) return;
    seq++;
    undo = [];
    tiles.replaceChildren();
    $('emojiSample').replaceChildren();
    search.value = '';
    if (!document.querySelector('dialog[open]') && target?.isConnected)
      target.focus({ preventScroll: true });
    target = null;
  };
  return { attach, restore, rawPositions, assign, data, insert, render, disconnect, get };
}
