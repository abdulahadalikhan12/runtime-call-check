"""Prices for an invented shop. Each function name is unique unless noted."""

from functools import cached_property, partial


def round_cents(value):
    return round(value, 2)


def add_tax(value, rate=0.2):
    return round_cents(value * (1 + rate))


def total(lines):
    return add_tax(sum(line_amount(line) for line in lines))


def line_amount(line):
    return line["price"] * line["qty"]


reduced_tax = partial(add_tax, rate=0.05)


class Discount:
    def __init__(self, percent):
        self.percent = percent

    @property
    def factor(self):
        return clamp(1 - self.percent / 100)

    @cached_property
    def label(self):
        return format_percent(self.percent)

    def apply(self, value):
        return round_cents(value * self.factor)

    def __call__(self, value):
        return self.apply(value)


def clamp(value):
    return min(1, max(0, value))


def format_percent(value):
    return f"{value}% off"
