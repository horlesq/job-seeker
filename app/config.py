"""Settings: defaults merged with what the user saved (stored in SQLite), secrets overridable by environment variables."""
import copy
import os

from . import db

# the desktop app runs on the computer itself; the Docker app reaches the host through host.docker.internal
OLLAMA_URL = 'http://localhost:11434/v1' if os.environ.get('JOB_SEEKER_DESKTOP') == '1' else 'http://host.docker.internal:11434/v1'

PROVIDERS = {
    'anthropic': {'label': 'Anthropic (Claude)', 'base_url': '', 'model': 'claude-opus-5-5', 'needs_key': True,
                  'hint': 'API key from console.anthropic.com. Cheaper scoring: set the scoring model to claude-haiku-5-5.'},
    'openai': {'label': 'OpenAI', 'base_url': 'https://api.openai.com/v1', 'model': '', 'needs_key': True,
               'hint': 'API key from platform.openai.com. Enter the model name you want to use.'},
    'groq': {'label': 'Groq (free tier)', 'base_url': 'https://api.groq.com/openai/v1', 'model': 'openai/gpt-oss-120b', 'needs_key': True,
             'hint': 'Free key from console.groq.com. The free tier is rate limited, so scoring is slower.'},
    'ollama': {'label': 'Ollama (local, no key)', 'base_url': OLLAMA_URL, 'model': 'llama3.1', 'needs_key': False,
               'hint': 'Runs on your own computer, free. Install Ollama and pull a model first (for example: ollama pull llama3.1). Small models score less reliably.'},
    'custom': {'label': 'Other OpenAI-compatible API', 'base_url': '', 'model': '', 'needs_key': False,
               'hint': 'Any server that speaks the OpenAI chat completions API (LM Studio, vLLM, OpenRouter...).'},
}

DEFAULTS = {
    'setup_done': False,
    'profile': {
        'name': '',
        'about': '',             # free text: what you do, what you want next
        'location': '',          # where you live
        'remote': 'remote_or_local',  # remote_only | remote_or_local | any
        'languages': 'English',  # spoken languages, comma separated
        'experience': '',        # e.g. "7 years in bars and hotels, 3 leading a team"
        'avoid': '',             # things you do not want (night shifts, commission-only pay...)
        'draft_notes': '',       # extra instructions for the cover letters (tone, length, things to always mention)
    },
    'search': {
        'keywords': [],          # a job must mention at least one (title or description)
        'exclude': [],           # a job whose title has one of these is dropped
        'locations': [],         # cities / countries accepted for on-site or hybrid jobs
        'min_salary': 0,         # yearly, only checked when the board gives a salary
        'max_age_days': 21,
    },
    'sources': {
        'jobicy': {'enabled': True},
        'remotive': {'enabled': True},
        'remoteok': {'enabled': True},
        'weworkremotely': {'enabled': True},
        'himalayas': {'enabled': True},
        'arbeitnow': {'enabled': True},
        'hn': {'enabled': False},
        'greenhouse': {'enabled': False, 'companies': []},
        'lever': {'enabled': False, 'companies': []},
        'ashby': {'enabled': False, 'companies': []},
        'workable': {'enabled': False, 'companies': []},
        'adzuna': {'enabled': False, 'app_id': '', 'app_key': '', 'country': 'us', 'where': ''},
        'usajobs': {'enabled': False, 'email': '', 'key': '', 'location': ''},
        'jooble': {'enabled': False, 'key': '', 'location': ''},
        'careerjet': {'enabled': False, 'key': '', 'locale': 'en_GB', 'location': ''},
        'reed': {'enabled': False, 'key': '', 'location': ''},
    },
    'ai': {'provider': 'anthropic', 'api_key': '', 'base_url': '', 'score_model': '', 'draft_model': '',
           'keys': {}},   # keys: one per provider and address, see save_ai()
    'pipeline': {
        'schedule': True,
        'run_time': '08:00',     # daily, in the container's time zone (TZ)
        'max_score_per_run': 60, # AI cost control: jobs scored per run, the rest wait for the next run
        'draft_min_score': 7,    # drafts are written for matches at or above this score (0-10)
        'max_drafts_per_run': 10,
    },
    'updates': {'check': True},   # ask GitHub every few hours whether a newer release exists
    'notify': {
        'app_url': os.environ.get('JOB_SEEKER_APP_URL', 'http://localhost:8484'),
        'min_score': 7,
        'email': {'enabled': False, 'host': '', 'port': 587, 'user': '', 'password': '', 'from': '', 'to': '', 'security': 'starttls'},
        'telegram': {'enabled': False, 'token': '', 'chat_id': ''},
    },
}

# settings that may come from the environment instead of the UI (env wins when set)
ENV = {
    ('ai', 'api_key'): 'AI_API_KEY',
    ('ai', 'provider'): 'AI_PROVIDER',
    ('ai', 'base_url'): 'AI_BASE_URL',
    ('notify', 'telegram', 'token'): 'TELEGRAM_BOT_TOKEN',
    ('notify', 'email', 'password'): 'SMTP_PASSWORD',
}
SECRETS = [('ai', 'api_key'), ('notify', 'telegram', 'token'), ('notify', 'email', 'password'),
           ('sources', 'adzuna', 'app_key'), ('sources', 'usajobs', 'key'), ('sources', 'jooble', 'key'),
           ('sources', 'careerjet', 'key'), ('sources', 'reed', 'key')]


def _merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        out[k] = _merge(out[k], v) if isinstance(out.get(k), dict) and isinstance(v, dict) else v
    return out


def _dig(d, path):
    for p in path:
        d = d.get(p, {}) if isinstance(d, dict) else {}
    return d


def _put(d, path, value):
    for p in path[:-1]:
        d = d.setdefault(p, {})
    d[path[-1]] = value


def load():
    s = _merge(DEFAULTS, db.kv_get('settings', {}))
    for path, var in ENV.items():
        if os.environ.get(var):
            _put(s, path, os.environ[var])
    return s


def env_locked(path):
    var = ENV.get(tuple(path))
    return bool(var and os.environ.get(var))


def save(section, values, keep_secrets=True):
    """Replace one top-level section (merged over what is stored). Empty secret fields keep the stored value."""
    stored = db.kv_get('settings', {})
    cur = _merge(DEFAULTS, stored).get(section)
    new = _merge(cur, values) if isinstance(cur, dict) else values
    for path in SECRETS if keep_secrets else ():
        if path[0] == section and _dig(values, path[1:]) == '':
            _put(new, path[1:], _dig(cur, path[1:]))
    stored[section] = new
    db.kv_set('settings', stored)


def mark_setup_done():
    stored = db.kv_get('settings', {})
    stored['setup_done'] = True
    db.kv_set('settings', stored)


def ai_models(s=None):
    """(provider preset, score model, draft model, base url) with the preset defaults filled in."""
    s = s or load()
    ai = s['ai']
    p = PROVIDERS.get(ai['provider'], PROVIDERS['custom'])
    return p, (ai['score_model'] or p['model']), (ai['draft_model'] or ai['score_model'] or p['model']), (ai['base_url'] or p['base_url'])


def key_slot(s):
    """Which provider and address a key belongs to, e.g. 'groq|https://api.groq.com/openai/v1'."""
    _, _, _, base = ai_models(s)
    return f"{s['ai']['provider']}|{(base or '').strip().rstrip('/').lower()}"


def api_key(s):
    """The key for the provider and address chosen now. A key saved for another provider or address is never sent."""
    a = s['ai']
    if env_locked(['ai', 'api_key']) or a.get('key_slot') is None:   # from the environment, or saved before 0.3.1
        return a['api_key']
    return (a.get('keys') or {}).get(key_slot(s), '')


def key_providers(s):
    """Providers that have a saved key (for the settings page)."""
    return {k.split('|', 1)[0] for k, v in (s['ai'].get('keys') or {}).items() if v}


def save_ai(values, typed_key):
    """Save the AI settings. Each provider and address keeps its own key: changing either never carries a saved key over."""
    stored = db.kv_get('settings', {}).get('ai', {})
    keys = dict(stored.get('keys') or {})
    if stored.get('api_key') and 'key_slot' not in stored:   # saved before 0.3.1: the key belongs to the settings it was saved with
        keys.setdefault(key_slot(load()), stored['api_key'])
    save('ai', values)
    slot = key_slot(load())
    if typed_key:
        keys[slot] = typed_key
    save('ai', {'keys': keys, 'key_slot': slot, 'api_key': keys.get(slot, '')}, keep_secrets=False)


def _int(v, default):
    try:
        return int(v) if v not in (None, '') else default
    except (TypeError, ValueError):
        return default


def threshold(s):
    """The match score (0-10). 0 is a valid choice, so never `or 7`."""
    return _int(s['pipeline'].get('draft_min_score'), 7)


def alert_score(s):
    return _int(s['notify'].get('min_score'), 7)


def ai_ready(s=None):
    s = s or load()
    p, score_model, _, base = ai_models(s)
    if not score_model:
        return False, 'Choose a model in Settings → AI.'
    if p['needs_key'] and not api_key(s):
        return False, 'Add your API key in Settings → AI.'
    if s['ai']['provider'] != 'anthropic' and not base:
        return False, 'Add the API base URL in Settings → AI.'
    return True, ''
