"""Uses the other modules the way application code does."""

from . import events, order_total
from .events import audited
from .payments import CardProcessor, Processor, refund
from .pricing import Discount, reduced_tax
from .pricing import add_tax as with_tax


class Checkout:
    def __init__(self, processor: Processor):
        self.processor = processor
        self.discount = Discount(10)

    @audited
    def pay(self, lines):
        amount = self.discount.apply(order_total(lines))
        with events.transaction():
            receipt = self.processor.charge(amount)
        events.publish("paid")
        return receipt


def make_checkout():
    return Checkout(CardProcessor())


def quote(price):
    return with_tax(price)


def quote_reduced(price):
    return reduced_tax(price)


def sale_price(price):
    ten_off = Discount(10)
    return ten_off(price)


def banner(percent):
    return Discount(percent).label


def cancel(kind, amount):
    return refund(kind, amount)


def warm_up():
    return events.retry(ping)


def ping():
    return "pong"


def read_all():
    return [page for page in events.pages(2)]


def sort_lines(lines):
    return sorted(lines, key=line_key)


def line_key(line):
    return line["sku"]
