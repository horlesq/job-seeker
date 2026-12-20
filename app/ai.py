"""One small interface over the AI providers: ask(system, user, schema) -> dict (JSON) or str.

Claude goes through the official `anthropic` SDK with structured outputs; OpenAI, Groq, Ollama and other
OpenAI-compatible servers go through their chat completions endpoint with JSON mode.
"""
import json
import re

import anthropic
import httpx

from . import config

# models that accept the server-side refusal fallback (`fallbacks: "default"`)
FALLBACK_MODELS = ('claude-opus-5-5', 'claude-opus-5', 'claude-sonnet-5-5', 'claude-fable-5')


class AIError(Exception):
    pass


def ask(system, user, *, schema=None, purpose='score', s=None):
    """purpose 'score' uses the scoring model at low effort, 'draft' the drafting model at higher effort."""
    s = s or config.load()
    ok, why = config.ai_ready(s)
    if not ok:
        raise AIError(why)
    preset, score_model, draft_model, base = config.ai_models(s)
    model = score_model if purpose == 'score' else draft_model
    key = config.api_key(s)   # only the key saved for this provider and address
    if s['ai']['provider'] == 'anthropic':
        text = _claude(key, model, system, user, schema, 'low' if purpose == 'score' else 'high')
    else:
        text = _openai_compatible(base, key, model, system, user, json_mode=schema is not None)
    return parse_json(text) if schema is not None else text.strip()


def _claude(key, model, system, user, schema, effort):
    client = anthropic.Anthropic(api_key=key, max_retries=3, timeout=600)
    output_config = {'effort': effort}
    if schema is not None:
        output_config['format'] = {'type': 'json_schema', 'schema': schema}
    req = dict(model=model, max_tokens=16000, system=system, messages=[{'role': 'user', 'content': user}], output_config=output_config)
    try:
        try:
            if model.startswith(FALLBACK_MODELS):
                r = client.beta.messages.create(betas=['server-side-fallback-2026-07-01'], fallbacks='default', **req)
            else:
                r = client.messages.create(**req)
        except anthropic.BadRequestError as e:
            if 'effort' not in str(e):
                raise
            req['output_config'].pop('effort')       # older models without effort control
            r = client.messages.create(**req)
    except anthropic.AuthenticationError:
        raise AIError('The Anthropic API key was rejected. Check it in Settings → AI.')
    except anthropic.NotFoundError:
        raise AIError(f'Model "{model}" was not found. Check the model name in Settings → AI.')
    except anthropic.RateLimitError:
        raise AIError('Anthropic rate limit reached; the rest waits for the next run.')
    except anthropic.APIStatusError as e:
        raise AIError(f'Anthropic API error {e.status_code}: {e.message}')
    except anthropic.APIConnectionError:
        raise AIError('Could not reach the Anthropic API (network).')
    if r.stop_reason == 'refusal':
        raise AIError('The model declined this request.')
    if r.stop_reason == 'max_tokens':
        raise AIError('The answer was cut off (max tokens).')
    return ''.join(b.text for b in r.content if b.type == 'text')


def _openai_compatible(base, key, model, system, user, json_mode):
    body = {'model': model, 'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': user}], 'temperature': 0.2}
    if json_mode:
        body['response_format'] = {'type': 'json_object'}
    if model.startswith('openai/gpt-oss'):
        body['reasoning_effort'] = 'low'
    headers = {'Authorization': f'Bearer {key}'} if key else {}
    url = base.rstrip('/') + '/chat/completions'
    for attempt in range(3):
        try:
            r = httpx.post(url, json=body, headers=headers, timeout=600)
        except httpx.HTTPError as e:
            raise AIError(f'Could not reach {base}: {e.__class__.__name__}')
        if r.status_code == 429 and attempt < 2:
            import time
            time.sleep(float(r.headers.get('retry-after', 20) or 20))
            continue
        break
    if r.status_code == 401:
        raise AIError('The API key was rejected. Check it in Settings → AI.')
    if r.status_code == 404:
        raise AIError(f'{url} or model "{model}" was not found.')
    if r.status_code >= 400:
        raise AIError(f'AI API error {r.status_code}: {r.text[:300]}')
    try:
        return r.json()['choices'][0]['message']['content'] or ''
    except (KeyError, IndexError, ValueError):
        raise AIError('Unexpected answer from the AI API.')


def parse_json(text):
    """JSON from a model answer, tolerating code fences or text around it (local models)."""
    t = text.strip()
    m = re.search(r'```(?:json)?\s*(.*?)```', t, re.S)
    if m:
        t = m.group(1).strip()
    try:
        return json.loads(t)
    except ValueError:
        a, b = t.find('{'), t.rfind('}')
        if a >= 0 and b > a:
            try:
                return json.loads(t[a:b + 1])
            except ValueError:
                pass
    raise AIError('The model did not return valid JSON.')


def test(s=None):
    """Tiny call to check the provider settings. Returns (ok, message)."""
    try:
        out = ask('You answer with JSON only.', 'Return {"ok": true}.', schema={
            'type': 'object', 'properties': {'ok': {'type': 'boolean'}}, 'required': ['ok'], 'additionalProperties': False}, s=s)
        return (True, 'Connected. The model answered correctly.') if out.get('ok') is True else (False, 'The model answered, but not as expected.')
    except AIError as e:
        return False, str(e)
