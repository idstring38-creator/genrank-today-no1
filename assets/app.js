/* 오늘의 1위 — 게임 동작 (바닐라 JS, 의존성 없음)
   정적 HTML로 먼저 그려 둔 화면을 이어받아, 오늘 날짜 문제 선택·입력 판정·힌트·결과·공유·기록을 처리한다. */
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
  /* Local storage                                                     */
  /* ---------------------------------------------------------------- */

  function defaultState() {
    return { v: 1, games: {}, stats: { played: 0, wins: 0, streak: 0, maxStreak: 0, totalScore: 0, lastWinDate: null } };
  }
  function loadState() {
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
    try { window.localStorage.setItem(LS_KEY, JSON.stringify(st)); } catch (e) { /* ignore */ }
  }

  function renderHeaderStats() {
    var el = $('#header-stats');
    if (!el) return;
    var s = loadState().stats;
    if (!s.played) { el.innerHTML = ''; return; }
    el.innerHTML = '연속 <strong>' + esc(s.streak) + '일</strong> · 누적 <strong>' + Number(s.totalScore || 0).toLocaleString() + '점</strong>' +
      '<br><span>' + esc(s.wins) + '/' + esc(s.played) + '승</span>';
  }

  /* ---------------------------------------------------------------- */
  /* Puzzle data loading                                               */
  /* ---------------------------------------------------------------- */

  function fetchPuzzles() {
    return fetch(ROOT + 'data/puzzles.json', { cache: 'no-cache' }).then(function (res) {
      if (!res.ok) throw new Error('HTTP ' + res.status);
      return res.json();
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

    /* reset + restore */
    resultEl.hidden = true;
    resultEl.innerHTML = '';
    bodyEl.hidden = false;
    endedEl.hidden = true;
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

    var index = {};
    (PAGE.entityIndex || []).forEach(function (n) { index[norm(n)] = n; });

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

    /* ---------- result ---------- */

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
          '<p class="model-pick">1위 지목 <strong>' + esc(pick.name || '-') + '</strong></p>' +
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
            '<div><dt>이 질문의 1위</dt><dd>' + esc(ans.display_name) + '</dd><dd class="sub">4주간 AI 답변 ' + ws.trials + '개 중 ' + ws.mentions + '개 언급 · 가중 언급률 ' + fmt1(ws.weighted_pct) + '%</dd></div>' +
            '<div><dt>' + esc(cat.name) + ' 카테고리 4주 종합 1위</dt><dd>' + esc(top1.name) + ' ' + fmt1(top1.score) + '점</dd><dd class="sub">' + catRankLine + '</dd></div>' +
          '</dl>' +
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
        '<p class="result-next"><a href="' + ROOT + 'index.html">오늘의 문제</a> · <a href="' + ROOT + 'archive/index.html">아카이브</a> · <a href="' + ROOT + 'practice/index.html">연습 모드</a></p>';
    }

    function copyShare(text) {
      var shareNote = $('#share-note');
      if (!shareNote) return;
      shareNote.classList.remove('is-error');
      function ok() { shareNote.textContent = '결과와 링크를 복사했어요. 친구에게 붙여 넣어 보세요.'; }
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
        shareNote.classList.add('is-error');
        shareNote.textContent = '자동 복사가 막혔어요. 위 결과 상자를 길게 눌러 직접 복사해 주세요.';
        var box = $('#share-text');
        if (box) {
          var range = document.createRange();
          range.selectNodeContents(box);
          var sel = window.getSelection();
          sel.removeAllRanges();
          sel.addRange(range);
        }
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(ok, fallback);
      } else {
        fallback();
      }
    }

    function showResult(win) {
      var streak = loadState().stats.streak || 0;
      resultEl.hidden = false;
      resultEl.innerHTML = resultHTML(win, streak);
      var shareText = buildShareText(win, streak);
      var shareBox = $('#share-text');
      if (shareBox) shareBox.textContent = shareText;
      var copyBtn = $('#share-copy');
      if (copyBtn) copyBtn.addEventListener('click', function () { copyShare(shareText); });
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
    fetchPuzzles().then(function (data) {
      PAGE.entityIndex = (data.meta && data.meta.entity_index) || PAGE.entityIndex;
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
    fetchPuzzles().then(function (data) {
      PAGE.entityIndex = (data.meta && data.meta.entity_index) || PAGE.entityIndex;
    }).catch(function () { /* embedded index remains */ });
  }

  function bootPractice() {
    var today = kstDate(0);
    fetchPuzzles().then(function (data) {
      PAGE.entityIndex = (data.meta && data.meta.entity_index) || PAGE.entityIndex;
      var ps = data.puzzles || [];
      var pool = ps.filter(function (x) { return x.date !== today; });
      if (!pool.length) pool = ps;
      var current = null;
      function start() {
        var next = pool[Math.floor(Math.random() * pool.length)];
        if (pool.length > 1 && current && next.slug === current.slug) {
          next = pool[(pool.indexOf(next) + 1) % pool.length];
        }
        current = next;
        applyPuzzleToShell(current, 'practice');
        var noteEl = $('#practice-note');
        if (noteEl) noteEl.textContent = '제 ' + current.no + ' 호 문제를 연습 중입니다. 연습 기록은 연속 일수와 누적 점수에 반영되지 않아요.';
        initGame(current, { mode: 'practice', isDaily: false });
      }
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

  document.addEventListener('DOMContentLoaded', function () {
    renderHeaderStats();
    var type = PAGE.type || 'static';
    if (type === 'daily') bootDaily();
    else if (type === 'archive') bootArchiveDate();
    else if (type === 'practice') bootPractice();
    else if (type === 'archive-list') initArchiveList();
    else if (type === 'about') initAbout();
  });
})();
