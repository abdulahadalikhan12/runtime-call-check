from pathlib import Path

import pytest

import runtime_check as rc

HERE = Path(__file__).resolve().parent.parent
SHOP = HERE / "examples" / "shop"
DRIVER = HERE / "examples" / "drive_shop.py"


@pytest.fixture(scope="module")
def shop():
    return rc.compare(SHOP, DRIVER)


def links(report):
    return {link for group in report.missing_links.values() for link in group}


def test_recorder_sees_real_calls_and_skips_wrappers():
    names = rc.function_names(SHOP)
    above, direct = rc.record(SHOP, DRIVER)
    called = {names[f]: {names[c] for c in callers} for f, callers in above.items()}
    pairs = {(names[a], names[b]) for a, b in direct}
    assert ("payments.Processor.charge", "payments.CardProcessor.send") in pairs
    assert ("pricing.total", "pricing.line_amount") in pairs  # through a generator expression
    assert ("checkout.sort_lines", "checkout.line_key") in pairs  # through sorted()
    assert not any("wrapper" in name for callers in called.values() for name in callers)


def test_every_called_function_has_a_graph_node(shop):
    assert shop.unmapped == []


def test_ordinary_calls_are_found(shop):
    missed = links(shop)
    for link in (
        "checkout.quote -> pricing.add_tax",  # import alias
        "checkout.Checkout.pay -> pricing.total",  # re-export
        "payments.Processor.charge -> payments.CardProcessor.send",  # override
        "pricing.Discount.apply -> pricing.Discount.factor",  # property on self
        "checkout.sort_lines -> checkout.line_key",  # callback argument
    ):
        assert link not in missed


def test_known_gaps_on_graphify_0_9_132(shop):
    assert links(shop) == {
        "checkout.quote_reduced -> pricing.add_tax",  # functools.partial at module level
        "checkout.sale_price -> pricing.Discount.__call__",  # calling an instance
        "checkout.banner -> pricing.Discount.label",  # property on a new instance
        "payments.refund -> payments.refund_card",  # dispatch table
        "payments.refund -> payments.refund_bank",
        "events.publish -> events.send_email",  # registry filled by a decorator
        "events.retry -> checkout.ping",  # callable parameter
    }
    assert (shop.found, shop.pairs) == (68, 88)


def test_nothing_is_written_next_to_the_checked_package(shop):
    assert not (SHOP.parent / "graphify-out").exists() and not (HERE / "graphify-out").exists()
