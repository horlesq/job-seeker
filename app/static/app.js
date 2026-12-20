// job-seeker: small progressive enhancements. Everything works without JavaScript.

// Busy state on forms that start slow work (AI calls, uploads, runs)
document.querySelectorAll('form[data-busy]').forEach((f) => {
  f.addEventListener('submit', (e) => {
    const b = e.submitter || f.querySelector('button:not([type=button])');
    if (!b || b.hasAttribute('data-nobusy')) return;   // downloads don't leave the page
    setTimeout(() => { b.classList.add('is-busy'); b.setAttribute('aria-busy', 'true'); }, 0);
  });
});

// Copy buttons on the draft
document.querySelectorAll('[data-copy]').forEach((btn) => {
  btn.addEventListener('click', async () => {
    const el = document.getElementById(btn.dataset.copy);
    const label = btn.querySelector('span');
    try {
      await navigator.clipboard.writeText(el.value);
      label.textContent = 'Copied';
    } catch {
      el.select();
      label.textContent = 'Press Ctrl+C';
    }
    setTimeout(() => { label.textContent = 'Copy'; }, 1800);
  });
});

// AI form: show the key / base URL fields only when the provider needs them, and the default model as a placeholder
const aiform = document.getElementById('aiform');
if (aiform) {
  const savedNow = !!aiform.querySelector('.secret-set:not([hidden])');
  const sync = () => {
    const r = aiform.querySelector('input[name=provider]:checked');
    if (!r) return;
    const key = aiform.querySelector('[data-show=key]');
    const base = aiform.querySelector('[data-show=base]');
    if (key) key.hidden = r.dataset.key === '0' && r.value !== 'custom';
    if (base) base.hidden = r.value === 'anthropic';
    const bu = aiform.querySelector('#base_url');
    if (bu) bu.placeholder = r.dataset.base || 'https://your-server/v1';
    aiform.querySelector('#score_model').placeholder = r.dataset.model || 'model name (required)';
    aiform.querySelector('#draft_model').placeholder = r.dataset.model || 'same as scoring';
    const k = aiform.querySelector('#api_key');   // each provider has its own saved key
    const saved = aiform.querySelector('.secret-set');
    if (k && saved) {
      const has = r.defaultChecked ? savedNow : r.dataset.hasKey === '1';
      k.placeholder = has ? 'Saved. Leave empty to keep it.' : 'Paste your key';
      saved.hidden = !has;
    }
  };
  aiform.addEventListener('change', sync);
  sync();
}

// Runs page: follow the running search
const runs = document.getElementById('runs');
if (runs && runs.dataset.running === '1') {
  const log = document.getElementById('log');
  const status = document.getElementById('status');
  const counts = document.getElementById('counts');
  const labels = [['new', 'new'], ['filtered', 'filtered'], ['scored', 'scored'], ['matches', 'matches'], ['drafted', 'drafts'], ['errors', 'errors']];
  const tick = async () => {
    try {
      const r = await (await fetch('/runs/status', { cache: 'no-store' })).json();
      if (r.run) {
        const stick = log.scrollTop + log.clientHeight >= log.scrollHeight - 8;
        log.textContent = r.run.log || 'Starting…';
        if (stick) log.scrollTop = log.scrollHeight;
        status.textContent = r.run.status;
        status.className = 'badge badge--' + r.run.status;
        const c = JSON.parse(r.run.counts || '{}');
        counts.innerHTML = labels.map(([k, l]) => `<span${k === 'matches' && c[k] ? ' class="is-match"' : ''}><b>${c[k] || 0}</b>${l}</span>`).join('');
      }
      if (r.running) setTimeout(tick, 2000); else location.reload();
    } catch { setTimeout(tick, 5000); }
  };
  setTimeout(tick, 1500);
}

// Update page: follow the download, then wait for the new version to answer and reload
const updating = document.getElementById('updating');
if (updating) {
  const from = updating.dataset.version;
  const text = document.getElementById('u-text');
  const err = document.getElementById('u-error');
  const tick = async () => {
    try {
      const r = await (await fetch('/version', { cache: 'no-store' })).json();
      if (r.version !== from) { location.href = '/matches?msg=' + encodeURIComponent('Updated to Job Seeker ' + r.version + '.'); return; }
      if (r.update.status === 'error') {
        err.hidden = false; err.textContent = 'The update failed: ' + r.update.error + ' Your current version still works.';
        updating.querySelector('.spinner').hidden = true; return;
      }
      if (r.update.status === 'installing') text.textContent = 'Installing. Job Seeker opens again by itself in a moment.';
    } catch { text.textContent = 'Installing. Job Seeker opens again by itself in a moment.'; }
    setTimeout(tick, 1500);
  };
  setTimeout(tick, 1000);
}
