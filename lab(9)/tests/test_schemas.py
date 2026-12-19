"""Тесты для контрактов данных."""

import pandas as pd
import pytest

from pipeline.schemas import RAW_SCHEMA, STAGING_SCHEMA, MART_SCHEMA


def test_raw_schema_valid():
    df = pd.DataFrame({
        "title": ["Test Title"],
        "text": ["This is a test text with enough length"],
        "url": ["https://habr.com/ru/articles/123/"],
        "date": ["2026-12-19"],
        "collected_at": ["2026-12-19T12:00:00"],
    })
    validated = RAW_SCHEMA.validate(df)
    assert len(validated) == 1


def test_raw_schema_invalid_url():
    df = pd.DataFrame({
        "title": ["Test"],
        "text": ["Some text content here"],
        "url": ["not-a-url"],
        "date": [""],
        "collected_at": ["2026-12-19T12:00:00"],
    })
    with pytest.raises(Exception):
        RAW_SCHEMA.validate(df)


def test_raw_schema_empty_title():
    df = pd.DataFrame({
        "title": [""],
        "text": ["Some text content"],
        "url": ["https://habr.com/ru/articles/123/"],
        "date": [""],
        "collected_at": ["2026-12-19T12:00:00"],
    })
    with pytest.raises(Exception):
        RAW_SCHEMA.validate(df)


def test_mart_schema_has_id():
    df = pd.DataFrame({
        "id": [1],
        "title": ["Test"],
        "text_clean": ["Some cleaned text content"],
        "url": ["https://habr.com/ru/articles/123/"],
        "date": [""],
        "word_count": [5],
        "lemma_count": [3],
        "top_lemmas": ["тест, текст"],
        "collected_at": ["2026-12-19T12:00:00"],
        "loaded_at": ["2026-12-19T12:05:00"],
    })
    validated = MART_SCHEMA.validate(df)
    assert len(validated) == 1