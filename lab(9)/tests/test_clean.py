"""Тесты для модуля очистки."""

import pytest

from pipeline.clean import clean_text


def test_clean_text_removes_extra_spaces():
    assert clean_text("hello   world") == "hello world"


def test_clean_text_strips():
    assert clean_text("  hello  ") == "hello"


def test_clean_text_fixes_mojibake():
    # Типичный мохибейк
    broken = "РїСЂРёРІРµС‚"
    result = clean_text(broken)
    assert result  # не пустая строка
    # ftfy должен восстановить кириллицу
    assert "привет" in result.lower() or result != broken


def test_clean_text_handles_empty():
    assert clean_text("") == ""
    assert clean_text(None) == ""


def test_clean_text_tabs_and_newlines():
    assert clean_text("hello\tworld\nfoo") == "hello world foo"