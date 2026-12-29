import pytest

from app.statuses import (
    STATUSES,
    can_transition,
    next_statuses,
)


@pytest.mark.parametrize(
    "current,new",
    [
        ("created", "picked_up"),
        ("picked_up", "arrived_at_hub"),
        ("picked_up", "out_for_delivery"),
        ("arrived_at_hub", "departed_hub"),
        ("departed_hub", "arrived_at_hub"),
        ("departed_hub", "out_for_delivery"),
        ("out_for_delivery", "delivered"),
        ("out_for_delivery", "failed_attempt"),
        ("failed_attempt", "out_for_delivery"),
        ("failed_attempt", "returned"),
    ],
)
def test_valid_transitions(current, new):
    assert can_transition(current, new)


@pytest.mark.parametrize(
    "current,new",
    [
        ("delivered", "picked_up"),
        ("delivered", "out_for_delivery"),
        ("returned", "picked_up"),
        ("created", "delivered"),
        ("created", "out_for_delivery"),
        ("picked_up", "delivered"),
        ("out_for_delivery", "arrived_at_hub"),
        ("created", "created"),
    ],
)
def test_invalid_transitions(current, new):
    assert not can_transition(current, new)


def test_terminal_statuses_have_no_next_step():
    assert next_statuses("delivered") == []
    assert next_statuses("returned") == []


def test_every_status_is_known():
    for status in STATUSES:
        assert isinstance(next_statuses(status), list)
