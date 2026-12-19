#!/usr/bin/env python3
"""
Метрики качества для рекомендательных систем.
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Set

def precision_at_k(recommended: List[int], relevant: Set[int], k: int) -> float:
    """
    Precision@K: доля релевантных предметов в топ-K рекомендаций.
    """
    if k == 0:
        return 0.0
    recommended_k = recommended[:k]
    hits = len(set(recommended_k) & relevant)
    return hits / k

def recall_at_k(recommended: List[int], relevant: Set[int], k: int) -> float:
    """
    Recall@K: доля релевантных предметов, попавших в топ-K рекомендаций.
    """
    if len(relevant) == 0:
        return 0.0
    recommended_k = recommended[:k]
    hits = len(set(recommended_k) & relevant)
    return hits / len(relevant)

def f1_at_k(recommended: List[int], relevant: Set[int], k: int) -> float:
    """
    F1-score@K: гармоническое среднее Precision и Recall.
    """
    p = precision_at_k(recommended, relevant, k)
    r = recall_at_k(recommended, relevant, k)
    if p + r == 0:
        return 0.0
    return 2 * (p * r) / (p + r)

def ndcg_at_k(recommended: List[int], relevant: Set[int], k: int) -> float:
    """
    NDCG@K: нормализованный дисконтированный кумулятивный выигрыш.
    Учитывает позицию релевантных предметов.
    """
    if k == 0:
        return 0.0
    
    recommended_k = recommended[:k]
    
    # DCG
    dcg = 0.0
    for i, item in enumerate(recommended_k):
        if item in relevant:
            dcg += 1.0 / np.log2(i + 2)  # i+2 потому что индексация с 0
    
    # IDCG (идеальный порядок)
    ideal_hits = min(len(relevant), k)
    idcg = sum(1.0 / np.log2(i + 2) for i in range(ideal_hits))
    
    if idcg == 0:
        return 0.0
    
    return dcg / idcg

def coverage(recommended_items: Set[int], total_items: int) -> float:
    """
    Покрытие: доля предметов, которые были рекомендованы хотя бы одному пользователю.
    """
    if total_items == 0:
        return 0.0
    return len(recommended_items) / total_items

def evaluate_model(
    model_recommendations: Dict[int, List[int]],
    test_data: Dict[int, Set[int]],
    k_values: List[int] = [5, 10, 20],
    total_items: int = None
) -> Dict[str, float]:
    """
    Вычисляет все метрики для модели.
    
    Args:
        model_recommendations: {user_id: [recommended_item_ids]}
        test_data: {user_id: {relevant_item_ids}}
        k_values: список K для метрик @K
        total_items: общее количество предметов (для coverage)
    
    Returns:
        Словарь с метриками
    """
    metrics = {}
    all_recommended_items = set()
    
    for k in k_values:
        precisions = []
        recalls = []
        f1s = []
        ndcgs = []
        
        for user_id, relevant in test_data.items():
            if user_id not in model_recommendations:
                continue
            
            recommended = model_recommendations[user_id]
            all_recommended_items.update(recommended[:k])
            
            precisions.append(precision_at_k(recommended, relevant, k))
            recalls.append(recall_at_k(recommended, relevant, k))
            f1s.append(f1_at_k(recommended, relevant, k))
            ndcgs.append(ndcg_at_k(recommended, relevant, k))
        
        metrics[f'precision@{k}'] = np.mean(precisions) if precisions else 0.0
        metrics[f'recall@{k}'] = np.mean(recalls) if recalls else 0.0
        metrics[f'f1@{k}'] = np.mean(f1s) if f1s else 0.0
        metrics[f'ndcg@{k}'] = np.mean(ndcgs) if ndcgs else 0.0
    
    # Coverage
    if total_items is not None:
        metrics['coverage'] = coverage(all_recommended_items, total_items)
    
    return metrics