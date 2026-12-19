"""Optional daily digest by email (your SMTP) and/or Telegram (your bot)."""
import html
import smtplib
import ssl
from email.message import EmailMessage

import httpx

from . import db


def _matches(s):
    return db.rows("SELECT id, title, company, location, score, reason, url FROM jobs WHERE stage='scored' AND score>=? AND notified=0 "
                   "AND user_status != 'dismissed' ORDER BY score DESC, id DESC", (int(s['notify'].get('min_score') or 7),))


def digest(s, log):
    n = s['notify']
    if not (n['email'].get('enabled') or n['telegram'].get('enabled')):
        return
    jobs = _matches(s)
    if not jobs:
        log('alerts: no new matches to send')
        return
    sent = False
    if n['email'].get('enabled'):
        try:
            send_email(n, jobs)
            sent = True
            log(f'alerts: emailed {len(jobs)} matches')
        except Exception as e:
            log(f'alerts: email failed: {e.__class__.__name__}: {str(e)[:200]}')
    if n['telegram'].get('enabled'):
        try:
            send_telegram(n, jobs)
            sent = True
            log(f'alerts: sent {len(jobs)} matches to Telegram')
        except Exception as e:
            log(f'alerts: Telegram failed: {e.__class__.__name__}: {str(e)[:200]}')
    if sent:
        db.run(f'UPDATE jobs SET notified=1 WHERE id IN ({",".join("?" * len(jobs))})', [j['id'] for j in jobs])


def _app_link(n, job_id):
    return f"{(n.get('app_url') or 'http://localhost:8484').rstrip('/')}/jobs/{job_id}"


def send_email(n, jobs, test=False):
    e = n['email']
    msg = EmailMessage()
    msg['Subject'] = 'Job search: test message' if test else f'{len(jobs)} new job match{"es" if len(jobs) != 1 else ""}'
    msg['From'] = e.get('from') or e.get('user')
    msg['To'] = e['to']
    if test:
        msg.set_content('Your job search app can send email. Daily matches will arrive here.')
    else:
        text = '\n\n'.join(f"[{j['score']}/10] {j['title']} at {j['company']} ({j['location'] or 'location n/a'})\n{j['reason']}\nDraft and details: {_app_link(n, j['id'])}\nPosting: {j['url']}" for j in jobs)
        msg.set_content(text)
        rows = ''.join(
            f'<tr><td style="padding:12px 0;border-top:1px solid #e5e5e5"><b style="font-size:15px">{j["score"]}/10 · '
            f'<a href="{html.escape(_app_link(n, j["id"]))}">{html.escape(j["title"])}</a></b><br>'
            f'{html.escape(j["company"])} · {html.escape(j["location"] or "")}<br><span style="color:#555">{html.escape(j["reason"])}</span></td></tr>'
            for j in jobs)
        msg.add_alternative(f'<div style="font-family:system-ui,sans-serif;max-width:640px"><p>New matches from your job search:</p>'
                            f'<table style="width:100%;border-collapse:collapse">{rows}</table></div>', subtype='html')
    port = int(e.get('port') or 587)
    if e.get('security') == 'ssl':
        srv = smtplib.SMTP_SSL(e['host'], port, context=ssl.create_default_context(), timeout=30)
    else:
        srv = smtplib.SMTP(e['host'], port, timeout=30)
        if e.get('security', 'starttls') == 'starttls':
            srv.starttls(context=ssl.create_default_context())
    with srv:
        if e.get('user'):
            srv.login(e['user'], e.get('password', ''))
        srv.send_message(msg)


def send_telegram(n, jobs, test=False):
    t = n['telegram']
    if test:
        chunks = ['Your job search app can reach you here. Daily matches will arrive in this chat.']
    else:
        items = [f'<b>{j["score"]}/10 · {html.escape(j["title"])}</b>\n{html.escape(j["company"])} · {html.escape(j["location"] or "")}\n'
                 f'{html.escape(j["reason"])}\n<a href="{html.escape(j["url"])}">Posting</a> · <a href="{html.escape(_app_link(n, j["id"]))}">Draft</a>'
                 for j in jobs]
        chunks, cur = [], f'{len(jobs)} new job match{"es" if len(jobs) != 1 else ""}'
        for it in items:                      # Telegram messages max 4096 characters
            if len(cur) + len(it) + 2 > 3900:
                chunks.append(cur)
                cur = it
            else:
                cur += '\n\n' + it
        chunks.append(cur)
    for c in chunks:
        r = httpx.post(f"https://api.telegram.org/bot{t['token']}/sendMessage", timeout=30,
                       json={'chat_id': t['chat_id'], 'text': c, 'parse_mode': 'HTML', 'disable_web_page_preview': True})
        if r.status_code != 200:
            raise RuntimeError(r.json().get('description', r.text[:200]))
