import pytest

from security.input_validation import ChatInput, validate_chat_input, validate_upload

pytestmark = pytest.mark.unit


def test_control_chars_removed():
    assert validate_chat_input("Hallo\x00\x07 Welt", "P001").message == "Hallo Welt"


def test_newlines_and_tabs_kept():
    assert validate_chat_input("a\nb\tc", "P001").message == "a\nb\tc"


@pytest.mark.parametrize("msg,code", [("", "empty"), ("\x00 ", "empty"), ("a" * 2001, "too_long")])
def test_invalid_messages(msg, code):
    assert validate_chat_input(msg, "P001").code == code


def test_exactly_2000_ok():
    assert isinstance(validate_chat_input("a" * 2000, "P001"), ChatInput)


@pytest.mark.parametrize("name,ctype,size,code", [
    ("a.pdf", "application/pdf", 5 * 1024 * 1024 + 1, "too_large"),
    ("a.docx", "application/msword", 10, "wrong_type"),
    ("a.pdf", "text/plain", 10, "wrong_type"),
])
def test_upload_rules(name, ctype, size, code):
    assert validate_upload(name, ctype, size).code == code


@pytest.mark.parametrize("name,ctype", [("a.pdf", "application/pdf"), ("b.TXT", "text/plain")])
def test_upload_ok(name, ctype):
    assert validate_upload(name, ctype, 100) is None
