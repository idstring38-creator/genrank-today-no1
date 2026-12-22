/* 오늘의 1위 — 게임 동작 (바닐라 JS, 의존성 없음)
   정적 HTML로 먼저 그려 둔 화면을 이어받아, 오늘 날짜 문제 선택·입력 판정·힌트·결과·공유·기록·
   갈림 지수 게이지·결과 액션 허브·모드별 연습·찾아보기 검색·오류/느린 응답 안내를 처리한다. */
(function () {
  'use strict';

  var PAGE = window.__PAGE__ || { type: 'static', root: '' };
  var ROOT = typeof PAGE.root === 'string' ? PAGE.root : './';
  var META = PAGE.meta || {};
  var LS_KEY = 'genrank-top1-v1';
  var MAX_TRIES = 5;
  var HINT_TAGS = ['힌트 1 · 초성', '힌트 2 · AI 의견 일치도', '힌트 3 · 언급률·카테고리', '힌트 4 · AI 6곳 답변 패턴'];
  var HINT_LOCKS = ['첫 오답 뒤 열려요', '두 번째 오답 뒤 열려요', '세 번째 오답 뒤 열려요', '네 번째 오답 뒤 열려요'];
  var HINT_KEYS = ['initial', 'agreement', 'stats', 'pattern'];
  var MODE_TEXT = {
    all: '전체 질문',
    reversal: '반전 질문(질문 1위 ≠ 카테고리 4주 종합 1위)',
    split: '갈림 심한 질문(갈림 지수 50 이상)',
    unanimous: '만장일치 질문(AI 6곳이 같은 1위)',
    zero: 'AI 0곳 지목 질문(이번 주 지목 0곳인데 4주 언급 1위)'
  };

  var STORAGE_OK = true;

  function $(sel, el) { return (el || document).querySelector(sel); }
  function $$(sel, el) { return Array.prototype.slice.call((el || document).querySelectorAll(sel)); }

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function norm(s) {
    return String(s || '').normalize('NFKC').toLowerCase()
      .replace(/[\s\(\)\[\]{}·.,\-_/&+'\u2019"“”:;!?~]/g, '');
  }
  function kstDate(offsetDays) {
    var d = new Date(Date.now() + 9 * 3600 * 1000);
    if (offsetDays) d.setUTCDate(d.getUTCDate() + offsetDays);
    return d.toISOString().slice(0, 10);
  }
  function addDays(dateStr, n) {
    var d = new Date(dateStr + 'T00:00:00Z');
    d.setUTCDate(d.getUTCDate() + n);
    return d.toISOString().slice(0, 10);
  }
  function fmt1(x) {
    if (x == null || isNaN(Number(x))) return '-';
    return Number(x).toFixed(1);
  }
  function reduceMotion() {
    return window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  }

  /* ---------------------------------------------------------------- */
  /* Storage + 안내 (저장소를 쓸 수 없을 때 조용히 죽지 않고 알린다)      */
  /* ---------------------------------------------------------------- */

  function storageTest() {
    try {
      var k = '__genrank_probe__';
      window.localStorage.setItem(k, '1');
      window.localStorage.removeItem(k);
      return true;
    } catch (e) { return false; }
  }
  function showStorageNote() {
    var el = $('#storage-note');
    if (!el) return;
    el.hidden = false;
    el.textContent = '이 브라우저에서는 기록이 저장되지 않아요 (시크릿 모드이거나 저장 공간이 가득 찼어요). 게임은 그대로 할 수 있지만 연속 일수·점수는 남지 않습니다.';
  }
  function defaultState() {
    return { v: 1, games: {}, stats: { played: 0, wins: 0, streak: 0, maxStreak: 0, totalScore: 0, lastWinDate: null } };
  }
  function loadState() {
    if (!STORAGE_OK) return defaultState();
    try {
      var raw = window.localStorage.getItem(LS_KEY);
      if (raw) {
        var s = JSON.parse(raw);
        if (s && s.v === 1) {
          s.games = s.games || {};
          s.stats = Object.assign(defaultState().stats, s.stats || {});
          return s;
        }
      }
    } catch (e) { /* 저장소를 쓸 수 없으면 기록 없이 동작 */ }
    return defaultState();
  }
  function saveState(st) {
    if (!STORAGE_OK) return;
    try { window.localStorage.setItem(LS_KEY, JSON.stringify(st)); }
    catch (e) { STORAGE_OK = false; showStorageNote(); }
  }

  function renderHeaderStats() {
    var el = $('#header-stats');
    if (!el) return;
    var s = loadState().stats;
    if (!s.played) { el.innerHTML = ''; renderHomeReturn(); return; }
    el.innerHTML = '연속 <strong>' + esc(s.streak) + '일</strong> · 누적 <strong>' + Number(s.totalScore || 0).toLocaleString() + '점</strong>' +
      '<br><span>' + esc(s.wins) + '/' + esc(s.played) + '승</span>';
    renderHomeReturn();
  }

  /* v4: 첫 화면 「매일 다시 오는 이유」 — 다음 문제 카운트다운 · 내 연속 기록 */
  function renderHomeReturn() {
    var cd = document.getElementById('next-countdown');
    if (cd) {
      var kst = new Date(Date.now() + 9 * 3600 * 1000);
      var nextMid = Date.UTC(kst.getUTCFullYear(), kst.getUTCMonth(), kst.getUTCDate() + 1) - 9 * 3600 * 1000;
      var tick = function () {
        var ms = nextMid - Date.now();
        if (ms <= 0) { cd.textContent = '새 문제가 열렸어요 — 새로고침'; return; }
        var sec = Math.floor(ms / 1000), h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), r = sec % 60;
        cd.textContent = h + '시간 ' + (m < 10 ? '0' : '') + m + '분 ' + (r < 10 ? '0' : '') + r + '초 뒤 새 문제';
      };
      tick();
      if (window.__homeCdTimer) window.clearInterval(window.__homeCdTimer);
      window.__homeCdTimer = window.setInterval(tick, 1000);
    }
    var stEl = document.getElementById('home-streak');
    if (stEl) {
      var st = loadState().stats;
      if (st && st.played) {
        stEl.innerHTML = '내 연속 <strong>' + esc(st.streak) + '일</strong> · 누적 <strong>' + Number(st.totalScore || 0).toLocaleString() + '점</strong> · ' + esc(st.wins) + '/' + esc(st.played) + '승' + (st.streak ? ' — 내일도 이어가기' : ' — 오늘 다시 시작');
      } else {
        stEl.textContent = '아직 기록 없음 — 오늘 풀면 연속 1일 시작';
      }
    }
  }

  /* ---------------------------------------------------------------- */
  /* 데이터 로딩: 느린 응답 · 오류 안내 배너 (재시도 버튼)                */
  /* ---------------------------------------------------------------- */

  function showBanner(kind, text, retryFn) {
    var el = $('#data-banner');
    if (!el) return;
    el.hidden = false;
    el.className = 'data-banner' + (kind === 'loading' ? ' is-loading' : '');
    el.innerHTML = '<span class="banner-text">' + text + '</span>' +
      (retryFn ? '<button class="btn-secondary" type="button" id="banner-retry">다시 시도</button>' : '');
    if (retryFn) {
      var b = $('#banner-retry', el);
      if (b) b.addEventListener('click', function () { hideBanner(); retryFn(); });
    }
  }
  function hideBanner() {
    var el = $('#data-banner');
    if (el) { el.hidden = true; el.innerHTML = ''; }
  }

  function fetchJSON(url, timeoutMs) {
    return new Promise(function (resolve, reject) {
      var done = false;
      var ctrl = (typeof AbortController !== 'undefined') ? new AbortController() : null;
      var timer = window.setTimeout(function () {
        if (done) return;
        done = true;
        if (ctrl) { try { ctrl.abort(); } catch (e) { /* ignore */ } }
        reject(new Error('timeout'));
      }, timeoutMs || 9000);
      fetch(url, { cache: 'no-cache', signal: ctrl ? ctrl.signal : undefined }).then(function (res) {
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.json();
      }).then(function (data) {
        if (done) return;
        done = true;
        window.clearTimeout(timer);
        resolve(data);
      }).catch(function (err) {
        if (done) return;
        done = true;
        window.clearTimeout(timer);
        reject(err);
      });
    });
  }

  function showDataError(retryFn, what) {
    showBanner('error',
      '<strong>' + (what || '문제 데이터') + '를 불러오지 못했어요.</strong> ' +
      '첫 화면에 내장된 내용으로 게임은 그대로 진행됩니다. 인터넷 연결을 확인하고 다시 시도해 주세요.',
      retryFn);
  }

  function loadPuzzles(retryFn) {
    var slowTimer = window.setTimeout(function () {
      showBanner('loading', '<strong>문제 데이터를 불러오는 중이에요.</strong> 연결이 느려지고 있어요. 잠시만 기다려 주세요 — 아래 첫 화면의 문제는 그대로 풀 수 있어요.');
    }, 2200);
    return fetchJSON(ROOT + 'data/puzzles.json', 9000).then(function (data) {
      window.clearTimeout(slowTimer);
      if (!data || !data.puzzles || !data.puzzles.length) throw new Error('empty');
      hideBanner();
      PAGE.entityIndex = (data.meta && data.meta.entity_index) || PAGE.entityIndex;
      return data;
    }).catch(function (err) {
      window.clearTimeout(slowTimer);
      showDataError(retryFn, '문제 데이터');
      throw err;
    });
  }

  function entityList() {
    var raw = PAGE.entityIndex || [];
    var out = [];
    for (var i = 0; i < raw.length; i++) {
      var n = norm(raw[i]);
      if (n.length >= 2) out.push({ name: raw[i], n: n });
    }
    return out;
  }

  /* ---------------------------------------------------------------- */
  /* AI 합의도 · 갈림 지수 (Disagreement Index) — p.models에서 계산      */
  /* ---------------------------------------------------------------- */

  function diBand(di) {
    if (di <= 0) return '만장일치';
    if (di <= 30) return '거의 한목소리';
    if (di <= 55) return '의견 갈림';
    return '크게 갈림';
  }
  function computeDi(p) {
    var ok = (p.models || []).filter(function (m) { return m.status === 'ok'; });
    var tot = 0;
    ok.forEach(function (m) { tot += Number(m.weight_pct || 0); });
    if (!tot) return { di: 0, band: '만장일치', distribution: [], top1Answer: (p.agreement && p.agreement.top1_answer) || 0 };
    var by = {}, order = [];
    ok.forEach(function (m) {
      var name = (m.pick && m.pick.name) || '응답 없음';
      if (!by[name]) { by[name] = { name: name, weight: 0, models: [], isAnswer: false }; order.push(name); }
      by[name].weight += Number(m.weight_pct || 0);
      by[name].models.push(m.name);
      if ((m.pick && m.pick.is_answer) || (p.answer && name === p.answer.display_name)) by[name].isAnswer = true;
    });
    var dist = order.map(function (k) { return by[k]; }).sort(function (a, b) {
      return b.weight - a.weight || (a.name < b.name ? -1 : 1);
    });
    dist.forEach(function (d) { d.pct = Math.round(d.weight / tot * 1000) / 10; });
    var di = Math.round((100 - dist[0].weight / tot * 100) * 10) / 10;
    return { di: di, band: diBand(di), distribution: dist, top1Answer: (p.agreement && p.agreement.top1_answer) || 0 };
  }
  function diGaugeHTML(info) {
    var di = info.di, band = info.band;
    var w = Math.max(0, Math.min(100, di));
    return '<figure class="di-gauge" id="di-gauge" data-di="' + esc(di) + '" data-band="' + esc(band) + '">' +
      '<figcaption class="di-cap">' +
        '<span class="di-label">AI 합의도 예고 <span class="di-sep">·</span> 갈림 지수</span>' +
        '<span class="di-read"><strong class="di-num">' + esc(di) + '</strong><span class="di-of">/100</span><span class="di-band">' + esc(band) + '</span></span>' +
      '</figcaption>' +
      '<div class="di-track" role="img" aria-label="갈림 지수 ' + esc(di) + ', ' + esc(band) + '"><span class="di-fill" style="width:' + w + '%"></span><span class="di-tick" aria-hidden="true"></span></div>' +
      '<p class="di-scale"><span>0 만장일치</span><span>50 반반</span><span>100 여섯 갈래</span></p>' +
      '<p class="di-hint">AI 6곳의 이번 주 1위가 얼마나 갈렸는지 미리 보여 줍니다. 정답을 맞히면 6곳의 분포와 각자 고른 이유가 열립니다.</p>' +
    '</figure>';
  }
  function diResultHTML(p) {
    var info = computeDi(p);
    var rows = info.distribution.map(function (r) {
      return '<li class="di-dist-row' + (r.isAnswer ? ' is-answer' : '') + '">' +
        '<span class="di-dist-name">' + esc(r.name) + '</span>' +
        '<span class="di-dist-bar"><span style="width:' + r.pct + '%"></span></span>' +
        '<span class="di-dist-pct">' + r.pct + '%</span>' +
        '<span class="di-dist-models">' + esc(r.models.join(', ')) + '</span></li>';
    }).join('');
    var keep = '';
    if (info.top1Answer === 0) keep = ' <strong>이번 주에는 어느 AI도 이 이름을 1위로 꼽지 않았습니다.</strong>';
    else if (info.top1Answer === 6) keep = ' <strong>6곳 모두 이 이름을 1위로 꼽았습니다.</strong>';
    return '<div class="di-result">' +
      '<div class="di-result-score"><strong>' + esc(info.di) + '</strong><span>/100</span><em>' + esc(info.band) + '</em></div>' +
      '<ol class="di-dist">' + rows + '</ol>' +
      '</div>' +
      '<p class="di-note">갈림 지수 = 100 − (가장 많이 지목된 이름에 쏠린 가중치 비율). 0이면 만장일치, 100이면 6곳이 모두 다른 이름을 꼽았습니다. AI 6곳 중 <strong>' + info.top1Answer + '곳</strong>이 이 질문의 1위(정답)를 1위로 꼽았습니다.' + keep + ((p.links && p.links.question) ? ' <a class="src-link" href="' + esc(p.links.question) + '" target="_blank" rel="noopener">GenRank 질문 원문에서 6곳 답변 보기 ↗</a>' : '') + '</p>';
  }
  function diReasonsHTML(p) {
    var items = (p.models || []).filter(function (m) { return m.status === 'ok'; }).map(function (m) {
      var ex = String(m.excerpt || '').trim();
      if (ex.length > 92) ex = ex.slice(0, 90).replace(/\s+$/, '') + '…';
      var pick = (m.pick && m.pick.name) || '-';
      return '<li><span class="di-reason-model">' + esc(m.name) + '</span> <span class="di-reason-arrow" aria-hidden="true">→</span> <strong>' + esc(pick) + '</strong>' +
        '<span class="di-reason-ex">' + esc(ex) + '</span></li>';
    }).join('');
    return '<ul class="di-reasons" aria-label="모델별 선택 이유 발췌">' + items + '</ul>';
  }

  /* ---------------------------------------------------------------- */
  /* Shell                                                             */
  /* ---------------------------------------------------------------- */

  function headHTML(p, mode) {
    var kicker = mode === 'practice'
      ? '<span class="puzzle-no">연습 문제</span>'
      : '<span class="puzzle-no">제 ' + esc(p.no) + ' 호</span><span class="puzzle-date">' + esc(p.date_label) + '</span>';
    return '<p class="puzzle-kicker">' + kicker + '</p>' +
      '<p class="puzzle-cat"><span class="k">카테고리</span> ' + esc(p.category.path_text) + '</p>' +
      '<h1 class="question" id="puzzle-question">' + esc(p.question.text) + '</h1>' +
      '<p class="puzzle-meta">' + esc(META.week_label || '') + ' · AI 6곳 · <a href="' + esc(p.question.url) + '" target="_blank" rel="noopener">GenRank 질문 페이지 ↗</a></p>';
  }

  function applyPuzzleToShell(p, mode) {
    var gameEl = $('#game');
    if (!gameEl) return;
    gameEl.dataset.no = p.no;
    gameEl.dataset.date = p.date;
    gameEl.dataset.slug = p.slug;
    gameEl.dataset.mode = mode;
    var head = $('#puzzle-head');
    if (head) head.innerHTML = headHTML(p, mode);
    var ex = $('#explain-link');
    if (ex) ex.setAttribute('href', ROOT + 'q/' + encodeURIComponent(p.slug) + '/index.html');
  }

  function showEndedState(ps, today) {
    var body = $('#game-body'), ended = $('#ended'), resultEl = $('#result');
    if (body) body.hidden = true;
    if (resultEl) resultEl.hidden = true;
    var diPanel = $('#di-panel');
    if (diPanel) diPanel.hidden = true;
    if (ended) {
      ended.hidden = false;
      var h = $('h2', ended), txt = $('p', ended);
      if (ps && ps.length && today < ps[0].date) {
        if (h) h.textContent = '첫 문제는 ' + ps[0].date_label + '에 열려요';
        if (txt) txt.textContent = '조금만 기다려 주세요. 그 전에는 아카이브에서 지난 문제를, 연습 모드에서 무작위 문제를 풀 수 있어요.';
      }
    }
  }

  /* ---------------------------------------------------------------- */
  /* v3: 소비자 교차확인 — 대안 비교 · 체크리스트 · 저장                  */
  /* ---------------------------------------------------------------- */

  var CK_KEY = 'genrank-top1-checklists-v1';

  function loadChecklists() {
    if (!STORAGE_OK) return {};
    try {
      var raw = window.localStorage.getItem(CK_KEY);
      var o = raw ? JSON.parse(raw) : {};
      return (o && typeof o === 'object') ? o : {};
    } catch (e) { return {}; }
  }
  function saveChecklist(p) {
    if (!STORAGE_OK) return false;
    var all = loadChecklists();
    all[p.slug] = { no: p.no, date: p.date, q: p.question.text, at: new Date().toISOString().slice(0, 10) };
    try { window.localStorage.setItem(CK_KEY, JSON.stringify(all)); return true; }
    catch (e) { STORAGE_OK = false; showStorageNote(); return false; }
  }
  function buildChecklistText(p) {
    var ans = p.answer, cat = p.category, ws = p.winner_stats, cr = p.category_rank;
    var top1 = (cat.top || [])[0] || { name: '-', score: null };
    var di = computeDi(p);
    var rankTxt = cr.rank ? (cr.rank + '위(' + fmt1(cr.score) + '점)') : '카테고리 100위 밖';
    return '[오늘의 1위 · 소비자 교차확인 체크리스트] 제 ' + p.no + ' 호 · ' + p.date_label + '\n' +
      '질문: ' + p.question.text + '\n' +
      '1) 질문 1위(4주 언급): ' + ans.display_name + ' · 가중 언급률 ' + fmt1(ws.weighted_pct) + '% (' + ws.mentions + '/' + ws.trials + ' 답변) · GenRank 질문 원문: ' + p.links.question + '\n' +
      '2) ' + cat.name + ' 카테고리 4주 종합 1위: ' + top1.name + ' ' + fmt1(top1.score) + '점 · GenRank 카테고리: ' + p.links.category + '\n' +
      '3) 이 질문 1위의 카테고리 순위: ' + rankTxt + ' · 전체 ' + Number(cr.total).toLocaleString() + '개 중 · GenRank 브랜드: ' + p.links.entity + '\n' +
      '4) AI 6곳 이번 주 1위 지목: ' + p.agreement.top1_answer + '/6곳 · 갈림 지수 ' + di.di + '/100(' + di.band + ') · 인용 출처 ' + ((p.citations || []).length) + '개\n' +
      '5) 결정 전 확인: 1)과 2)가 같은 이름인지 보고, 다르면 다른 이름도 비교하세요. AI 추천은 품질·판매 순위가 아닙니다.\n' +
      '출처: GenRank.com · ' + (META.week_label || '') + ' · 방법론 v' + (META.methodology_version || '');
  }

  function alternativesHTML(p) {
    var cat = p.category || {};
    var tops = cat.top || [];
    var gi = p.guess_index || {};
    var arr = Object.keys(gi).map(function (k) { return gi[k]; }).filter(function (x) { return x && x.rank; })
      .sort(function (a, b) { return a.rank - b.rank; }).slice(0, 4);
    if (!arr.length) return '';
    function catOf(name) {
      for (var i = 0; i < tops.length; i++) { if (tops[i].name === name) return tops[i]; }
      return null;
    }
    var rows = arr.map(function (x) {
      var ct = catOf(x.name);
      var isAns = x.name === p.answer.display_name;
      return '<tr><td class="num">' + esc(x.rank) + '</td>' +
        '<td>' + (isAns ? '<strong>' + esc(x.name) + '</strong>' : esc(x.name)) + (isAns ? ' <span class="tag tag-seal">질문 1위</span>' : '') + '</td>' +
        '<td class="num">' + fmt1(x.weighted_pct) + '%<br><span class="list-sub">' + esc(x.mentions) + '/' + esc(x.trials) + ' 언급</span></td>' +
        '<td class="num">' + (ct ? (esc(ct.rank) + '위<br><span class="list-sub">' + fmt1(ct.score) + '점</span>') : '<span class="list-sub">카테고리 상위 10 밖</span>') + '</td>' +
        '<td><a class="src-link" href="' + esc(p.links.question) + '" target="_blank" rel="noopener">질문 원문 ↗</a>' + (ct ? ' · <a class="src-link" href="' + esc(p.links.category) + '" target="_blank" rel="noopener">카테고리 원문 ↗</a>' : '') + (isAns ? ' · <a class="src-link" href="' + esc(p.links.entity) + '" target="_blank" rel="noopener">브랜드 원문 ↗</a>' : '') + '</td></tr>';
    }).join('');
    return '<div class="alt-block" id="alt-compare">' +
      '<h4 class="ins-h4">대안 비교 — 이 질문에서 6곳이 함께 꼽은 상위 ' + arr.length + '개</h4>' +
      '<div class="table-scroll" tabindex="0" role="region" aria-label="상위 대안 비교 표 (옆으로 밀어 보기)">' +
      '<table class="ins-table alt-table"><caption class="sr-only">이 질문 상위 4개 이름의 가중 언급률과 카테고리 4주 종합 순위</caption>' +
      '<thead><tr><th scope="col">질문 순위</th><th scope="col">이름</th><th scope="col">이 질문 가중 언급률</th><th scope="col">' + esc(cat.name || '카테고리') + ' 4주 종합</th><th scope="col">GenRank 원문</th></tr></thead>' +
      '<tbody>' + rows + '</tbody></table></div>' +
      '<p class="list-sub">1위만 보지 말고 2~' + arr.length + '위와 카테고리 4주 종합 순위를 함께 비교하세요. 수치는 GenRank.com 질문 페이지 기준입니다.</p>' +
      '</div>';
  }

  function crosscheckHTML(p) {
    var ans = p.answer, cat = p.category, cr = p.category_rank;
    var top1 = (cat.top || [])[0] || { name: '-', score: null };
    var di = computeDi(p);
    var rankTxt = cr.rank ? (cr.rank + '위(' + fmt1(cr.score) + '점)') : '카테고리 100위 밖';
    var text = buildChecklistText(p);
    return '<section class="reveal-section crosscheck-section" id="crosscheck" aria-labelledby="crosscheck-title">' +
      '<h3 id="crosscheck-title"><span class="sec-no">교차확인</span> 구매·방문 전 교차확인 체크리스트</h3>' +
      '<p class="sec-lede">AI 추천 1개만 믿으면 놓치는 게 있지 않은지, 이 질문의 숫자로 4단계를 확인하고 복사·저장하세요.</p>' +
      '<ol class="check-steps">' +
        '<li class="check-step"><span class="check-n">1</span><div><strong>질문 1위(4주 언급)</strong> — <strong>' + esc(ans.display_name) + '</strong> · 가중 언급률 ' + fmt1(p.winner_stats.weighted_pct) + '% (' + p.winner_stats.mentions + '/' + p.winner_stats.trials + ' 답변) <a class="src-link" href="' + esc(p.links.question) + '" target="_blank" rel="noopener">GenRank 질문 원문 ↗</a> <a class="src-link" href="' + esc(p.links.entity) + '" target="_blank" rel="noopener">브랜드 원문 ↗</a></div></li>' +
        '<li class="check-step"><span class="check-n">2</span><div><strong>' + esc(cat.name) + ' 카테고리 4주 종합 1위</strong> — <strong>' + esc(top1.name) + '</strong> ' + fmt1(top1.score) + '점 · 이 질문 1위는 <strong>' + esc(rankTxt) + '</strong> <a class="src-link" href="' + esc(p.links.category) + '" target="_blank" rel="noopener">GenRank 카테고리 순위 원문 ↗</a></div></li>' +
        '<li class="check-step"><span class="check-n">3</span><div><strong>6곳 지목·인용 출처</strong> — ' + p.agreement.top1_answer + '/6곳이 1위로 지목 · 갈림 지수 ' + di.di + '/100(' + di.band + ') · 인용 출처 ' + ((p.citations || []).length) + '개 <a class="src-link" href="#di-result">분포·이유 보기</a></div></li>' +
        '<li class="check-step"><span class="check-n">4</span><div><strong>다른 이름과 비교</strong> — 위 대안 비교 표와 <a href="' + ROOT + 'report/index.html#all">교차확인 리포트 전체 표</a>에서 2위·3위와 카테고리 4주 종합 순위를 함께 보세요.</div></li>' +
      '</ol>' +
      '<div class="checklist-box"><pre class="checklist-text" id="checklist-text">' + esc(text) + '</pre>' +
      '<p class="checklist-actions"><button class="btn-secondary" id="checklist-copy" type="button">이 체크리스트 복사·저장</button> <span class="hub-copy-note" id="checklist-copy-note" role="status" aria-live="polite"></span></p></div>' +
      '<p class="list-sub">복사한 체크리스트는 이 브라우저(localStorage)에 저장되고, <a href="' + ROOT + 'report/index.html#loop">교차확인 리포트</a>에서 다시 볼 수 있습니다. 계정·서버로 보내지 않습니다.</p>' +
    '</section>';
  }

  /* ---------------------------------------------------------------- */
  /* Game                                                              */
  /* ---------------------------------------------------------------- */

  function initGame(p, opts) {
    opts = opts || {};
    var mode = opts.mode || 'daily';
    var isDaily = !!opts.isDaily;
    var gameEl = $('#game');
    if (!gameEl) return;
    var input = $('#guess-input');
    var form = $('#guess-form');
    var note = $('#form-note');
    var attemptsEl = $('#attempts');
    var hintsEl = $('#hints');
    var resultEl = $('#result');
    var bodyEl = $('#game-body');
    var endedEl = $('#ended');
    var submitBtn = $('#guess-submit');
    var attemptsLeftEl = $('#attempts-left');
    var diPanel = $('#di-panel');

    /* reset + restore */
    resultEl.hidden = true;
    resultEl.innerHTML = '';
    bodyEl.hidden = false;
    endedEl.hidden = true;
    if (diPanel) {
      diPanel.hidden = false;
      diPanel.innerHTML = diGaugeHTML(computeDi(p));
    }
    input.disabled = false;
    submitBtn.disabled = false;
    input.value = '';
    setNote('');

    var guesses = [];
    var finished = false, solved = false, score = 0;

    if (isDaily) {
      var rec = loadState().games[p.date];
      if (rec && rec.finished) {
        guesses = (rec.guesses || []).map(function (g) { return Object.assign({}, g); });
        finished = true;
        solved = !!rec.solved;
        score = rec.score || 0;
      }
    }

    /* ---------- renderers ---------- */

    function renderAttempts() {
      var html = '';
      for (var i = 0; i < MAX_TRIES; i++) {
        var g = guesses[i];
        if (!g) {
          html += '<li class="attempt is-empty" data-n="' + (i + 1) + '"><span class="attempt-n">' + (i + 1) + '</span><span class="attempt-main"><span class="attempt-text">아직 입력하지 않았어요</span><span class="attempt-feedback"></span></span><span class="attempt-badge"></span></li>';
          continue;
        }
        var badge = g.correct
          ? '<span class="attempt-badge badge-correct">정답</span>'
          : '<span class="attempt-badge badge-wrong">오답</span>';
        html += '<li class="attempt ' + (g.correct ? 'is-correct' : 'is-wrong') + '" data-n="' + (i + 1) + '"><span class="attempt-n">' + (i + 1) + '</span><span class="attempt-main"><span class="attempt-text">' + esc(g.text) + '</span><span class="attempt-feedback">' + esc(g.feedback || '') + '</span></span>' + badge + '</li>';
      }
      attemptsEl.innerHTML = html;
      if (attemptsLeftEl) {
        attemptsLeftEl.textContent = finished
          ? (solved ? '정답' : '기회를 모두 썼어요')
          : '남은 기회 ' + (MAX_TRIES - guesses.length) + '번';
      }
    }

    function renderHints(openCount, animateNo) {
      var html = '';
      for (var i = 0; i < HINT_KEYS.length; i++) {
        var open = i < openCount;
        var cls = 'hint ' + (open ? 'is-open' : 'is-locked') + ((animateNo === i + 1) ? ' is-new' : '');
        html += '<div class="' + cls + '" data-hint="' + (i + 1) + '"><span class="hint-tag">' + esc(HINT_TAGS[i]) + '</span><p class="hint-body">' +
          (open ? esc(p.hints[HINT_KEYS[i]]) : esc(HINT_LOCKS[i])) + '</p></div>';
      }
      hintsEl.innerHTML = html;
    }

    function setNote(msg, isError) {
      if (!note) return;
      note.textContent = msg || '';
      note.style.color = isError ? 'var(--warn)' : 'var(--ink-2)';
    }

    function feedbackFor(gn) {
      var e = p.guess_index && p.guess_index[gn];
      if (e) {
        return '이 질문에서 ' + e.rank + '위 · 언급 ' + e.mentions + '/' + e.trials + ' · 가중 언급률 ' + fmt1(e.weighted_pct) + '%' +
          (e.is_leader ? ' · 카테고리 4주 종합 1위' : '');
      }
      return '이 질문의 AI 답변에서는 이 이름이 언급되지 않았습니다.';
    }

    /* ---------- share / copy ---------- */

    function buildShareText(win, streak) {
      var sq = guesses.map(function (g) { return g.correct ? '🟩' : '🟨'; }).join('') + '⬜'.repeat(Math.max(0, MAX_TRIES - guesses.length));
      var line1 = '오늘의 1위 · ' + p.date_label;
      var line2 = guesses.length + '/5 ' + sq;
      var line3;
      if (win) line3 = isDaily ? '🔥 연속 ' + streak + '일 · ' + score + '점' : '점수 ' + score + '점';
      else line3 = '아쉽게 놓쳤어요';
      var url = window.location.href.split('#')[0];
      return line1 + '\n' + line2 + '\n' + line3 + '\n' + url;
    }

    function buildFindingText() {
      var d = computeDi(p);
      var cat = p.category, ans = p.answer;
      var top1 = (cat.top || [])[0] || { name: '-' };
      var splitTxt = d.distribution.length > 1
        ? ' AI 6곳은 ' + d.distribution.length + '갈래로 갈렸고(갈림 지수 ' + d.di + '), ' + d.top1Answer + '곳만 이 이름을 1위로 꼽았습니다.'
        : ' AI 6곳 만장일치(갈림 지수 0).';
      var extra = p.is_reversal ? ' 그런데 ' + cat.name + ' 카테고리 4주 종합 1위는 ' + top1.name + '.' : '';
      return '오늘의 1위 · 제 ' + p.no + ' 호 「' + p.question.text + '」 — 4주 언급 1위 ' + ans.display_name + '.' + splitTxt + extra + ' 출처: GenRank.com';
    }

    function copyText(text, noteEl, okMsg) {
      if (!noteEl) return;
      noteEl.classList.remove('is-error');
      function ok() { noteEl.textContent = okMsg; }
      function fallback() {
        try {
          var ta = document.createElement('textarea');
          ta.value = text;
          ta.setAttribute('readonly', '');
          ta.style.position = 'fixed';
          ta.style.top = '-1000px';
          ta.style.opacity = '0';
          document.body.appendChild(ta);
          ta.select();
          var done = document.execCommand('copy');
          ta.remove();
          if (done) { ok(); return; }
        } catch (e) { /* ignore */ }
        noteEl.classList.add('is-error');
        noteEl.textContent = '자동 복사가 막혔어요. 위 결과 상자를 길게 눌러 직접 복사해 주세요.';
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(ok, fallback);
      } else {
        fallback();
      }
    }

    /* ---------- 결과: 이어서 하기 액션 허브 ---------- */

    function findNextPuzzle(fn) {
      var idx = PAGE.playIndex || [];
      var st = loadState();
      var list = idx.filter(function (x) { return x.slug !== p.slug && fn(x); });
      if (!list.length) return null;
      list.sort(function (a, b) { return a.date < b.date ? -1 : 1; });
      var unsolved = list.filter(function (x) { var r = st.games[x.date]; return !(r && r.finished); });
      var after = unsolved.filter(function (x) { return x.date > p.date; });
      return after[0] || unsolved[0] || list[0];
    }

    function hubHTML() {
      var ans = p.answer, cat = p.category;
      var top1 = (cat.top || [])[0] || { name: '-', score: null };
      var cite = (p.citations || [])[0];
      var nRev = findNextPuzzle(function (x) { return x.rev; });
      var nSplit = findNextPuzzle(function (x) { return x.di >= 50; });
      var nUni = findNextPuzzle(function (x) { return x.top1 === 6; });
      var cards = [];
      cards.push('<a class="hub-btn hub-btn-primary" href="' + esc(p.links.question) + '" target="_blank" rel="noopener">' +
        '<span><span class="hub-btn-num">1</span>오늘의 1위 vs 종합 1위 근거 열기</span>' +
        '<span class="hub-btn-sub">GenRank 질문 페이지 ↗ — AI 6곳 답변·인용 출처 원문</span></a>');
      cards.push('<a class="hub-btn" href="' + esc(p.links.category) + '" target="_blank" rel="noopener">' +
        '<span><span class="hub-btn-num">1</span>카테고리 4주 종합 순위</span>' +
        '<span class="hub-btn-sub">GenRank ' + esc(cat.name) + ' 순위 ↗ (종합 1위 ' + esc(top1.name) + ')</span></a>');
      cards.push('<a class="hub-btn" href="' + esc(p.links.entity) + '" target="_blank" rel="noopener">' +
        '<span><span class="hub-btn-num">1</span>' + esc(ans.display_name) + ' 브랜드 페이지</span>' +
        '<span class="hub-btn-sub">GenRank 브랜드 페이지 ↗</span></a>');
      if (cite) {
        cards.push('<a class="hub-btn" href="' + esc(cite.url) + '" target="_blank" rel="noopener nofollow">' +
          '<span><span class="hub-btn-num">1</span>인용 출처 원문 열기</span>' +
          '<span class="hub-btn-sub">' + esc(cite.domain) + ' ↗</span></a>');
      }
      if (nRev) {
        cards.push('<a class="hub-btn" href="' + ROOT + 'd/' + nRev.date + '/index.html">' +
          '<span><span class="hub-btn-num">2</span>반전 질문 이어 풀기</span>' +
          '<span class="hub-btn-sub">제 ' + nRev.no + ' 호 「' + esc(nRev.q) + '」</span></a>');
      }
      cards.push('<a class="hub-btn" href="' + ROOT + 'practice/index.html?mode=split">' +
        '<span><span class="hub-btn-num">2</span>의견이 가장 많이 갈린 질문 풀기</span>' +
        '<span class="hub-btn-sub">갈림 지수 50 이상 무작위' + (nSplit ? ' · 다음 제 ' + nSplit.no + ' 호' : '') + '</span></a>');
      cards.push('<a class="hub-btn" href="' + ROOT + 'practice/index.html?mode=unanimous">' +
        '<span><span class="hub-btn-num">2</span>만장일치 질문 풀기</span>' +
        '<span class="hub-btn-sub">AI 6곳이 같은 이름을 1위로 꼽은 질문' + (nUni ? ' · 다음 제 ' + nUni.no + ' 호' : '') + '</span></a>');
      cards.push('<a class="hub-btn" href="' + ROOT + 'find/index.html?q=' + encodeURIComponent(cat.name) + '">' +
        '<span><span class="hub-btn-num">3</span>내 관심 카테고리·브랜드 검색</span>' +
        '<span class="hub-btn-sub">「' + esc(cat.name) + '」로 AI 언급 반전 찾아보기 — 1,349개 이름 정적 검색</span></a>');
      cards.push('<a class="hub-btn" href="' + ROOT + 'report/index.html#checklist">' +
        '<span><span class="hub-btn-num">4</span>구매·방문 전 교차확인 체크리스트</span>' +
        '<span class="hub-btn-sub">AI 추천 1개만 믿으면 놓치는 확률 ' + esc((META.reversal_pct != null ? META.reversal_pct : 90)) + '% · 체크리스트 복사·저장</span></a>');
      cards.push('<a class="hub-btn" href="' + ROOT + 'report/index.html#ranking">' +
        '<span><span class="hub-btn-num">4</span>주간 반전 랭킹 보기</span>' +
        '<span class="hub-btn-sub">이번 주 가장 크게 뒤집힌 질문 · GenRank 원문 링크</span></a>');
      cards.push('<div class="hub-copy-row">' +
        '<button class="btn-secondary" id="finding-copy" type="button">오늘의 발견 한 줄 복사</button>' +
        '<button class="btn-secondary" id="hub-share-copy" type="button">결과 공유 텍스트 복사</button>' +
        '<span class="hub-copy-note" id="hub-copy-note" role="status" aria-live="polite"></span></div>');
      return '<section class="action-hub" id="action-hub" aria-labelledby="hub-title">' +
        '<h3 class="action-hub-title" id="hub-title"><span class="sec-no">이어서</span> 결과를 보고 바로 이어서 하기</h3>' +
        '<div class="hub-grid">' + cards.join('') + '</div>' +
      '</section>';
    }

    function resultHTML(win, streak) {
      var ans = p.answer, ws = p.winner_stats, cr = p.category_rank, cat = p.category, tw = p.twist;
      var top1 = (cat.top || []).filter(function (x) { return x.rank === 1; })[0] || (cat.top || [])[0] || { name: '-', score: null };
      var models = (p.models || []).map(function (m) {
        if (m.status !== 'ok') {
          return '<li class="model-row"><div class="model-head"><span class="model-name">' + esc(m.name) + '</span><span class="model-weight">가중치 ' + esc(m.weight_pct) + '%</span><span class="badge badge-other">응답 없음</span></div><p class="model-pick">이번 주 응답이 비어 있습니다.</p></li>';
        }
        var pick = m.pick || {};
        var badge = pick.is_answer ? '<span class="badge badge-correct">정답</span>' : '<span class="badge badge-other">다른 답</span>';
        var tops = (m.top_entities || []).map(function (x) { return x.rank + '. ' + x.name; }).join(' · ');
        var cites = (m.citations || []).map(function (c) {
          return '<a href="' + esc(c.url) + '" target="_blank" rel="noopener nofollow">' + esc(c.domain) + '</a>';
        }).join(' · ') || '없음';
        return '<li class="model-row">' +
          '<div class="model-head"><span class="model-name">' + esc(m.name) + '</span><span class="model-weight">' + esc(m.provider || '') + ' · 가중치 ' + esc(m.weight_pct) + '%</span>' + badge + '</div>' +
          '<p class="model-pick">1위 지목 <strong>' + esc(pick.name || '-') + '</strong> <a class="src-link" href="' + esc(p.links.question) + '" target="_blank" rel="noopener">GenRank 질문 원문 ↗</a></p>' +
          '<p class="model-top">답변에 나온 이름: ' + esc(tops) + '</p>' +
          '<p class="model-excerpt">' + esc(m.excerpt || '') + '</p>' +
          '<p class="model-cites">인용 출처: ' + cites + '</p>' +
          '</li>';
      }).join('');

      var citesHtml = (p.citations || []).slice(0, 6).map(function (c) {
        return '<li><a class="citation-domain" href="' + esc(c.url) + '" target="_blank" rel="noopener nofollow">' + esc(c.domain) + '</a> <span class="citation-title">' + esc(c.title || '') + '</span><br><span class="citation-meta">' + esc((c.models || []).join(', ')) + ' 인용</span></li>';
      }).join('') || '<li>이번 주 답변에 외부 인용 출처가 없습니다.</li>';

      var catRankLine = cr.rank
        ? "'" + esc(ans.display_name) + "'의 카테고리 순위는 " + cr.rank + '위(' + fmt1(cr.score) + '점) · 전체 ' + Number(cr.total).toLocaleString() + '개 중'
        : "'" + esc(ans.display_name) + "'는 카테고리 100위 밖";
      var official = ans.name !== ans.display_name ? '<p class="answer-official">GenRank 등재 이름: ' + esc(ans.name) + '</p>' : '';
      var outcomeLine = win ? guesses.length + '번 만에 맞혔어요.' : '아쉽게 5번 안에 맞히지 못했어요.';
      var statsLine = isDaily
        ? '오늘의 점수 ' + score + '점 · 연속 ' + streak + '일'
        : '연습 점수 ' + score + '점 · 연속 일수와 누적 점수에는 반영되지 않아요';

      return '' +
        '<div class="result-head">' +
          '<div class="stamp ' + (win ? 'stamp-win' : 'stamp-lose') + '">' + (win ? '정답' : '기회 종료') + '</div>' +
          '<p class="result-kicker">정답</p>' +
          '<h2 class="answer-name">' + esc(ans.display_name) + '</h2>' + official +
          '<p class="result-line">' + esc(outcomeLine) + '</p>' +
          '<p class="result-stats">' + esc(statsLine) + '</p>' +
        '</div>' +

        hubHTML() +

        crosscheckHTML(p) +

        '<section class="reveal-section di-result-section" id="di-result">' +
          '<h3><span class="sec-no">합의도</span> AI 합의도 · 갈림 지수 — 이 질문의 실제 분포</h3>' +
          diResultHTML(p) +
          diReasonsHTML(p) +
        '</section>' +

        '<div class="share-block">' +
          '<pre class="share-text" id="share-text"></pre>' +
          '<button class="btn-secondary" id="share-copy" type="button">결과 복사</button>' +
          '<span class="share-note" id="share-note" role="status" aria-live="polite"></span>' +
        '</div>' +

        '<section class="reveal-section">' +
          '<h3><span class="sec-no">1</span> AI 6곳은 이렇게 답했습니다</h3>' +
          '<p class="sec-lede">' + esc(p.agreement.summary) + ' 가중치는 GenRank.com이 각 AI 서비스에 적용하는 비중입니다.</p>' +
          '<ol class="model-list">' + models + '</ol>' +
        '</section>' +

        '<section class="reveal-section">' +
          '<h3><span class="sec-no">2</span> 질문 1위 vs 카테고리 4주 종합 1위</h3>' +
          '<p class="twist-label">' + esc(tw.label) + '</p>' +
          '<h4 class="twist-title">' + esc(tw.title) + '</h4>' +
          '<p class="twist-body">' + esc(tw.body) + '</p>' +
          '<dl class="compare">' +
            '<div><dt>이 질문의 1위</dt><dd>' + esc(ans.display_name) + ' <a class="src-link" href="' + esc(p.links.question) + '" target="_blank" rel="noopener">GenRank 질문 원문 ↗</a></dd><dd class="sub">4주간 AI 답변 ' + ws.trials + '개 중 ' + ws.mentions + '개 언급 · 가중 언급률 ' + fmt1(ws.weighted_pct) + '% <a class="src-link" href="' + esc(p.links.question) + '" target="_blank" rel="noopener">언급 원문 ↗</a></dd></div>' +
            '<div><dt>' + esc(cat.name) + ' 카테고리 4주 종합 1위</dt><dd>' + esc(top1.name) + ' ' + fmt1(top1.score) + '점 <a class="src-link" href="' + esc(p.links.category) + '" target="_blank" rel="noopener">GenRank 카테고리 원문 ↗</a></dd><dd class="sub">' + catRankLine + ' <a class="src-link" href="' + esc(p.links.category) + '" target="_blank" rel="noopener">순위 원문 ↗</a></dd></div>' +
          '</dl>' +
          alternativesHTML(p) +
          '<p class="twist-links">' +
            '<a href="' + esc(p.links.question) + '" target="_blank" rel="noopener">GenRank 질문 페이지 ↗</a> · ' +
            '<a href="' + esc(p.links.category) + '" target="_blank" rel="noopener">GenRank ' + esc(cat.name) + ' 카테고리 순위 ↗</a> · ' +
            '<a href="' + esc(p.links.entity) + '" target="_blank" rel="noopener">GenRank ' + esc(ans.display_name) + ' 페이지 ↗</a><br>' +
            '이 사이트: <a href="' + ROOT + 'c/' + encodeURIComponent(cat.key) + '/index.html">' + esc(cat.name) + ' 카테고리 해설</a> · ' +
            '<a href="' + ROOT + 'e/' + encodeURIComponent(ans.slug) + '/index.html">' + esc(ans.display_name) + ' 브랜드 해설</a> · ' +
            '<a href="' + ROOT + 'q/' + encodeURIComponent(p.slug) + '/index.html">질문 해설</a>' +
          '</p>' +
        '</section>' +

        '<section class="reveal-section">' +
          '<h3><span class="sec-no">3</span> AI 답변이 인용한 출처</h3>' +
          '<ul class="citation-list">' + citesHtml + '</ul>' +
        '</section>' +

        '<p class="result-footnote">' + esc(META.week_label || '') + ' · 방법론 v' + esc(META.methodology_version || '') + ' · ' + esc(META.weighted_note || '') + '</p>' +
        '<p class="result-disclaimer">' + esc(META.disclaimer || '') + ' 출처: <a href="' + esc(META.source_url || 'https://www.genrank.com/ko-kr') + '" target="_blank" rel="noopener">GenRank.com</a></p>' +
        '<p class="result-next"><a href="' + ROOT + 'index.html">오늘의 문제</a> · <a href="' + ROOT + 'insights/index.html">AI 6곳 성향 리포트</a> · <a href="' + ROOT + 'archive/index.html">아카이브</a> · <a href="' + ROOT + 'practice/index.html">연습 모드</a></p>';
    }

    function showResult(win) {
      var streak = loadState().stats.streak || 0;
      resultEl.hidden = false;
      resultEl.innerHTML = resultHTML(win, streak);
      var shareText = buildShareText(win, streak);
      var shareBox = $('#share-text');
      if (shareBox) shareBox.textContent = shareText;
      var copyBtn = $('#share-copy');
      if (copyBtn) copyBtn.addEventListener('click', function () { copyText(shareText, $('#share-note'), '결과와 링크를 복사했어요. 친구에게 붙여 넣어 보세요.'); });
      var findingText = buildFindingText();
      var findingBtn = $('#finding-copy');
      if (findingBtn) findingBtn.addEventListener('click', function () { copyText(findingText, $('#hub-copy-note'), '오늘의 발견 한 줄을 복사했어요.'); });
      var hubShare = $('#hub-share-copy');
      if (hubShare) hubShare.addEventListener('click', function () { copyText(shareText, $('#hub-copy-note'), '결과 공유 텍스트를 복사했어요.'); });
      var ckBtn = $('#checklist-copy');
      if (ckBtn) ckBtn.addEventListener('click', function () {
        copyText(buildChecklistText(p), $('#checklist-copy-note'), '교차확인 체크리스트를 복사했어요.');
        saveChecklist(p);
      });
    }

    function finish(win) {
      finished = true;
      solved = !!win;
      score = win ? Math.max(200, 1000 - (guesses.length - 1) * 200) : 0;
      if (isDaily) {
        var st = loadState();
        var prev = st.games[p.date];
        if (!prev || !prev.finished) {
          st.games[p.date] = { guesses: guesses.map(function (g) { return Object.assign({}, g); }), solved: solved, attempts: guesses.length, score: score, finished: true };
          var s = st.stats;
          s.played = (s.played || 0) + 1;
          if (solved) {
            s.wins = (s.wins || 0) + 1;
            s.totalScore = (s.totalScore || 0) + score;
            s.streak = (s.lastWinDate === addDays(p.date, -1)) ? (s.streak || 0) + 1 : 1;
            s.maxStreak = Math.max(s.maxStreak || 0, s.streak);
            s.lastWinDate = p.date;
          } else {
            s.streak = 0;
          }
          saveState(st);
        }
      }
      renderAttempts();
      renderHints(4, 0);
      input.disabled = true;
      submitBtn.disabled = true;
      setNote('');
      if (diPanel) diPanel.hidden = true;
      showResult(solved);
      renderHeaderStats();
      if (resultEl.scrollIntoView) {
        window.setTimeout(function () { resultEl.scrollIntoView({ behavior: reduceMotion() ? 'auto' : 'smooth', block: 'start' }); }, 60);
      }
    }

    function handleSubmit(ev) {
      if (ev) ev.preventDefault();
      if (finished) return;
      var raw = (input.value || '').trim().replace(/\s+/g, ' ');
      if (!raw) { setNote('이름을 입력해 주세요.', true); input.focus(); return; }
      var gn = norm(raw);
      if (gn.length < 2) { setNote('한 글자로는 찾기 어려워요. 이름을 두 글자 이상 입력해 주세요.', true); input.focus(); return; }
      if (guesses.some(function (g) { return g.norm === gn; })) {
        setNote('이미 시도한 답이에요. 다른 이름을 입력해 주세요.', true);
        input.select();
        return;
      }
      var accept = {};
      (p.answer.accept || []).forEach(function (a) { accept[norm(a)] = true; });
      var correct = !!accept[gn];
      guesses.push({
        text: raw,
        norm: gn,
        correct: correct,
        feedback: correct
          ? '4주간 AI 답변 ' + p.winner_stats.trials + '개 중 ' + p.winner_stats.mentions + '개 언급 · 가중 언급률 ' + fmt1(p.winner_stats.weighted_pct) + '%'
          : feedbackFor(gn)
      });
      input.value = '';
      closeSuggest();
      setNote('');
      if (correct) {
        finish(true);
        return;
      }
      renderAttempts();
      var wrongCount = guesses.length;
      renderHints(Math.min(wrongCount, 4), Math.min(wrongCount, 4));
      if (wrongCount >= MAX_TRIES) {
        finish(false);
      } else {
        setNote('오답이에요. 힌트 ' + Math.min(wrongCount, 4) + '가 열렸어요. 남은 기회 ' + (MAX_TRIES - wrongCount) + '번.', true);
        input.focus();
      }
    }

    /* ---------- autocomplete ---------- */

    var allEntities = null;
    var sugItems = [], sugActive = -1;
    var suggestEl = $('#suggest-list');

    function closeSuggest() {
      sugItems = []; sugActive = -1;
      if (suggestEl) { suggestEl.hidden = true; suggestEl.innerHTML = ''; }
    }
    function paintSuggest() {
      if (!suggestEl) return;
      if (!sugItems.length) { suggestEl.hidden = true; suggestEl.innerHTML = ''; return; }
      suggestEl.innerHTML = sugItems.map(function (e, i) {
        return '<li role="option" id="sug-' + i + '" class="' + (i === sugActive ? 'is-active' : '') + '" data-i="' + i + '">' + esc(e.name) + '</li>';
      }).join('');
      suggestEl.hidden = false;
    }
    function updateSuggest() {
      if (finished) { closeSuggest(); return; }
      var q = norm(input.value);
      if (!q) { closeSuggest(); return; }
      if (!allEntities) allEntities = entityList();
      var starts = [], contains = [];
      for (var i = 0; i < allEntities.length; i++) {
        var e = allEntities[i];
        if (e.n === q) continue;
        if (e.n.indexOf(q) === 0) { if (starts.length < 8) starts.push(e); }
        else if (e.n.indexOf(q) > -1) { if (contains.length < 8) contains.push(e); }
        if (starts.length >= 6 && contains.length >= 4) break;
      }
      sugItems = starts.concat(contains).slice(0, 6);
      sugActive = -1;
      paintSuggest();
    }
    function chooseSuggest(i) {
      if (!sugItems[i]) return;
      input.value = sugItems[i].name;
      closeSuggest();
      input.focus();
    }

    if (suggestEl) {
      suggestEl.addEventListener('mousedown', function (ev) {
        var li = ev.target.closest ? ev.target.closest('li[data-i]') : null;
        if (li) { ev.preventDefault(); chooseSuggest(Number(li.getAttribute('data-i'))); }
      });
    }
    input.addEventListener('input', updateSuggest);
    input.addEventListener('blur', function () { window.setTimeout(closeSuggest, 120); });
    input.addEventListener('keydown', function (ev) {
      if (suggestEl.hidden || !sugItems.length) return;
      if (ev.key === 'ArrowDown') {
        ev.preventDefault(); sugActive = (sugActive + 1) % sugItems.length; paintSuggest();
      } else if (ev.key === 'ArrowUp') {
        ev.preventDefault(); sugActive = (sugActive - 1 + sugItems.length) % sugItems.length; paintSuggest();
      } else if (ev.key === 'Enter' && sugActive >= 0) {
        ev.preventDefault(); chooseSuggest(sugActive);
      } else if (ev.key === 'Escape') {
        closeSuggest();
      }
    });

    /* ---------- bind ---------- */

    if (form._genrankHandler) form.removeEventListener('submit', form._genrankHandler);
    form._genrankHandler = handleSubmit;
    form.addEventListener('submit', handleSubmit);

    /* initial paint */
    if (finished) {
      renderAttempts();
      renderHints(4, 0);
      input.disabled = true;
      submitBtn.disabled = true;
      if (diPanel) diPanel.hidden = true;
      showResult(solved);
      renderHeaderStats();
    } else {
      renderAttempts();
      renderHints(0, 0);
      input.focus({ preventScroll: true });
    }
  }

  /* ---------------------------------------------------------------- */
  /* Page boot                                                         */
  /* ---------------------------------------------------------------- */

  function bootDaily() {
    var today = kstDate(0);
    loadPuzzles(bootDaily).then(function (data) {
      var ps = data.puzzles || [];
      var p = ps.filter(function (x) { return x.date === today; })[0];
      if (p) {
        if (!PAGE.puzzle || PAGE.puzzle.slug !== p.slug) applyPuzzleToShell(p, 'daily');
        PAGE.puzzle = p;
        initGame(p, { mode: 'daily', isDaily: true });
      } else {
        showEndedState(ps, today);
      }
    }).catch(function () {
      if (PAGE.puzzle) initGame(PAGE.puzzle, { mode: 'daily', isDaily: PAGE.puzzle.date === today });
    });
  }

  function bootArchiveDate() {
    var p = PAGE.puzzle;
    if (!p) return;
    var isToday = p.date === kstDate(0);
    initGame(p, { mode: isToday ? 'daily' : 'archive', isDaily: isToday });
    loadPuzzles(bootArchiveDate).then(function () { /* 이 페이지의 문제는 이미 내장되어 있습니다 */ }).catch(function () {});
  }

  function modeMatch(p, mode) {
    if (mode === 'all') return true;
    if (mode === 'reversal') return !!p.is_reversal;
    var d = computeDi(p);
    if (mode === 'split') return d.di >= 50;
    if (mode === 'unanimous') return d.top1Answer === 6;
    if (mode === 'zero') return d.top1Answer === 0;
    return true;
  }

  function getModeFromUrl() {
    try {
      var m = new URLSearchParams(window.location.search).get('mode');
      if (m && Object.prototype.hasOwnProperty.call(MODE_TEXT, m)) return m;
    } catch (e) { /* ignore */ }
    return 'all';
  }

  function bootPractice() {
    var today = kstDate(0);
    loadPuzzles(bootPractice).then(function (data) {
      var ps = data.puzzles || [];
      var state = { mode: getModeFromUrl() };
      var current = null;
      function syncChips() {
        $$('.mode-chip').forEach(function (b) {
          var on = b.getAttribute('data-mode') === state.mode;
          b.classList.toggle('is-active', on);
          b.setAttribute('aria-pressed', on ? 'true' : 'false');
        });
      }
      function poolFor(mode) {
        var base = ps.filter(function (x) { return x.date !== today; });
        if (!base.length) base = ps;
        var out = base.filter(function (x) { return modeMatch(x, mode); });
        return out.length ? out : base;
      }
      function start() {
        var pool = poolFor(state.mode);
        var next = pool[Math.floor(Math.random() * pool.length)];
        if (pool.length > 1 && current && next.slug === current.slug) next = pool[(pool.indexOf(next) + 1) % pool.length];
        current = next;
        applyPuzzleToShell(current, 'practice');
        var noteEl = $('#practice-note');
        if (noteEl) noteEl.textContent = MODE_TEXT[state.mode] + ' · 제 ' + current.no + ' 호 문제를 연습 중입니다 (' + pool.length + '문제 중 무작위). 연습 기록은 연속 일수와 누적 점수에 반영되지 않아요.';
        initGame(current, { mode: 'practice', isDaily: false });
        syncChips();
      }
      $$('.mode-chip').forEach(function (b) {
        b.addEventListener('click', function () {
          var m = b.getAttribute('data-mode');
          if (!m || !Object.prototype.hasOwnProperty.call(MODE_TEXT, m)) return;
          state.mode = m;
          start();
        });
      });
      start();
      var btn = $('#practice-next');
      if (btn) btn.addEventListener('click', start);
    }).catch(function () {
      if (PAGE.puzzle) initGame(PAGE.puzzle, { mode: 'practice', isDaily: false });
    });
  }

  function initArchiveList() {
    var st = loadState();
    $$('.archive-status').forEach(function (el) {
      var date = el.getAttribute('data-date');
      var rec = st.games[date];
      if (rec && rec.finished) {
        if (rec.solved) { el.textContent = rec.attempts + '번 만에 맞힘'; el.classList.add('is-solved'); }
        else { el.textContent = '5번 안에 못 맞힘'; el.classList.add('is-failed'); }
      } else {
        el.textContent = '안 풀었어요';
      }
    });
  }

  function initAbout() {
    var box = $('#stats-box');
    function paintStats() {
      if (!box) return;
      var s = loadState().stats;
      if (s.played) {
        box.innerHTML = '플레이한 날 <strong>' + esc(s.played) + '</strong>일 · 맞힌 날 <strong>' + esc(s.wins) + '</strong>일 · 연속 <strong>' + esc(s.streak) + '</strong>일(최고 ' + esc(s.maxStreak) + '일) · 누적 <strong>' + Number(s.totalScore || 0).toLocaleString() + '</strong>점';
      } else {
        box.textContent = '아직 기록이 없습니다. 오늘의 문제를 풀면 여기에 쌓입니다.';
      }
    }
    paintStats();
    var btn = $('#reset-stats');
    if (btn) btn.addEventListener('click', function () {
      if (!window.confirm('이 브라우저에 저장된 게임 기록(연속 일수·점수)을 모두 지울까요?')) return;
      try { window.localStorage.removeItem(LS_KEY); } catch (e) { /* ignore */ }
      paintStats();
      renderHeaderStats();
      var n = $('#reset-note');
      if (n) n.textContent = '이 브라우저의 기록을 지웠어요.';
    });
  }

  /* ---------------------------------------------------------------- */
  /* 찾아보기 — 1,349개 이름·30개 카테고리 정적 검색                       */
  /* ---------------------------------------------------------------- */

  function initFind() {
    var input = $('#find-input'), form = $('#find-form'), results = $('#find-results');
    var note = $('#find-note'), staticSec = $('#find-static');
    var index = null, loaded = false, timer = null;

    function hi(text, nq) {
      var s = String(text || '');
      if (!nq) return esc(s);
      var normed = norm(s);
      var pos = normed.indexOf(nq);
      if (pos < 0 || normed.length !== s.length) return esc(s);
      return esc(s.slice(0, pos)) + '<mark>' + esc(s.slice(pos, pos + nq.length)) + '</mark>' + esc(s.slice(pos + nq.length));
    }

    function emptyCard(q, similar) {
      var sugg = (index.suggest || []);
      return '<div class="empty-card" role="status">' +
        '<p class="empty-title">「' + esc(q) + '」에 해당하는 이름이나 카테고리가 없어요.</p>' +
        '<p class="empty-body">철자를 확인하거나 더 짧은 낱말로 찾아보세요. 이 사이트에는 30개 질문에 등장한 1,349개 이름과 30개 카테고리만 들어 있습니다.' +
        (similar.length ? ' 비슷한 이름: ' + similar.map(function (x) { return '<button class="chip" type="button" data-q="' + esc(x.n) + '">' + esc(x.n) + '</button>'; }).join(' ') : '') +
        '</p>' +
        '<div class="chips">추천 검색어: ' + sugg.map(function (x) { return '<button class="chip" type="button" data-q="' + esc(x) + '">' + esc(x) + '</button>'; }).join(' ') + '</div>' +
      '</div>';
    }

    function catItem(c) {
      return '<li class="find-item">' +
        '<div class="find-head"><span class="find-name"><a href="' + ROOT + 'c/' + encodeURIComponent(c.k) + '/index.html">' + esc(c.n) + '</a></span>' +
        '<span class="find-meta">' + esc(c.p) + ' · 4주 종합 1위 ' + esc(c.t) + ' ' + (c.ts == null ? '-' : Number(c.ts).toFixed(1)) + '점 · 전체 ' + Number(c.tot).toLocaleString() + '개 중</span></div>' +
        '<ul class="find-hits"><li><a href="' + ROOT + 'd/' + c.d + '/index.html">제 ' + c.no + ' 호 「' + esc(c.q) + '」</a>' +
        '<span class="find-hit-meta">질문 1위 ' + esc(c.a) + (c.au ? ' <a href="' + esc(c.au) + '" target="_blank" rel="noopener">GenRank 브랜드 ↗</a>' : '') + ' · 갈림 지수 ' + c.di + ' · ' +
        (c.rev ? '반전' : '반전 아님') + ' · <a href="' + ROOT + 'q/' + encodeURIComponent(pSlugForDate(c.d)) + '/index.html">해설</a> · ' +
        '<a href="' + esc(c.u) + '" target="_blank" rel="noopener">GenRank 카테고리 ↗</a>' +
        (c.qu ? ' · <a href="' + esc(c.qu) + '" target="_blank" rel="noopener">GenRank 질문 원문 ↗</a>' : '') + '</span></li></ul>' +
      '</li>';
    }
    function pSlugForDate(d) {
      var c = index.categories.filter(function (x) { return x.d === d; })[0];
      return c ? c.s : '';
    }

    function entityItem(e, nq) {
      var hits = (e.h || []).map(function (h) {
        return '<li><a href="' + ROOT + 'd/' + h.d + '/index.html">제 ' + h.n + ' 호 「' + esc(h.q) + '」</a>' +
          '<span class="find-hit-meta">' + esc(h.c) + ' · ' + (h.r ? '이 질문 ' + h.r + '위' : '이 질문 밖') +
          ' · 4주 ' + h.m + '/' + h.t + ' 언급 · 가중 ' + h.p + '%' +
          (h.L ? ' · 카테고리 4주 종합 1위' : '') + ' · 갈림 지수 ' + h.D + '(' + esc(h.B) + ')' +
          (h.R ? ' · 반전' : '') +
          ' · <a href="' + ROOT + 'q/' + encodeURIComponent(h.s) + '/index.html">해설</a>' +
          (h.u ? ' · <a href="' + esc(h.u) + '" target="_blank" rel="noopener">GenRank 브랜드 ↗</a>' : '') +
          (h.gq ? ' · <a href="' + esc(h.gq) + '" target="_blank" rel="noopener">GenRank 질문 원문 ↗</a>' : '') +
          (h.gc ? ' · <a href="' + esc(h.gc) + '" target="_blank" rel="noopener">GenRank 카테고리 ↗</a>' : '') +
          '</span></li>';
      }).join('');
      return '<li class="find-item">' +
        '<div class="find-head"><span class="find-name">' + hi(e.n, nq) + '</span>' +
        '<span class="find-meta">' + (e.h.length ? '30개 질문 중 ' + e.h.length + '개 질문에서 언급' : '이 30개 질문에서는 언급되지 않았어요') + '</span></div>' +
        (hits ? '<ul class="find-hits">' + hits + '</ul>' : '') +
      '</li>';
    }

    function run(q) {
      if (!results) return;
      q = String(q || '').trim();
      var nq = norm(q);
      if (!nq) {
        results.innerHTML = '';
        if (note) note.textContent = loaded ? '이름이나 카테고리를 입력하거나 추천 검색어를 눌러 보세요.' : '';
        if (staticSec) staticSec.hidden = false;
        return;
      }
      if (!loaded) {
        if (note) note.textContent = '검색 색인을 불러오는 중이에요…';
        return;
      }
      if (staticSec) staticSec.hidden = true;
      var ent = index.entities.filter(function (e) { return e.k.indexOf(nq) > -1; });
      ent.sort(function (a, b) {
        var ae = a.k === nq ? 0 : (a.k.indexOf(nq) === 0 ? 1 : 2);
        var be = b.k === nq ? 0 : (b.k.indexOf(nq) === 0 ? 1 : 2);
        if (ae !== be) return ae - be;
        var ah = a.h.length ? 0 : 1, bh = b.h.length ? 0 : 1;
        if (ah !== bh) return ah - bh;
        return a.n.length - b.n.length || a.n.localeCompare(b.n);
      });
      var cats = index.categories.filter(function (c) {
        return norm(c.n).indexOf(nq) > -1 || norm(c.p).indexOf(nq) > -1 || norm(c.q).indexOf(nq) > -1;
      });
      var shownEnt = ent.slice(0, 24);
      if (!ent.length && !cats.length) {
        var sim = index.entities.filter(function (e) { return e.k.indexOf(nq) > -1 || (nq.length >= 2 && e.k.indexOf(nq.slice(0, 2)) === 0); }).slice(0, 5);
        results.innerHTML = emptyCard(q, sim);
        if (note) note.textContent = '검색 결과 0건 — 「' + q + '」';
        return;
      }
      var html = '';
      if (cats.length) html += '<ul class="find-list">' + cats.slice(0, 6).map(catItem).join('') + '</ul>';
      if (shownEnt.length) html += '<ul class="find-list">' + shownEnt.map(function (e) { return entityItem(e, nq); }).join('') + '</ul>';
      results.innerHTML = html;
      if (note) {
        note.textContent = '카테고리 ' + cats.length + '개 · 이름 ' + ent.length + '개' +
          (ent.length > shownEnt.length ? ' (상위 ' + shownEnt.length + '개 표시)' : '') + '를 찾았어요.';
      }
    }

    function bindChips() {
      $$('.chip[data-q]').forEach(function (b) {
        if (b._genrankBound) return;
        b._genrankBound = true;
        b.addEventListener('click', function () {
          if (input) input.value = b.getAttribute('data-q');
          run(b.getAttribute('data-q'));
          window.scrollTo({ top: 0, behavior: reduceMotion() ? 'auto' : 'smooth' });
        });
      });
    }

    // 이벤트는 색인을 불러오기 전에도 붙여 둔다 (재시도 뒤 한 번만 붙도록 플래그)
    if (form && !form._genrankBound) {
      form._genrankBound = true;
      form.addEventListener('submit', function (ev) { ev.preventDefault(); run(input ? input.value : ''); });
    }
    if (input && !input._genrankBound) {
      input._genrankBound = true;
      input.addEventListener('input', function () {
        window.clearTimeout(timer);
        timer = window.setTimeout(function () { run(input.value); }, 90);
      });
    }
    document.addEventListener('click', function (ev) {
      var b = ev.target && ev.target.closest ? ev.target.closest('.chip[data-q]') : null;
      if (!b) return;
      if (input) input.value = b.getAttribute('data-q');
      run(b.getAttribute('data-q'));
    });

    var initialQ = '';
    try { initialQ = new URLSearchParams(window.location.search).get('q') || ''; } catch (e) { /* ignore */ }
    if (initialQ && input) input.value = initialQ;
    bindChips();

    function loadIndex() {
      var slow = window.setTimeout(function () {
        showBanner('loading', '<strong>검색 색인을 불러오는 중이에요.</strong> 연결이 느려지고 있어요. 아래 카테고리 목록은 지금도 볼 수 있어요.');
      }, 2200);
      fetchJSON(ROOT + 'data/find-index.json', 9000).then(function (data) {
        window.clearTimeout(slow);
        hideBanner();
        index = data;
        loaded = true;
        run(input ? input.value : '');
      }).catch(function () {
        window.clearTimeout(slow);
        showBanner('error', '<strong>검색 색인을 불러오지 못했어요.</strong> 아래 카테고리 목록은 그대로 볼 수 있고, 연결이 돌아오면 다시 시도해 주세요.', loadIndex);
        if (note) note.textContent = '검색 색인을 불러오지 못했어요. 다시 시도해 주세요.';
      });
    }
    loadIndex();
    if (initialQ) run(initialQ);
  }

  /* ---------------------------------------------------------------- */
  /* /report/ — 교차확인 체크리스트 복사·저장                           */
  /* ---------------------------------------------------------------- */

  function genCopy(text) {
    return new Promise(function (resolve) {
      function fallback() {
        try {
          var ta = document.createElement('textarea');
          ta.value = text; ta.setAttribute('readonly', ''); ta.style.position = 'fixed'; ta.style.top = '-1000px'; ta.style.opacity = '0';
          document.body.appendChild(ta); ta.select();
          var ok = document.execCommand('copy'); ta.remove(); resolve(ok);
        } catch (e) { resolve(false); }
      }
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(function () { resolve(true); }, fallback);
      else fallback();
    });
  }

  function initReport() {
    var box = $('#saved-box'), note = $('#checklist-note');
    function renderSaved() {
      if (!box) return;
      var all = loadChecklists();
      var keys = Object.keys(all);
      if (!keys.length) {
        box.textContent = '아직 저장한 체크리스트가 없습니다. 아래 표에서 체크리스트 복사를 누르면 여기에 쌓입니다.';
        return;
      }
      keys.sort(function (a, b) { return (all[a].no || 0) - (all[b].no || 0); });
      box.innerHTML = '<p><strong>내가 저장한 교차확인 체크리스트 ' + keys.length + '개</strong> <button class="btn-secondary btn-small" id="saved-clear" type="button">저장 목록 비우기</button></p><ul class="saved-list">' +
        keys.map(function (k) {
          var x = all[k];
          return '<li>제 ' + esc(x.no) + ' 호 「' + esc(x.q) + '」 <a href="' + ROOT + 'd/' + esc(x.date) + '/index.html">문제</a> · <a href="' + ROOT + 'q/' + encodeURIComponent(k) + '/index.html">해설</a></li>';
        }).join('') + '</ul>';
      var clr = $('#saved-clear');
      if (clr) clr.addEventListener('click', function () {
        try { window.localStorage.removeItem(CK_KEY); } catch (e) { /* ignore */ }
        renderSaved();
      });
    }
    renderSaved();
    document.addEventListener('click', function (ev) {
      var b = ev.target && ev.target.closest ? ev.target.closest('.checklist-copy') : null;
      if (!b) return;
      var text = b.getAttribute('data-copy') || '';
      var slug = b.getAttribute('data-slug') || ('q' + (b.getAttribute('data-no') || ''));
      var no = Number(b.getAttribute('data-no') || 0);
      genCopy(text).then(function (ok) {
        if (STORAGE_OK) {
          var all = loadChecklists();
          all[slug] = { no: no, date: null, q: (text.split('\n')[1] || '').replace('질문: ', ''), at: new Date().toISOString().slice(0, 10) };
          try { window.localStorage.setItem(CK_KEY, JSON.stringify(all)); } catch (e) { /* ignore */ }
        }
        if (note) note.textContent = ok ? ('제 ' + no + ' 호 체크리스트를 복사했어요 · 내 체크리스트에 저장됨') : ('복사가 막혔어요. 체크리스트 상자를 길게 눌러 직접 복사해 주세요. 제 ' + no + ' 호는 저장했어요.');
        renderSaved();
      });
    });
  }

  /* ---------------------------------------------------------------- */
  /* Boot                                                              */
  /* ---------------------------------------------------------------- */

  document.addEventListener('DOMContentLoaded', function () {
    if (!storageTest()) { STORAGE_OK = false; showStorageNote(); }
    renderHeaderStats();
    var type = PAGE.type || 'static';
    if (type === 'daily') bootDaily();
    else if (type === 'archive') bootArchiveDate();
    else if (type === 'practice') bootPractice();
    else if (type === 'archive-list') initArchiveList();
    else if (type === 'about') initAbout();
    else if (type === 'find') initFind();
    else if (type === 'report') initReport();
  });
})();
