/* Управление кухонным экраном с пульта. Приложение вставляет этот файл в страницу после загрузки;
   сам сайт (и iPad) при этом не меняется. ES5 — встроенный браузер телевизора может быть старым. */
(function () {
  'use strict';
  if (window.ktBack) { return; }

  var css = document.createElement('style');
  css.textContent =
    'body{font-family:"Roboto Condensed","sans-serif-condensed","Arial Narrow",sans-serif}' +
    'button,h2,.date,.clock .tz,.calhead .ttl,.dayttl,table.cal th,#alarm .t{font-family:"Roboto Condensed","sans-serif-condensed","Arial Narrow",sans-serif}' +
    '.app{padding:12px 20px}' +                                   // телевизор может срезать края картинки
    '.col{scrollbar-width:none}.col::-webkit-scrollbar{display:none}' +
    '.ticker{left:40px;width:calc(50% - 60px);bottom:24px}' +
    '.quote{right:40px;width:calc(50% - 60px);bottom:24px}' +
    '.col.left,.col.right{padding-bottom:120px}' +
    '.tabs button{font-size:15px;padding:0 10px}' +
    '.topline{font-size:13px}.wx .day{font-size:16px}.wx td{font-size:16px}.wx td .hh{font-size:13px}' +
    '.item .lbl{font-size:16px}.newsitem .h{font-size:20px}.newsitem .m,.book .ba{font-size:14px}' +
    '.ticker .k,.quote .k{font-size:12px}.ticker .h,.quote .q{font-size:18px}' +
    '.note{width:176px;height:132px;font-size:16px}' +
    '.modal .box{width:760px}' +
    '#syncState,#quoteOn{white-space:nowrap}.topline{letter-spacing:1px}' +
    '#ktRing{position:fixed;z-index:60;pointer-events:none;border:3px solid #fff27a;border-radius:6px;display:none;' +
    'box-shadow:0 0 16px rgba(255,242,122,.9),inset 0 0 8px rgba(255,242,122,.5)}';
  document.head.appendChild(css);
  var ring = document.createElement('div'); ring.id = 'ktRing'; document.body.appendChild(ring);

  function $(id) { return document.getElementById(id); }
  function isText(el) { return !!el && (el.tagName === 'TEXTAREA' || (el.tagName === 'INPUT' && /^(text|password|)$/.test(el.type))); }
  function isPicker(el) { return !!el && el.tagName === 'INPUT' && /^(date|time)$/.test(el.type); }
  function editing() { return isText(document.activeElement); }

  /* Слой, внутри которого ходит рамка: сигнал, открытое окно или сам экран */
  function layer() {
    if ($('alarm').className === 'on') { return $('alarm'); }
    return document.querySelector('.modal.on') || document.body;
  }
  function items(root) {
    var all = root.querySelectorAll('button,input,textarea,[onclick]'), res = [], k, r;
    for (k = 0; k < all.length; k++) {
      if (all[k].disabled || (root === document.body && inside(all[k], '.modal,#alarm'))) { continue; }
      r = all[k].getBoundingClientRect();
      if (r.width > 0 && r.height > 0) { res.push(all[k]); }
    }
    return res;
  }
  function inside(el, sel) { return !!(el.closest ? el.closest(sel) : null); }

  /* Списки на странице перерисовываются целиком, поэтому помним не сам элемент, а его приметы */
  var cur = null, curKey = '', curRect = null, curLayer = null, saved = '';
  function keyOf(el) { return el.id ? '#' + el.id : el.tagName + '|' + (el.getAttribute('onclick') || '') ; }
  function setCur(el, scroll) {
    if (cur && cur !== el && isPicker(cur)) { cur.blur(); }
    cur = el; curKey = el ? keyOf(el) : '';
    if (!el) { ring.style.display = 'none'; return; }
    if (scroll) { reveal(el); }
    if (isPicker(el)) { el.focus(); }  // тогда «ОК» откроет системный выбор даты или времени
    place();
  }
  function reveal(el) {
    var box = el.closest ? el.closest('.col,.newsbody,.box') : null, r, b, bottom;
    if (!box) { return; }
    r = el.getBoundingClientRect(); b = box.getBoundingClientRect();
    bottom = b.bottom - (/\bcol\b/.test(box.className) && ($('quoteBox').style.display !== 'none' || /left/.test(box.className)) ? 125 : 15);
    if (r.top < b.top + 15) { box.scrollTop -= b.top + 15 - r.top + 60; }
    else if (r.bottom > bottom) { box.scrollTop += r.bottom - bottom + 60; }
  }
  function place() {
    if (!cur) { return; }
    var r = cur.getBoundingClientRect();
    curRect = { left: r.left, right: r.right, top: r.top, bottom: r.bottom };
    ring.style.display = 'block';
    ring.style.left = (r.left - 5) + 'px'; ring.style.top = (r.top - 5) + 'px';
    ring.style.width = (r.width + 10) + 'px'; ring.style.height = (r.height + 10) + 'px';
  }
  function byKey(list, key) { for (var k = 0; k < list.length; k++) { if (keyOf(list[k]) === key) { return list[k]; } } return null; }
  function nearest(list, r) {
    var best = null, bd = 1e9, k, q, d;
    for (k = 0; k < list.length; k++) {
      q = list[k].getBoundingClientRect();
      d = Math.abs(q.left - r.left) + Math.abs(q.top - r.top);
      if (d < bd) { bd = d; best = list[k]; }
    }
    return best;
  }
  function tabButton() { return document.querySelector('.tabs button.on'); }
  function refresh() {
    var root = layer(), list, el;
    if (root !== curLayer) {
      if (curLayer === document.body) { saved = curKey; }
      curLayer = root; list = items(root);
      if (root === document.body) { el = byKey(list, saved) || tabButton(); }
      else { el = root.querySelector('input,textarea,button.primary'); if (!el || !el.getBoundingClientRect().width) { el = list[0]; } }
      setCur(el, true); return;
    }
    if (cur && document.body.contains(cur) && cur.getBoundingClientRect().width > 0) { place(); return; }
    list = items(root);
    setCur(byKey(list, curKey) || (curRect ? nearest(list, curRect) : null) || tabButton(), false);
  }

  function isFixed(el) { return inside(el, '.ticker,.quote'); }
  function column(el) {
    if (!el.closest) { return null; }
    return el.closest('.ticker') ? document.querySelector('.col.left') : el.closest('.quote') ? document.querySelector('.col.right') : el.closest('.col');
  }
  function pick(dir) {
    var list = items(layer()), c = cur.getBoundingClientRect(), box = column(cur);
    var vert = dir === 'up' || dir === 'down', pass, k, el, r, main, side, score, best, bs, curFixed = isFixed(cur), fromTabs = inside(cur, '.tabs');
    for (pass = 0; pass < 2; pass++) {
      best = null; bs = 1e9;
      for (k = 0; k < list.length; k++) {
        el = list[k];
        if (el === cur || el.contains(cur) || cur.contains(el)) { continue; }
        // вверх-вниз сначала остаёмся в своей колонке и только потом выходим к строке внизу экрана
        if (pass === 0 && vert && box && !box.contains(el)) { continue; }
        r = el.getBoundingClientRect();
        if ((curFixed || !vert) && !isFixed(el) && (r.bottom < 0 || r.top > window.innerHeight - 110) && layer() === document.body) { continue; }
        if (dir === 'down') { main = r.top - c.bottom; } else if (dir === 'up') { main = c.top - r.bottom; }
        else if (dir === 'right') { main = r.left - c.right; } else { main = c.left - r.right; }
        if (main < -6) { continue; }
        side = vert ? Math.max(0, r.left - c.right, c.left - r.right) : Math.max(0, r.top - c.bottom, c.top - r.bottom);
        score = Math.max(0, main) + side * (vert ? (fromTabs ? 0.2 : 2) : 4) +
          (vert ? Math.abs(r.left - c.left) * 0.1 : Math.abs((r.top + r.bottom - c.top - c.bottom) / 2) * 0.3);
        if (score < bs) { bs = score; best = el; }
      }
      if (best && dir === 'up' && !fromTabs && inside(best, '.tabs')) { return tabButton() || best; } // вверх — к открытой вкладке
      if (best) { return best; }
    }
    return null;
  }
  function move(dir) {
    var el = pick(dir), box, d = dir === 'down' ? 1 : dir === 'up' ? -1 : 0;
    // длинный текст новости: сначала листаем его
    box = layer().querySelector('.newsbody');
    if (d && box && layer() !== document.body && box.scrollHeight > box.clientHeight + 4) {
      var before = box.scrollTop; box.scrollTop += d * 120;
      if (box.scrollTop !== before) { place(); return; }
    }
    if (el) { setCur(el, true); return; }
    box = cur.closest ? cur.closest('.col') : null;
    if (d && box) { box.scrollTop += d * 160; place(); }
  }
  function press() {
    if (isText(cur)) {
      // Настоящее касание поля: на одно только focus() из скрипта Android клавиатуру не показывает
      var r = cur.getBoundingClientRect();
      if (window.KitchenTV) { window.KitchenTV.tap((r.left + r.right) / 2 / window.innerWidth, (r.top + r.bottom) / 2 / window.innerHeight); }
      else { cur.focus(); }
      return;
    }
    cur.click(); refresh();
  }

  var DIRS = { 37: 'left', 38: 'up', 39: 'right', 40: 'down' };
  document.addEventListener('keydown', function (e) {
    var k = e.keyCode, dir = DIRS[k];
    if (k === 229) { return; }
    refresh(); if (!cur) { return; }
    if (editing()) {
      if (k === 38 || k === 40) { e.preventDefault(); document.activeElement.blur(); move(dir); }
      else if (k === 13 && document.activeElement.tagName !== 'TEXTAREA' && !document.activeElement.form) { e.preventDefault(); document.activeElement.blur(); move('down'); }
      return;
    }
    if (dir) { e.preventDefault(); e.stopPropagation(); move(dir); }
    else if (k === 13 && !isPicker(cur)) { e.preventDefault(); e.stopPropagation(); if (!e.repeat) { press(); } }
  }, true);

  /* «Назад»: закрыть то, что открыто; если закрывать нечего — вернуть false, и приложение закроется */
  window.ktBack = function () {
    if (editing()) { document.activeElement.blur(); return true; }
    if ($('alarm').className === 'on') { window.stopAlarm(); return true; }
    if (document.querySelector('.modal.on')) { window.closeModals(); return true; }
    if ($('panel-books').className.indexOf('on') > 0 && document.querySelector('#bookView button[onclick="closeBook()"]')) { window.closeBook(); return true; }
    return false;
  };

  /* Напоминание, время которого давно прошло (телевизор был выключен), на iPad уже прозвучало — не повторяем */
  function dropStale() {
    var m, n, now, age, guard = 0;
    while ($('alarm').className === 'on' && guard++ < 50) {
      m = /^Напоминание · (\d\d):(\d\d)/.exec($('alarmSub').textContent); if (!m) { return; }
      n = new Date(Date.now() + (180 + new Date().getTimezoneOffset()) * 60000);
      now = n.getHours() * 60 + n.getMinutes(); age = now - (m[1] * 60 + +m[2]);
      if (age < 3) { return; }
      window.stopAlarm();
    }
  }

  window.ktPause = function () { var a = $('audio'); if (a && !a.paused) { a.pause(); } };
  window.ktResume = function () { setTimeout(function () { if (window.syncNow) { window.syncNow(); } }, 1500); };

  /* Ключи с компьютера → память страницы (те же места, куда их пишут окна «Синхр» и «Настройка») */
  window.ktSetup = function (p) {
    try {
      if (p.sync_token) { localStorage.setItem('kt_sync', JSON.stringify({ token: p.sync_token, gist: null })); }
      if (p.igor_host) { localStorage.setItem('kt_igor_host', JSON.stringify(p.igor_host)); }
      if (p.igor_key) { localStorage.setItem('kt_igor_key', JSON.stringify(p.igor_key)); }
      return true;
    } catch (e) { return false; }
  };

  new MutationObserver(function (list) {
    for (var k = 0; k < list.length; k++) { if (list[k].target !== ring) { dropStale(); refresh(); return; } }
  }).observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['class', 'style'] });
  document.addEventListener('scroll', place, true);
  dropStale(); refresh();
})();
