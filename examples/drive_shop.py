"""Exercises the invented shop so its real calls can be recorded."""


def main():
    from shop import checkout
    from shop.payments import BankProcessor

    lines = [{"sku": "b", "price": 10, "qty": 2}, {"sku": "a", "price": 5, "qty": 1}]
    checkout.make_checkout().pay(lines)
    checkout.Checkout(BankProcessor()).pay(lines)
    checkout.quote(10)
    checkout.quote_reduced(10)
    checkout.sale_price(10)
    checkout.banner(15)
    checkout.cancel("card", 5)
    checkout.cancel("bank", 5)
    checkout.warm_up()
    checkout.read_all()
    checkout.sort_lines(lines)
