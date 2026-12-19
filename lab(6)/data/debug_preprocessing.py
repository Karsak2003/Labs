#!/usr/bin/env python3
"""Диагностика предобработки текстов."""

import pandas as pd
import re
import sys
from pathlib import Path

# Добавляем путь к lab(6)
sys.path.insert(0, str(Path(__file__).parent.parent))
from topic_modeling import lemmatize_text, STOP_WORDS

def debug_dataset(csv_path: str, text_column: str):
    """Проверяет датасет на каждом этапе."""
    print(f"\n{'='*60}")
    print(f"Диагностика: {csv_path}")
    print(f"{'='*60}")
    
    # Загрузка
    df = pd.read_csv(csv_path)
    print(f"✅ Загружено строк: {len(df)}")
    print(f"Колонки: {list(df.columns)}")
    
    if text_column not in df.columns:
        print(f"❌ Колонка '{text_column}' не найдена")
        print(f"Доступные колонки: {list(df.columns)}")
        return
    
    texts = df[text_column].fillna("").tolist()
    
    # Статистика по исходным текстам
    lengths = [len(t) for t in texts]
    print(f"\n📊 Исходные тексты:")
    print(f"  • Средняя длина: {sum(lengths)/len(lengths):.0f} символов")
    print(f"  • Минимальная: {min(lengths)}")
    print(f"  • Максимальная: {max(lengths)}")
    print(f"  • Пустых: {sum(1 for l in lengths if l == 0)}")
    
    # Примеры
    print(f"\n📝 Примеры текстов:")
    for i, text in enumerate(texts[:3]):
        print(f"  [{i}] {text[:100]}...")
    
    # Этап 1: Регулярка
    print(f"\n🔍 Этап 1: Регулярка [^а-яА-ЯёЁ\\s]")
    cleaned_lengths = []
    for text in texts[:10]:
        cleaned = re.sub(r"[^а-яА-ЯёЁ\s]", " ", text)
        cleaned = cleaned.lower()
        cleaned_lengths.append(len(cleaned))
    print(f"  • Средняя длина после очистки: {sum(cleaned_lengths)/len(cleaned_lengths):.0f}")
    print(f"  • Пример: '{texts[0][:50]}' → '{cleaned[:50]}'")
    
    # Этап 2: Лемматизация
    print(f"\n🔍 Этап 2: Лемматизация")
    lemmas_list = []
    for text in texts[:10]:
        lemmas = lemmatize_text(text)
        lemmas_list.append(lemmas)
    
    lemma_counts = [len(l) for l in lemmas_list]
    print(f"  • Среднее число лемм: {sum(lemma_counts)/len(lemma_counts):.1f}")
    print(f"  • Минимум: {min(lemma_counts)}")
    print(f"  • Максимум: {max(lemma_counts)}")
    print(f"  • Пример лемм: {lemmas_list[0][:10]}")
    
    # Этап 3: Фильтрация по длине
    print(f"\n🔍 Этап 3: Фильтрация (>= 3 слов)")
    filtered = [l for l in lemmas_list if len(l) >= 3]
    print(f"  • Прошло фильтр: {len(filtered)}/{len(lemmas_list)}")
    
    # Этап 4: Проверка на весь датасет
    print(f"\n🔍 Этап 4: Полный датасет")
    all_lemmas = []
    empty_docs = 0
    short_docs = 0
    
    for text in texts:
        lemmas = lemmatize_text(text)
        all_lemmas.append(lemmas)
        if len(lemmas) == 0:
            empty_docs += 1
        elif len(lemmas) < 3:
            short_docs += 1
    
    print(f"  • Пустых документов: {empty_docs}")
    print(f"  • Коротких (< 3 слов): {short_docs}")
    print(f"  • Прошло бы фильтр: {len(all_lemmas) - empty_docs - short_docs}")
    
    # Анализ проблем
    print(f"\n⚠️ Анализ проблем:")
    if empty_docs > len(texts) * 0.5:
        print(f"  • Более 50% документов пустые после лемматизации")
        print(f"  • Возможные причины:")
        print(f"    - Тексты слишком короткие")
        print(f"    - Все слова в стоп-словах")
        print(f"    - Регулярка удаляет весь текст")
    
    if short_docs > len(texts) * 0.3:
        print(f"  • Более 30% документов короче 3 слов")
        print(f"  • Рекомендация: снизить порог до 2 слов")

if __name__ == "__main__":
    # Проверяем оба датасета
    # data_dir = Path("data")
    data_dir = ""
    

    debug_dataset("habr_news.csv", "text")

    debug_dataset("products_descriptions.csv", "description")
