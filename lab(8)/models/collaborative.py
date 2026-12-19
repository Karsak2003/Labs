#!/usr/bin/env python3
"""
User-based коллаборативная фильтрация.
Рекомендует предметы, которые нравятся похожим пользователям.
"""

import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity
from typing import List, Dict

class UserBasedCollaborative:
    """
    User-based коллаборативная фильтрация.
    """
    
    def __init__(self):
        self.user_item_matrix = None
        self.user_similarity = None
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
        
        # Матрица сходства между пользователями
        self.user_similarity = cosine_similarity(self.user_item_matrix.values)
    
    def recommend(self, user_id: int, n_recommendations: int = 10) -> List[int]:
        """
        Рекомендует предметы для пользователя.
        """
        if self.user_similarity is None:
            raise ValueError("Модель не обучена. Вызовите fit() сначала.")
        
        if user_id not in self.user_ids:
            return []
        
        user_idx = np.where(self.user_ids == user_id)[0][0]
        user_ratings = self.user_item_matrix.iloc[user_idx].values
        
        # Находим похожих пользователей (исключая самого пользователя)
        similarities = self.user_similarity[user_idx].copy()
        similarities[user_idx] = -1  # Исключаем себя
        
        # Берём топ-10 похожих пользователей
        top_similar_indices = np.argsort(similarities)[::-1][:10]
        
        # Считаем взвешенный рейтинг для каждого предмета
        item_scores = np.zeros(len(self.item_ids))
        
        for similar_idx in top_similar_indices:
            if similarities[similar_idx] > 0:
                similar_ratings = self.user_item_matrix.iloc[similar_idx].values
                item_scores += similarities[similar_idx] * similar_ratings
        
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