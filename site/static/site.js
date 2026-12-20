// Job Seeker website. Everything works without JavaScript; this adds the right download for your system,
// the latest release from GitHub, the sample-morning switch, and small conveniences in the docs.
(() => {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const store = {
    get(k) { try { return JSON.parse(sessionStorage.getItem(k)); } catch { return null; } },
    set(k, v) { try { sessionStorage.setItem(k, JSON.stringify(v)); } catch { /* private mode */ } },
  };
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

  // ---------- top bar border once the page scrolls ----------
  const top = $('.top');
  if (top && !top.classList.contains('top--docs')) {
    const onScroll = () => top.classList.toggle('is-stuck', window.scrollY > 8);
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
  }

  // ---------- downloads ----------
  const REPO = 'horlesq/job-seeker';
  const OS_NAME = { win: 'Windows', mac: 'macOS', linux: 'Linux' };
  const MATCH = { win: /^Job-Seeker-Setup-.*\.exe$/, mac: /macOS\.dmg$/, macintel: /macOS-Intel\.dmg$/, linux: /linux-x64\.tar\.gz$/, sums: /^SHA256SUMS\.txt$/ };

  function detectOS() {
    const ua = navigator.userAgent || '';
    const p = (navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || '';
    if (/Android|iPhone|iPad|iPod/i.test(ua) || (p === 'MacIntel' && navigator.maxTouchPoints > 1)) return 'mobile';
    if (/Win/i.test(p) || /Windows/i.test(ua)) return 'win';
    if (/Mac/i.test(p) || /Mac OS X/i.test(ua)) return 'mac';
    if (/Linux|X11|CrOS/i.test(p + ua)) return 'linux';
    return '';
  }

  // static links and sizes, as built into the page; replaced by the latest release when GitHub answers
  const assets = {};
  $$('[data-asset]').forEach((a) => { assets[a.dataset.asset] = { url: a.href, name: (a.href.split('/').pop() || ''), size: '' }; });
  $$('[data-file]').forEach((el) => {
    const k = el.dataset.file;
    const m = el.textContent.split('·');
    if (assets[k]) assets[k].size = (m[1] || '').trim();
  });
  let version = ($('[data-version]') || {}).textContent || '';
  const os = detectOS();

  function mb(bytes) { return `${Math.round(bytes / 1048576)} MB`; }

  function paint() {
    $$('[data-asset]').forEach((a) => { const x = assets[a.dataset.asset]; if (x) a.href = x.url; });
    $$('[data-file]').forEach((el) => { const x = assets[el.dataset.file]; if (x) el.textContent = `${x.name} · ${x.size}`; });
    $$('[data-version]').forEach((el) => { el.textContent = version; });
    const mine = assets[os];
    $$('[data-dl]').forEach((a) => {
      if (mine) {
        a.href = mine.url;
        const label = $('[data-dl-label]', a);
        if (label) label.textContent = `Download for ${OS_NAME[os]}`;
      }
    });
    $$('[data-dl-meta]').forEach((el) => {
      if (mine && os === 'mac' && assets.macintel) {
        el.innerHTML = `v${esc(version)} · ${esc(mine.size)} · for Apple silicon<br><a href="${esc(assets.macintel.url)}">Intel Mac</a> · <a href="#download">Other systems</a>`;
      } else if (mine) {
        el.innerHTML = `v${esc(version)} · ${esc(mine.size)} · free<br><a href="#download">Other systems and Docker</a>`;
      } else if (os === 'mobile') {
        el.innerHTML = 'For Windows, macOS and Linux computers<br><a href="#download">See the downloads</a>';
      }
    });
    $$('.dl__row').forEach((r) => r.classList.toggle('is-you', r.dataset.os === os));
  }

  function applyRelease(rel) {
    if (!rel || !rel.tag_name || !Array.isArray(rel.assets)) return;
    version = String(rel.tag_name).replace(/^v/, '');
    for (const [k, re] of Object.entries(MATCH)) {
      const a = rel.assets.find((x) => re.test(x.name));
      if (a) assets[k] = { url: a.browser_download_url, name: a.name, size: mb(a.size) };
    }
    paint();
  }

  if ($('[data-dl]') || $('[data-asset]')) {
    paint();
    const cached = store.get('js-release');
    if (cached && Date.now() - cached.at < 30 * 60 * 1000) {
      applyRelease(cached.rel);
    } else if (window.fetch) {
      fetch(`https://api.github.com/repos/${REPO}/releases/latest`, { headers: { Accept: 'application/vnd.github+json' } })
        .then((r) => (r.ok ? r.json() : null))
        .then((rel) => {
          if (!rel) return;
          const slim = { tag_name: rel.tag_name, assets: (rel.assets || []).map((a) => ({ name: a.name, size: a.size, browser_download_url: a.browser_download_url })) };
          store.set('js-release', { at: Date.now(), rel: slim });
          applyRelease(slim);
        })
        .catch(() => { /* offline or rate limited: the built-in links still work */ });
    }
  }

  // ---------- the sample morning ----------
  const dataEl = $('#fields-data');
  if (dataEl) {
    const FIELDS = JSON.parse(dataEl.textContent);
    const icon = (path) => `<svg class="icon" viewBox="0 0 24 24" aria-hidden="true">${path}</svg>`;
    const CHECK = '<path d="M20 6 9 17l-5-5"/>';
    const fmt = (x) => x.toLocaleString('en-US');
    const fit = (s) => {
      const k = s >= 7 ? 'match' : s >= 4 ? 'mid' : 'lo';
      const ticks = Array.from({ length: 10 }, (_, t) => `<i style="--k:${t}"${t < s ? ' class="on"' : ''}></i>`).join('');
      return `<div class="fit fit--${k}" role="img" aria-label="Fit ${s} out of 10${k === 'match' ? ', a match' : ''}"><span class="fit__n">${s}<small>/10</small></span><span class="fit__ticks" aria-hidden="true">${ticks}</span></div>`;
    };
    const list = $('.matches');
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    function draw(root) {   // ticks fill left to right, like the score being written
      if (reduce) return;
      root.classList.add('is-drawing');
      requestAnimationFrame(() => requestAnimationFrame(() => root.classList.remove('is-drawing')));
    }

    function render(key) {
      const f = FIELDS[key];
      if (!f) return;
      list.innerHTML = f.jobs.map((j, i) => `<li class="m" style="--i:${i}">${fit(j.score)}<div><div class="m__title">${esc(j.title)}</div>`
        + `<div class="m__meta"><span>${esc(j.company)}</span><span>${esc(j.place)}</span></div><p class="m__reason">${j.reason}</p></div>`
        + `<div class="m__side"><span class="chip chip--draft">${icon(CHECK)}Draft ready${j.lang ? ` · ${esc(j.lang)}` : ''}</span></div></li>`).join('');
      $('[data-matches]').textContent = f.matches;
      $('[data-new]').textContent = fmt(f.new);
      $('[data-done]').textContent = f.done;
      $('[data-funnel]').innerHTML = `<li><span><b>${fmt(f.new)}</b> new</span></li><li><span><b>${fmt(f.dropped)}</b> dropped by your rules</span></li>`
        + `<li><span><b>${fmt(f.scored)}</b> scored</span></li><li class="is-match"><span><b>${f.matches}</b> matches</span></li>`;
      $('[data-log]').innerHTML = f.log.map((l) => `<span class="t">${l.t}</span> <span${l.c ? ' class="hi"' : ''}>${esc(l.m)}</span>`).join('\n');
      const bar = (label, n, cls = '') => `<li${cls ? ` class="${cls}"` : ''}><span class="drops__label">${esc(label)}</span><span class="drops__n">${fmt(n)}</span>`
        + `<span class="drops__bar"><i style="--w:${(n / f.new * 100).toFixed(2)}%"></i></span></li>`;
      $('[data-drops]').innerHTML = '<li class="drops__group">Dropped by your rules, before any AI call</li>'
        + f.drops.map((d) => bar(d.label, d.n)).join('')
        + '<li class="drops__group">Sent to your AI</li>' + bar('scored against your resume', f.scored, 'is-ai')
        + bar('matches, 7 or more: drafts written', f.matches, 'is-match');
      $('[data-where]').textContent = f.where;
      draw(list);
    }

    const buttons = $$('[data-field]');
    buttons.forEach((b) => b.addEventListener('click', () => {
      if (b.getAttribute('aria-pressed') === 'true') return;
      buttons.forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
      if (reduce) { render(b.dataset.field); return; }
      list.classList.add('is-swapping');
      setTimeout(() => { render(b.dataset.field); requestAnimationFrame(() => list.classList.remove('is-swapping')); }, 180);
    }));
    // arrow keys move along the field switch
    $('.fields') && $('.fields').addEventListener('keydown', (e) => {
      if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
      const i = buttons.indexOf(document.activeElement);
      if (i < 0) return;
      const next = buttons[(i + (e.key === 'ArrowRight' ? 1 : buttons.length - 1)) % buttons.length];
      next.focus();
      next.click();
      e.preventDefault();
    });
    draw(list);
  }

  // ---------- segmented switch (email / tailored resume) ----------
  const seg = $$('[data-seg]');
  seg.forEach((b) => b.addEventListener('click', () => {
    seg.forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    $$('[data-pane]').forEach((p) => { p.hidden = p.dataset.pane !== b.dataset.seg; });
  }));

  // ---------- docs: copy buttons and the "on this page" highlight ----------
  $$('.doc pre').forEach((pre) => {
    if (!navigator.clipboard) return;
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'copy';
    b.textContent = 'Copy';
    b.addEventListener('click', () => {
      navigator.clipboard.writeText(pre.innerText.replace(/\n?Copy(ied)?$/, '').trim()).then(() => {
        b.textContent = 'Copied';
        setTimeout(() => { b.textContent = 'Copy'; }, 1400);
      }).catch(() => {});
    });
    pre.appendChild(b);
  });
  const tocLinks = $$('.toc a');
  if (tocLinks.length && 'IntersectionObserver' in window) {
    const byId = new Map(tocLinks.map((a) => [decodeURIComponent(a.hash.slice(1)), a]));
    const seen = new Set();
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => (e.isIntersecting ? seen.add(e.target.id) : seen.delete(e.target.id)));
      const first = [...byId.keys()].find((id) => seen.has(id));
      if (first) tocLinks.forEach((a) => a.classList.toggle('is-on', a === byId.get(first)));
    }, { rootMargin: '-80px 0px -60% 0px' });
    byId.forEach((_, id) => { const h = document.getElementById(id); if (h) io.observe(h); });
  }
})();
