"""Decorators, callbacks, generators and context managers."""

import contextlib
import functools

LOG = []
HANDLERS = []


def audited(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        record(fn.__name__)
        return fn(*args, **kwargs)

    return wrapper


def record(name):
    LOG.append(name)


def subscribe(fn):
    HANDLERS.append(fn)
    return fn


def publish(event):
    for handler in HANDLERS:
        handler(event)


@subscribe
def send_email(event):
    render_email(event)


def render_email(event):
    return f"mail: {event}"


@contextlib.contextmanager
def transaction():
    begin()
    yield
    commit()


def begin():
    record("begin")


def commit():
    record("commit")


def pages(count):
    for number in range(count):
        yield fetch_page(number)


def fetch_page(number):
    return [number]


def retry(action, attempts=2):
    for _ in range(attempts):
        result = action()
    return result
