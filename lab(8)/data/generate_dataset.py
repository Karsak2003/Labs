#!/usr/bin/env python3
"""
Генерация синтетического датасета для рекомендательных систем.
Создаёт данные в формате: user_id, item_id, rating, timestamp
"""

import numpy as np
import pandas as pd
from pathlib import Path

def generate_dataset(n_users=500, n_items=200, n_interactions=5000, seed=42):
    """
    Генерирует синтетический датасет взаимодействий.
    
    Args:
        n_users: количество пользователей
        n_items: количество предметов
        n_interactions: количество взаимодействий
        seed: случайное зерно
    
    Returns:
        DataFrame с колонками: user_id, item_id, rating, timestamp
    """
    np.random.seed(seed)
    
    # Генерируем случайные взаимодействия
    user_ids = np.random.randint(1, n_users + 1, n_interactions)
    item_ids = np.random.randint(1, n_items + 1, n_interactions)
    
    # Рейтинги от 1 до 5
    ratings = np.random.randint(1, 6, n_interactions)
    
    # Временные метки (последние 30 дней)
    base_time = pd.Timestamp.now().timestamp()
    timestamps = base_time - np.random.randint(0, 30 * 24 * 3600, n_interactions)
    
    df = pd.DataFrame({
        'user_id': user_ids,
        'item_id': item_ids,
        'rating': ratings,
        'timestamp': timestamps.astype(int)
    })
    
    # Удаляем дубликаты (один пользователь не может оценить один предмет дважды)
    df = df.drop_duplicates(subset=['user_id', 'item_id'])
    
    # Добавляем метаданные предметов (для контентной модели)
    items_meta = pd.DataFrame({
        'item_id': range(1, n_items + 1),
        'category': np.random.choice(['electronics', 'books', 'clothing', 'food', 'sports'], n_items),
        'price': np.random.uniform(10, 1000, n_items).round(2)
    })
    
    return df, items_meta

if __name__ == "__main__":
    output_dir = Path(__file__).parent
    interactions, items_meta = generate_dataset()
    
    interactions.to_csv(output_dir / 'interactions.csv', index=False)
    items_meta.to_csv(output_dir / 'items_meta.csv', index=False)
    
    print(f"✅ Датасет сгенерирован:")
    print(f"  • Взаимодействий: {len(interactions)}")
    print(f"  • Пользователей: {interactions['user_id'].nunique()}")
    print(f"  • Предметов: {interactions['item_id'].nunique()}")
    print(f"  • Сохранено в: {output_dir}")