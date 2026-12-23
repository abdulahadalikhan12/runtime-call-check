"""Processors, a registry and a base class."""

from abc import ABC, abstractmethod


class Processor(ABC):
    def charge(self, amount):
        self.validate(amount)
        return self.send(amount)

    def validate(self, amount):
        require_positive(amount)

    @abstractmethod
    def send(self, amount): ...


class CardProcessor(Processor):
    def validate(self, amount):
        super().validate(amount)
        check_card_limit(amount)

    def send(self, amount):
        return build_receipt("card", amount)


class BankProcessor(Processor):
    def send(self, amount):
        return build_receipt("bank", amount)


def require_positive(amount):
    assert amount > 0


def check_card_limit(amount):
    assert amount < 10_000


def build_receipt(kind, amount):
    return {"kind": kind, "amount": amount}


def refund_card(amount):
    return build_receipt("card-refund", -amount)


def refund_bank(amount):
    return build_receipt("bank-refund", -amount)


REFUNDS = {"card": refund_card, "bank": refund_bank}


def refund(kind, amount):
    return REFUNDS[kind](amount)
