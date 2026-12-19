"""Daily run at the time set in Settings (the computer's or container's time zone), with a catch-up run
when the app was not running at that time (computer off or asleep)."""
import datetime as dt
import threading

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from . import config, db, pipeline, updates

_sched = BackgroundScheduler()
JOB = 'daily'


def _trigger():
    h, m = (config.load()['pipeline'].get('run_time') or '08:00').split(':')
    return CronTrigger(hour=int(h), minute=int(m))


def _tick():
    s = config.load()
    if s['setup_done'] and s['pipeline'].get('schedule'):
        pipeline.run('schedule')


def missed_run():
    """True when the last scheduled time passed without a run since then."""
    s = config.load()
    if not (s['setup_done'] and s['pipeline'].get('schedule')):
        return False
    h, m = (s['pipeline'].get('run_time') or '08:00').split(':')
    now = dt.datetime.now()
    due = now.replace(hour=int(h), minute=int(m), second=0, microsecond=0)
    if due > now:
        due -= dt.timedelta(days=1)
    last = db.one('SELECT started FROM runs ORDER BY id DESC LIMIT 1')
    if not last:
        return True
    started = dt.datetime.fromisoformat(last['started'])  # stored in local time
    return started < due


def _catch_up():
    if missed_run():
        pipeline.run('catch-up')


def start():
    _sched.add_job(_tick, _trigger(), id=JOB, replace_existing=True, misfire_grace_time=3600, coalesce=True, max_instances=1)
    _sched.add_job(_catch_up, 'interval', minutes=30, id='catch-up', replace_existing=True, max_instances=1)  # also after sleep
    _sched.add_job(updates.check, 'interval', hours=1, id='updates', replace_existing=True, max_instances=1)  # checks GitHub every 6 h at most
    _sched.start()
    u = threading.Timer(60, updates.check)
    u.daemon = True
    u.start()
    t = threading.Timer(90, _catch_up)   # shortly after start, let the network come up first
    t.daemon = True
    t.start()


def reschedule():
    _sched.reschedule_job(JOB, trigger=_trigger())


def stop():
    if _sched.running:
        _sched.shutdown(wait=False)


def next_run():
    s = config.load()
    if not (s['setup_done'] and s['pipeline'].get('schedule')):
        return None
    j = _sched.get_job(JOB)
    return j.next_run_time if j else None
