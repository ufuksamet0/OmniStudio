"""Explicit provider integration. No credentials or upstream bodies in errors."""
import json
import os
import re
import time
import urllib.request
import urllib.error
from pathlib import Path


class AIError(RuntimeError):
    pass


def settings():
    values = {}
    filename = os.getenv('AI_PROVIDER_FILE')
    if filename:
        for line in Path(filename).read_text().splitlines():
            if '=' in line:
                k, v = line.split('=', 1)
                values[k.strip().lower()] = v.strip()
    base = os.getenv('AI_BASE_URL', values.get('baseurl', ''))
    key = os.getenv('AI_API_KEY', values.get('api', ''))
    model = os.getenv('AI_MODEL', values.get('model id', ''))
    if ' ' in model:
        model = re.sub(r'\s+', '-', model.lower())
    return base.rstrip('/'), key, model


def enabled():
    return os.getenv('AI_MODE', 'demo') == 'provider'


def chat(messages, *, json_output=False, max_tokens=2048):
    base, key, model = settings()
    if not base or not model:
        raise AIError('Configure AI_BASE_URL and AI_MODEL or AI_PROVIDER_FILE')
    payload = {'model': model, 'messages': messages, 'max_tokens': max_tokens, 'stream': False}
    if json_output:
        payload['response_format'] = {'type': 'json_object'}
    for attempt in range(3):
        from .ai_quota import reserve
        reserve()
        req = urllib.request.Request(base + '/chat/completions', data=json.dumps(payload).encode(), headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + key})
        try:
            with urllib.request.urlopen(req, timeout=float(os.getenv('AI_TIMEOUT_SECONDS', '60'))) as response:
                raw = response.read(2 * 1024 * 1024 + 1)
                if len(raw) > 2 * 1024 * 1024:
                    raise AIError('Provider response exceeds limit')
                body = json.loads(raw)
                content = body['choices'][0]['message']['content']
                if not isinstance(content, str) or not content.strip():
                    raise AIError('Provider returned no text')
                return {'content': content, 'model': body.get('model', model), 'usage': body.get('usage', {}), 'provider': base}
        except urllib.error.HTTPError as exc:
            if exc.code in (429, 502, 503, 504) and attempt < 2:
                time.sleep(0.5 * (attempt + 1))
                continue
            raise AIError(f'Provider returned HTTP {exc.code}') from None
        except (KeyError, IndexError, TypeError, ValueError):
            raise AIError('Provider returned an invalid chat response') from None
        except (urllib.error.URLError, TimeoutError):
            raise AIError('Provider unavailable or request timed out') from None
