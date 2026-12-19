#!/usr/bin/env python3
"""
Загрузка и подготовка данных для рекомендательных систем.
"""

import pandas as pd
import numpy as np
from pathlib import Path
from typing import Tuple

def load_data(data_dir: str = "data") -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Загружает датасет из CSV файлов."""
    data_path = Path(data_dir)
    interactions = pd.read_csv(data_path / 'interactions.csv')
    items_meta = pd.read_csv(data_path / 'items_meta.csv')
    return interactions, items_meta

def split_data(df: pd.DataFrame, test_size: float = 0.2, seed: int = 42) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Разделяет данные на train/test для каждого пользователя.
    
    Args:
        df: DataFrame с взаимодействиями
        test_size: доля данных для тестирования
        seed: случайное зерно
    
    Returns:
        train_df, test_df
    """
    np.random.seed(seed)
    
    train_list = []
    test_list = []
    
    for user_id, user_data in df.groupby('user_id'):
        n_interactions = len(user_data)
        n_test = max(1, int(n_interactions * test_size))
        
        # Сортируем по времени и берём последние n_test для теста
        user_data = user_data.sort_values('timestamp')
        test_list.append(user_data.tail(n_test))
        train_list.append(user_data.head(n_interactions - n_test))
    
    train_df = pd.concat(train_list)
    test_df = pd.concat(test_list)
    
    return train_df, test_df

def create_user_item_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """
    Создаёт матрицу пользователь-предмет.
    
    Returns:
        DataFrame с user_id в индексе и item_id в колонках
    """
    matrix = df.pivot_table(index='user_id', columns='item_id', values='rating', fill_value=0)
    return matrix

def create_item_user_matrix(df: pd.DataFrame) -> pd.DataFrame:
    """
    Создаёт матрицу предмет-пользователь (транспонированную).
    """
    return create_user_item_matrix(df).T