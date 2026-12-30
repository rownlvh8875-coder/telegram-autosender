'use strict';

function updateCenter() {
  const dlg = $('updateDialog');
  let checking = false,
    installing = false,
    data = null;
  const status = (msg, error = false) => {
    text('updateStatus', msg);
    $('updateStatus').classList.toggle('warn', error);
  };
  function controls() {
    $('closeUpdates').disabled = installing;
    for (const id of ['checkUpdates', 'installUpdate']) $(id).disabled = checking || installing;
    if (!data) return;
    $('autoCheck').disabled = !data.portable || installing;
    show('installUpdate', data.available && data.portable);
    $('checkUpdates').className = data.available && data.portable ? 'outline' : 'primary';
    text('checkUpdates', checking ? '확인 중…' : data.available ? '다시 확인' : '최신 버전 확인');
    $('updates').classList.toggle('available', !!data.available);
    $('updates').title = data.available ? '새 버전 ' + data.available : '프로그램 업데이트';
    $('updates').querySelector('span').textContent = data.available ? '새 버전' : '업데이트';
  }
  function render(info, checked = false) {
    data = info;
    text('versionText', '현재 버전 ' + info.current);
    $('autoCheck').checked = info.automatic;
    if (!info.portable)
      text('updateHint', '소스 실행 중에는 버전 확인만 가능합니다. Windows EXE에서 설치할 수 있습니다.');
    if (info.available) status('새 버전 ' + info.available + '을 사용할 수 있습니다.');
    else status(checked ? '최신 버전을 사용 중입니다.' : 'GitHub 최신 릴리스를 확인하세요.');
    controls();
  }
  async function check(background = false) {
    if (checking || installing || model.job || closed || !data) return;
    checking = true;
    controls();
    status('GitHub에서 최신 버전을 확인하고 있습니다.');
    try {
      const result = await api('update_check');
      render(result, true);
      if (background && result.available)
        alertUser('새 버전 ' + result.available + '이 있습니다. 업데이트 메뉴에서 설치하세요.');
    } catch (e) {
      data.available = '';
      status(e.message, true);
    } finally {
      checking = false;
      controls();
    }
  }
  $('updates').onclick = async () => {
    dlg.showModal();
    if (!data) {
      try {
        render(await api('update_status'));
      } catch (e) {
        status(e.message, true);
      }
    }
  };
  dlg.oncancel = (e) => {
    if (installing) e.preventDefault();
  };
  $('checkUpdates').onclick = () => check();
  $('autoCheck').onchange = async () => {
    try {
      const r = await api('update_settings', { auto: $('autoCheck').checked });
      data.automatic = r.automatic;
      $('autoCheck').checked = r.automatic;
    } catch (e) {
      $('autoCheck').checked = data.automatic;
      status(e.message, true);
    }
  };
  $('installUpdate').onclick = async () => {
    if (!data?.available || !data.portable || checking || installing || model.job || busy) return;
    const version = data.available,
      tag = model.tag;
    if (
      !(await ask(
        version + '을 설치하고 다시 시작할까요?',
        '모든 창의 작성 중인 명단과 메시지, 전송 결과는 사라집니다. 필요한 자료는 먼저 저장하세요.\n\nGitHub에서 실행 파일을 내려받아 SHA-256을 검사하고 기존 파일을 같은 폴더에 백업합니다.',
        '설치 후 다시 시작',
      ))
    )
      return;
    if (busy || model.job) return status('진행 중인 작업을 먼저 마치세요.', true);
    busy = installing = true;
    lastPoll++;
    clearTimeout(pollTimer);
    buttons();
    controls();
    status('실행 파일을 내려받아 확인 중입니다. 잠시 기다려 주세요.');
    try {
      await api('update_install', { version, confirm: true, tag });
      closed = true;
      sessionStorage.removeItem('key');
      dlg.close();
      document.body.replaceChildren(
        node('h2', version + ' 설치 완료 · 새 창이 열리면 이 탭을 닫으세요.', 'shell heading'),
      );
    } catch (e) {
      busy = installing = false;
      buttons();
      controls();
      status(e.message, true);
      poll();
    }
  };
  api('update_status')
    .then((info) => {
      render(info);
      if (info.automatic) check(true);
    })
    .catch((e) => status(e.message, true));
}
