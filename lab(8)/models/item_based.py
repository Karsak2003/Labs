#!/usr/bin/env python3
"""
Item-based коллаборативная фильтрация.
Рекомендует предметы, похожие на те, которые пользователь уже оценил высоко.
"""

import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity
from typing import List, Dict

class ItemBasedCollaborative:
    """
    Item-based коллаборативная фильтрация.
    """
    
    def __init__(self):
        self.user_item_matrix = None
        self.item_similarity = None
        self.user_ids = None
        self.item_ids = None
    
    def fit(self, train_df: pd.DataFrame):
        """
        Обучает модель на данных взаимодействий.
        """
        # Создаём матрицу пользователь-предмет
        self.user_item_matrix = train_df.pivot_table(
            index='user_id', 
            columns='item_id', 
            values='rating', 
            fill_value=0
        )
        
        self.user_ids = self.user_item_matrix.index.values
        self.item_ids = self.user_item_matrix.columns.values
        
        # Транспонируем для получения матрицы предмет-пользователь
        item_user_matrix = self.user_item_matrix.T.values
        
        # Матрица сходства между предметами
        self.item_similarity = cosine_similarity(item_user_matrix)
    
    def recommend(self, user_id: int, n_recommendations: int = 10) -> List[int]:
        """
        Рекомендует предметы для пользователя.
        """
        if self.item_similarity is None:
            raise ValueError("Модель не обучена. Вызовите fit() сначала.")
        
        if user_id not in self.user_ids:
            return []
        
        user_idx = np.where(self.user_ids == user_id)[0][0]
        user_ratings = self.user_item_matrix.iloc[user_idx].values
        
        # Берём предметы с высоким рейтингом (>= 4)
        liked_item_indices = np.where(user_ratings >= 4)[0]
        
        if len(liked_item_indices) == 0:
            return []
        
        # Считаем взвешенное сходство
        item_scores = np.zeros(len(self.item_ids))
        
        for liked_idx in liked_item_indices:
            item_scores += self.item_similarity[liked_idx] * user_ratings[liked_idx]
        
        # Исключаем уже оценённые предметы
        already_rated = np.where(user_ratings > 0)[0]
        item_scores[already_rated] = -1
        
        # Берём топ-N предметов
        top_items = np.argsort(item_scores)[::-1][:n_recommendations]
        
        recommendations = [self.item_ids[idx] for idx in top_items if item_scores[idx] > 0]
        
        return recommendations
    
    def get_recommendations_for_all_users(
        self, 
        n_recommendations: int = 10
    ) -> Dict[int, List[int]]:
        """
        Генерирует рекомендации для всех пользователей.
        """
        recommendations = {}
        
        for user_id in self.user_ids:
            recs = self.recommend(user_id, n_recommendations)
            recommendations[user_id] = recs
        
        return recommendations