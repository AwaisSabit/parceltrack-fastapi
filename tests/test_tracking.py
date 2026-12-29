import pytest

from app.tracking import (
    check_digit,
    code_for_serial,
    generate_tracking_code,
    is_valid_code,
    normalise_code,
)


def test_code_format():
    code = code_for_serial(12345678)
    assert code.startswith("PT-12345678-")
    assert len(code) == 13


def test_serial_is_zero_padded():
    assert code_for_serial(42).startswith("PT-00000042-")


def test_generated_code_is_valid():
    for _ in range(50):
        assert is_valid_code(generate_tracking_code())


def test_valid_code_round_trip():
    assert is_valid_code(code_for_serial(87654321))


def test_wrong_check_digit_is_invalid():
    code = code_for_serial(12345678)
    wrong = str((int(code[-1]) + 1) % 10)
    assert not is_valid_code(code[:-1] + wrong)


@pytest.mark.parametrize(
    "bad",
    ["", "PT-123-4", "XX-12345678-1", "PT123456781", "PT-abcdefgh-1",
     "PT-12345678", "PT-123456789-1", "hello"],
)
def test_malformed_codes_are_invalid(bad):
    assert not is_valid_code(bad)


def test_lowercase_and_spaces_are_normalised():
    code = code_for_serial(12345678)
    assert is_valid_code(f"  {code.lower()}  ")
    assert normalise_code(" pt-1 ") == "PT-1"


def test_check_digit_rejects_bad_serial():
    with pytest.raises(ValueError):
        check_digit("123")
    with pytest.raises(ValueError):
        code_for_serial(123456789)
