#!/usr/bin/env python3
"""
Контентная рекомендательная модель.
Рекомендует предметы, похожие на те, которые пользователь оценил высоко.
"""

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from typing import List, Dict

class ContentBasedRecommender:
    """
    Контентная модель на основе TF-IDF и косинусного сходства.
    """
    
    def __init__(self):
        self.vectorizer = TfidfVectorizer()
        self.item_features = None
        self.similarity_matrix = None
        self.item_ids = None
    
    def fit(self, items_meta: pd.DataFrame):
        """
        Обучает модель на метаданных предметов.
        
        Args:
            items_meta: DataFrame с колонками item_id, category, price
        """
        # Создаём текстовое описание предмета
        items_meta = items_meta.copy()
        items_meta['description'] = (
            items_meta['category'] + ' ' + 
            (items_meta['price'] / 100).astype(int).astype(str)
        )
        
        self.item_ids = items_meta['item_id'].values
        
        # TF-IDF векторизация
        self.item_features = self.vectorizer.fit_transform(items_meta['description'])
        
        # Матрица сходства
        self.similarity_matrix = cosine_similarity(self.item_features)
    
    def recommend(self, user_items: pd.DataFrame, n_recommendations: int = 10) -> List[int]:
        """
        Рекомендует предметы для пользователя.
        
        Args:
            user_items: DataFrame с колонками item_id, rating (только высокие рейтинги)
            n_recommendations: количество рекомендаций
        
        Returns:
            Список item_id
        """
        if self.similarity_matrix is None:
            raise ValueError("Модель не обучена. Вызовите fit() сначала.")
        
        # Берём предметы с высоким рейтингом (>= 4)
        liked_items = user_items[user_items['rating'] >= 4]['item_id'].values
        
        if len(liked_items) == 0:
            return []
        
        # Находим индексы понравившихся предметов
        liked_indices = [np.where(self.item_ids == item_id)[0][0] for item_id in liked_items if item_id in self.item_ids]
        
        if len(liked_indices) == 0:
            return []
        
        # Усредняем сходства
        avg_similarity = self.similarity_matrix[liked_indices].mean(axis=0)
        
        # Исключаем уже оценённые предметы
        already_rated = set(user_items['item_id'].values)
        
        # Сортируем по сходству
        similar_indices = np.argsort(avg_similarity)[::-1]
        
        recommendations = []
        for idx in similar_indices:
            item_id = self.item_ids[idx]
            if item_id not in already_rated and len(recommendations) < n_recommendations:
                recommendations.append(item_id)
        
        return recommendations
    
    def get_recommendations_for_all_users(
        self, 
        train_df: pd.DataFrame, 
        n_recommendations: int = 10
    ) -> Dict[int, List[int]]:
        """
        Генерирует рекомендации для всех пользователей.
        """
        recommendations = {}
        
        for user_id, user_data in train_df.groupby('user_id'):
            recs = self.recommend(user_data, n_recommendations)
            recommendations[user_id] = recs
        
        return recommendations