// Job Seeker website. Everything works without JavaScript; this adds the right download for your system,
// the latest release from GitHub, and small conveniences in the docs.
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
  $$('[data-size]').forEach((el) => { if (assets[el.dataset.size]) assets[el.dataset.size].size = el.textContent.trim(); });
  let version = ($('[data-version]') || {}).textContent || '';
  const os = detectOS();

  function mb(bytes) { return `${Math.round(bytes / 1048576)} MB`; }

  function paint() {
    $$('[data-asset]').forEach((a) => { const x = assets[a.dataset.asset]; if (x) a.href = x.url; });
    $$('[data-size]').forEach((el) => { const x = assets[el.dataset.size]; if (x && x.size) el.textContent = x.size; });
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
        el.innerHTML = `Free · v${esc(version)} · ${esc(mine.size)} · Apple silicon · <a href="${esc(assets.macintel.url)}">Intel Mac</a>`;
      } else if (mine) {
        el.innerHTML = `Free · v${esc(version)} · ${esc(mine.size)} · <a href="#download">Other systems</a>`;
      } else if (os === 'mobile') {
        el.innerHTML = 'Free · for Windows, macOS and Linux computers';
      }
    });
    $$('.os__tile').forEach((r) => r.classList.toggle('is-you', r.dataset.os === os));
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
