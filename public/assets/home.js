/* The landing page: waitlist, invitations, the sample month in the phone.
   No library, no cookie, no analytics. The only request this page ever sends
   is the waitlist form. */
(function () {
  'use strict';

  var API = 'https://mita-production-production.up.railway.app';
  // Only the real site may write to the waitlist. A preview or a local copy
  // says so and sends nothing.
  var LIVE = /^(www\.)?mitafinance\.com$/.test(location.hostname);
  var calm = matchMedia('(prefers-reduced-motion: reduce)');
  var invited = (new URLSearchParams(location.search).get('ref') || '').trim().slice(0, 12);
  var $ = function (id) { return document.getElementById(id); };

  /* ── Header, reveal, the ring behind the cursor ─────────────────── */
  var nav = $('nav');
  function onScroll() { nav.classList.toggle('scrolled', scrollY > 24); }
  addEventListener('scroll', onScroll, { passive: true });
  onScroll();

  if ('IntersectionObserver' in window && !calm.matches) {
    var watch = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.remove('wait');
          watch.unobserve(entry.target);
        }
      });
    }, { threshold: 0.06 });
    document.querySelectorAll('.reveal').forEach(function (el) {
      if (el.getBoundingClientRect().top > innerHeight) {
        el.classList.add('wait');
        watch.observe(el);
      }
    });
  }

  if (matchMedia('(hover: hover) and (pointer: fine)').matches && !calm.matches) {
    var ring = document.createElement('div');
    ring.id = 'curRing';
    ring.className = 'cur-ring';
    ring.setAttribute('aria-hidden', 'true');
    document.body.appendChild(ring);
    var to = { x: 0, y: 0 }, at = { x: 0, y: 0 }, moving = false;
    var follow = function () {
      at.x += (to.x - at.x) * 0.16;
      at.y += (to.y - at.y) * 0.16;
      ring.style.transform = 'translate(' + at.x + 'px,' + at.y + 'px)';
      moving = Math.abs(to.x - at.x) + Math.abs(to.y - at.y) > 0.5;
      if (moving) requestAnimationFrame(follow);
    };
    addEventListener('mousemove', function (e) {
      to = { x: e.clientX, y: e.clientY };
      if (!ring.classList.contains('on')) { at = { x: to.x, y: to.y }; ring.classList.add('on'); }
      if (!moving) { moving = true; requestAnimationFrame(follow); }
    }, { passive: true });
  }

  /* ── The moving line: loops only here, stops on request ─────────── */
  var track = $('tTrack');
  if (!calm.matches) {
    Array.from(track.children).forEach(function (li) {
      var copy = li.cloneNode(true);
      copy.className = 'dup';
      copy.setAttribute('aria-hidden', 'true');
      track.appendChild(copy);
    });
    track.classList.add('run');
  }
  $('tBtn').addEventListener('click', function () {
    var paused = $('ticker').classList.toggle('paused');
    this.setAttribute('aria-pressed', String(paused));
  });

  /* ── Waitlist ───────────────────────────────────────────────────── */
  if (invited) $('badgeText').textContent = 'A friend invited you. Join the early access list.';

  var SAY = {
    empty: 'Enter your email address.',
    bad: 'That doesn’t look like an email address. Check it and try again.',
    409: 'This email is already on the waitlist.',
    422: 'That doesn’t look like an email address. Check it and try again.',
    429: 'Too many tries. Wait a few minutes and try again.',
    other: 'Something went wrong on our side. Try again in a few minutes.',
    offline: 'No connection. Check your internet and try again.',
    preview: 'This is a preview of the site. Nothing was sent.'
  };

  function say(form, text) {
    var box = document.querySelector('[data-err="' + form.dataset.slot + '"]');
    var input = form.elements.email;
    box.textContent = text || '';
    form.classList.toggle('bad', Boolean(text));
    if (text) input.setAttribute('aria-invalid', 'true'); else input.removeAttribute('aria-invalid');
  }

  function join(event) {
    event.preventDefault();
    var form = event.currentTarget;
    var button = form.querySelector('button');
    if (button.classList.contains('loading')) return;
    var email = form.elements.email.value.trim();
    say(form, '');
    if (!email || !form.elements.email.checkValidity()) {
      say(form, email ? SAY.bad : SAY.empty);
      form.elements.email.focus();
      return;
    }
    if (!LIVE) { say(form, SAY.preview); return; }
    var body = { email: email };
    if (invited) body.ref_code = invited;
    button.classList.add('loading');
    button.setAttribute('aria-busy', 'true');
    fetch(API + '/api/waitlist/join', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body)
    }).then(function (res) {
      if (!res.ok) { say(form, SAY[res.status] || SAY.other); return null; }
      return res.json();
    }).then(function (data) {
      if (data) joined(form.dataset.slot, data);
    }).catch(function () {
      say(form, SAY.offline);
    }).then(function () {
      button.classList.remove('loading');
      button.removeAttribute('aria-busy');
    });
  }

  function joined(slot, data) {
    var p = slot === 'hero' ? 'h' : 'c';
    var total = Number(data.total_signups).toLocaleString('en-US');
    $(p + 'Pos').textContent = '#' + Number(data.effective_position).toLocaleString('en-US');
    $(p + 'Total').textContent = total;
    $(p + 'Link').textContent = data.referral_link;
    $(slot + 'FormWrap').hidden = true;
    if (slot === 'hero') $('heroSocial').hidden = true;
    else { $('totalCount').textContent = total; $('heroTotal').hidden = false; }
    var card = $(slot + 'Success');
    card.hidden = false;
    card.focus();
    if (data.ref_code) history.replaceState(null, '', location.pathname + '?ref=' + encodeURIComponent(data.ref_code));
    boom();
  }

  ['heroForm', 'ctaForm'].forEach(function (id) {
    $(id).addEventListener('submit', join);
    $(id).querySelector('button').disabled = false;
  });

  document.querySelectorAll('[data-copy]').forEach(function (button) {
    var label = button.firstChild;
    button.addEventListener('click', function () {
      var source = $(button.dataset.copy);
      var done = function () {
        label.textContent = 'Copied';
        setTimeout(function () { label.textContent = 'Copy'; }, 2000);
      };
      // The clipboard API exists only on a secure (https) page.
      if (navigator.clipboard) navigator.clipboard.writeText(source.textContent).then(done, byHand);
      else byHand();
      function byHand() {
        var range = document.createRange();
        range.selectNodeContents(source);
        var selection = getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
        if (document.execCommand('copy')) done();
      }
    });
  });

  function boom() {
    if (calm.matches) return;
    var box = $('confetti');
    var colors = ['#FFD25F', '#14B8A6', '#6B73FF', '#193C57', '#F44336'];
    for (var i = 0; i < 90; i++) {
      var bit = document.createElement('i');
      var size = Math.random() * 10 + 5;
      bit.className = 'cp';
      bit.style.left = Math.random() * 100 + '%';
      bit.style.width = size + 'px';
      bit.style.height = size * (Math.random() + 0.6) + 'px';
      bit.style.background = colors[i % colors.length];
      bit.style.borderRadius = i % 2 ? '50%' : '2px';
      bit.style.animationDelay = i * 0.02 + 's';
      bit.style.animationDuration = Math.random() * 1.5 + 2.2 + 's';
      box.appendChild(bit);
    }
    setTimeout(function () { box.textContent = ''; }, 6500);
  }

  /* ── The sample month ───────────────────────────────────────────────
     Bills on their dates, savings kept, and what is left spread over the
     days it is usually spent on. Whole cents: the parts always add up to
     the income. Shares and dates are this page's example, not advice. */
  var now = new Date();
  var YEAR = now.getFullYear(), MONTH = now.getMonth();
  var MONTH_NAME = new Date(YEAR, MONTH, 1).toLocaleDateString('en-US', { month: 'long' });
  var DAYS = new Date(YEAR, MONTH + 1, 0).getDate();
  var BILLS = [{ name: 'Rent', share: 80, day: 1 }, { name: 'Other bills', share: 20, day: 5 }];
  var EVERYDAY = [
    { name: 'Groceries', share: 24, dow: [3, 6] },
    { name: 'Eating out', share: 12, dow: [5, 6] },
    { name: 'Getting around', share: 14, dow: [1, 2, 3, 4, 5] },
    { name: 'Coffee', share: 5, dow: [1, 2, 3, 4, 5] },
    { name: 'Fun', share: 9, dow: [0] },
    { name: 'Health', share: 9, days: [8, 17, 26] },
    { name: 'Household', share: 8, days: [3, 14, 24] },
    { name: 'Clothing', share: 7, days: [10, 21] },
    { name: 'Personal care', share: 5, days: [7, 20] },
    { name: 'Gifts', share: 3, days: [15] },
    { name: 'Everything else', share: 4, days: [6, 16, 27] }
  ];
  var plan = null;          // { income, bills, savings, everyday, days: {1: [...]} }
  var typed = { income: 5000, bills: 1500, savings: 500 };
  var opened = null;        // the date whose details are shown

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (key) {
      if (key === 'text') node.textContent = attrs.text;
      else if (key === 'on') node.addEventListener('click', attrs.on);
      else node.setAttribute(key, attrs[key]);
    });
    (children || []).forEach(function (child) { node.appendChild(child); });
    return node;
  }
  function money(cents) {
    return (cents / 100).toLocaleString('en-US', { style: 'currency', currency: 'USD' });
  }
  function whole(cents) {
    return (cents / 100).toLocaleString('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 });
  }
  function short(cents) {
    var usd = Math.round(cents / 100);
    if (usd < 1000) return '$' + usd;
    return '$' + (usd < 10000 ? Math.round(usd / 100) / 10 : Math.round(usd / 1000)) + 'k';
  }
  // Whole cents by weight; what rounding leaves goes to the largest remainders.
  function split(total, weights) {
    var sum = weights.reduce(function (a, b) { return a + b; }, 0);
    var parts = weights.map(function (w) { return Math.floor(total * w / sum); });
    var rest = total - parts.reduce(function (a, b) { return a + b; }, 0);
    weights.map(function (w, i) { return { i: i, r: (total * w) % sum }; })
      .sort(function (a, b) { return b.r - a.r || a.i - b.i; })
      .slice(0, rest).forEach(function (x) { parts[x.i] += 1; });
    return parts;
  }
  function datesOf(line) {
    if (line.days) return line.days;
    var out = [];
    for (var d = 1; d <= DAYS; d++) if (line.dow.indexOf(new Date(YEAR, MONTH, d).getDay()) >= 0) out.push(d);
    return out;
  }
  function shares(lines) { return lines.map(function (l) { return l.share; }); }

  function build(income, bills, savings) {
    var days = {}, d;
    for (d = 1; d <= DAYS; d++) days[d] = [];
    split(bills, shares(BILLS)).forEach(function (cents, i) {
      if (cents) days[BILLS[i].day].push({ name: BILLS[i].name, cents: cents, fixed: true });
    });
    var everyday = income - bills - savings;
    split(everyday, shares(EVERYDAY)).forEach(function (cents, i) {
      var dates = datesOf(EVERYDAY[i]);
      split(cents, dates.map(function () { return 1; })).forEach(function (part, k) {
        if (part) days[dates[k]].push({ name: EVERYDAY[i].name, cents: part, fixed: false });
      });
    });
    return { income: income, bills: bills, savings: savings, everyday: everyday, days: days };
  }
  function sumOf(d) { return plan.days[d].reduce(function (a, l) { return a + l.cents; }, 0); }

  function show(ids) {
    ['phOnboard', 'phBc', 'phCal', 'phPanel'].forEach(function (id) { $(id).hidden = ids.indexOf(id) < 0; });
    $('phScroll').scrollTop = 0;
  }
  function fill(id, nodes) {
    var box = $(id);
    box.textContent = '';
    nodes.forEach(function (n) { box.appendChild(n); });
  }

  var mark = document.querySelector('.nav-brand svg').cloneNode(true);
  mark.setAttribute('class', 'mark');
  mark.setAttribute('viewBox', '0 0 73 71');
  mark.removeChild(mark.lastElementChild);   // the wordmark: only the mark here

  function field(id, label, value) {
    var input = el('input', { id: id, type: 'number', inputmode: 'numeric', min: '0', max: '1000000', step: '50', value: String(value) });
    return el('label', { class: 'ph-field' }, [
      el('span', { text: label }),
      el('div', { class: 'ph-iw' }, [el('b', { text: '$', 'aria-hidden': 'true' }), input])
    ]);
  }

  function ask(focus) {
    var form = el('form', { novalidate: '' }, [
      el('div', { class: 'ph-top' }, [mark, el('div', {}, [
        el('h2', { class: 'ph-h', id: 'obH', tabindex: '-1', text: 'Try MITA' }),
        el('p', { class: 'ph-sub', text: 'Your ' + MONTH_NAME + ', day by day' })
      ])]),
      field('obIncome', 'Monthly income, after tax', typed.income),
      field('obFixed', 'Rent and regular bills', typed.bills),
      field('obSav', 'What you want to save', typed.savings),
      el('p', { class: 'ph-err', id: 'obErr', role: 'alert', hidden: '' }),
      el('button', { type: 'submit', class: 'btn ph-go', text: 'See my ' + MONTH_NAME + ' plan' }),
      el('p', { class: 'ph-foot', text: 'Example dates and categories. In MITA, you choose your own.' })
    ]);
    form.addEventListener('submit', function (e) { e.preventDefault(); calculate(); });
    fill('phOnboard', [form]);
    show(['phOnboard']);
    if (focus) $('obH').focus({ preventScroll: true });
  }

  function calculate() {
    var read = function (id) { var v = parseFloat($(id).value); return isFinite(v) && v >= 0 ? Math.min(v, 1e6) : 0; };
    var error = $('obErr');
    typed = { income: read('obIncome'), bills: read('obFixed'), savings: read('obSav') };
    var cents = [typed.income, typed.bills, typed.savings].map(function (v) { return Math.round(v * 100); });
    var over = cents[1] + cents[2] - cents[0];
    if (!cents[0] || over >= 0) {
      error.textContent = !cents[0] ? 'Enter your monthly income.'
        : over ? 'Bills and savings are ' + money(over) + ' more than your income.'
          : 'Bills and savings take all of your income.';
      error.hidden = false;
      $('obIncome').focus();
      return;
    }
    plan = build(cents[0], cents[1], cents[2]);
    calendar(true);
  }

  function kind(d, typical) {
    var sum = sumOf(d);
    if (!sum) return 'none';
    if (plan.days[d].some(function (l) { return l.fixed; })) return 'bill';
    return sum > typical * 1.6 ? 'big' : 'some';
  }

  function calendar(focus) {
    var typical = plan.everyday / DAYS;
    var bar = el('div', { class: 'bc-bar', 'aria-hidden': 'true' }, [el('i', { class: 'b1' }), el('i', { class: 'b2' }), el('i', { class: 'b3' })]);
    [plan.bills, plan.savings, plan.everyday].forEach(function (c, i) { bar.children[i].style.flex = String(Math.max(c, 1)); });
    fill('phBc', [el('div', { class: 'bc' }, [
      el('p', { class: 'bc-lbl', text: 'Income in ' + MONTH_NAME }),
      el('p', { class: 'bc-amt', text: whole(plan.income) }),
      bar,
      el('div', { class: 'bc-k' }, [['k1', 'Bills', plan.bills], ['k2', 'Savings', plan.savings], ['k3', 'Everyday', plan.everyday]].map(function (x) {
        var box = el('div', { class: x[0] });
        box.appendChild(document.createTextNode(x[1]));
        box.appendChild(el('b', { text: whole(x[2]) }));
        return box;
      }))
    ])]);
    var cells = [];
    for (var i = 0; i < new Date(YEAR, MONTH, 1).getDay(); i++) cells.push(el('span', { 'aria-hidden': 'true' }));
    for (var d = 1; d <= DAYS; d++) cells.push(dayButton(d, kind(d, typical)));
    fill('phCal', [
      el('div', { class: 'cal-hd' }, [
        el('h2', { class: 'cal-mo', id: 'calMo', tabindex: '-1', text: MONTH_NAME + ' ' + YEAR }),
        el('button', { type: 'button', class: 'ph-link', text: 'Change numbers', on: function () { ask(true); } })
      ]),
      el('div', { class: 'cal-wk', 'aria-hidden': 'true' }, ['S', 'M', 'T', 'W', 'T', 'F', 'S'].map(function (w) { return el('span', { text: w }); })),
      el('div', { class: 'cal-grid' }, cells),
      el('p', { class: 'ph-legend' }, [el('span', { class: 'l1', text: 'Bills' }), el('span', { class: 'l2', text: 'Bigger day' }), el('span', { class: 'l3', text: 'Everyday' })]),
      el('p', { class: 'ph-hint', text: 'Tap a day to see what’s planned.' })
    ]);
    show(['phBc', 'phCal']);
    if (focus) $('calMo').focus({ preventScroll: true });
    else if (opened) $('day' + opened).focus({ preventScroll: true });
  }

  function dayButton(d, cls) {
    var sum = sumOf(d);
    return el('button', {
      type: 'button', id: 'day' + d, class: 'd ' + cls,
      'aria-label': MONTH_NAME + ' ' + d + ', ' + (sum ? money(sum) + ' planned' : 'nothing planned'),
      on: function () { day(d); }
    }, [el('span', { class: 'n', text: String(d) })].concat(sum ? [el('span', { class: 'a', text: short(sum) })] : []));
  }

  function day(d) {
    opened = d;
    var lines = plan.days[d], sum = sumOf(d);
    var most = Math.max.apply(null, lines.map(function (l) { return l.cents; }).concat(1));
    var list = el('ul', {}, lines.map(function (l) {
      var bar = el('i', { 'aria-hidden': 'true' });
      bar.style.setProperty('--w', (l.cents / most * 100).toFixed(1) + '%');
      return el('li', { class: l.fixed ? 'fixed' : '' }, [el('span', { text: l.name }), el('b', { text: money(l.cents) }), bar]);
    }));
    fill('phPanel', [
      el('button', { type: 'button', class: 'ph-link', text: '← Back to ' + MONTH_NAME, on: function () { calendar(false); } }),
      el('div', { class: 'day' }, [
        el('div', { class: 'day-hd' }, [
          el('h2', { class: 'cal-mo', id: 'dayH', tabindex: '-1', text: new Date(YEAR, MONTH, d).toLocaleDateString('en-US', { weekday: 'long', month: 'short', day: 'numeric' }) }),
          el('span', { class: 'day-sum', text: money(sum) })
        ]),
        lines.length ? list : el('p', { text: 'Nothing planned for this day.' })
      ])
    ]);
    show(['phPanel']);
    $('dayH').focus({ preventScroll: true });
  }

  // The two globals the site's guide (CLAUDE.md) promises.
  window.mitaDay = function (d) { if (plan && plan.days[d]) day(d); };
  window.mitaBack = function () { if (plan) calendar(false); };

  plan = build(typed.income * 100, typed.bills * 100, typed.savings * 100);
  ask(false);
})();
