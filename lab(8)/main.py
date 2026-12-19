#!/usr/bin/env python3
"""
Практика 7: Рекомендательные системы.
CLI-интерфейс для запуска экспериментов.
"""

import argparse
import json
import sys
from pathlib import Path
from datetime import datetime

import pandas as pd
from tabulate import tabulate

from utils.data_loader import load_data, split_data
from utils.metrics import evaluate_model
from models.content_based import ContentBasedRecommender
from models.collaborative import UserBasedCollaborative
from models.item_based import ItemBasedCollaborative

def setup_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Рекомендательные системы: контентная и коллаборативная фильтрация",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры:
  python main.py --model all --k 5 10 20
  python main.py --model content --n-recs 10
  python main.py --model collaborative --test-size 0.2
        """
    )
    
    parser.add_argument(
        "--model",
        choices=["content", "user-collab", "item-collab", "all"],
        default="all",
        help="Тип модели для запуска"
    )
    parser.add_argument(
        "--k",
        type=int,
        nargs="+",
        default=[5, 10, 20],
        help="Значения K для метрик @K (по умолчанию: 5 10 20)"
    )
    parser.add_argument(
        "--n-recs",
        type=int,
        default=20,
        help="Количество рекомендаций для каждого пользователя (по умолчанию: 20)"
    )
    parser.add_argument(
        "--test-size",
        type=float,
        default=0.2,
        help="Доля данных для тестирования (по умолчанию: 0.2)"
    )
    parser.add_argument(
        "--data-dir",
        type=str,
        default="data",
        help="Путь к директории с данными (по умолчанию: data)"
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="output",
        help="Путь к директории для результатов (по умолчанию: output)"
    )
    
    return parser

def run_experiment(model_name: str, train_df: pd.DataFrame, test_df: pd.DataFrame, 
                   items_meta: pd.DataFrame, k_values: list, n_recs: int) -> dict:
    """
    Запускает эксперимент для одной модели.
    """
    print(f"\n{'='*60}")
    print(f"Модель: {model_name}")
    print(f"{'='*60}")
    
    # Подготовка тестовых данных
    test_data = {}
    for user_id, user_test in test_df.groupby('user_id'):
        relevant_items = set(user_test[user_test['rating'] >= 4]['item_id'].values)
        if len(relevant_items) > 0:
            test_data[user_id] = relevant_items
    
    print(f"Пользователей в тесте: {len(test_data)}")
    
    # Обучение и генерация рекомендаций
    if model_name == "content":
        model = ContentBasedRecommender()
        model.fit(items_meta)
        recommendations = model.get_recommendations_for_all_users(train_df, n_recs)
    
    elif model_name == "user-collab":
        model = UserBasedCollaborative()
        model.fit(train_df)
        recommendations = model.get_recommendations_for_all_users(n_recs)
    
    elif model_name == "item-collab":
        model = ItemBasedCollaborative()
        model.fit(train_df)
        recommendations = model.get_recommendations_for_all_users(n_recs)
    
    # Оценка
    total_items = items_meta['item_id'].nunique()
    metrics = evaluate_model(recommendations, test_data, k_values, total_items)
    
    # Вывод результатов
    print("\nРезультаты:")
    results_table = []
    for k in k_values:
        results_table.append([
            f"@{k}",
            f"{metrics[f'precision@{k}']:.4f}",
            f"{metrics[f'recall@{k}']:.4f}",
            f"{metrics[f'f1@{k}']:.4f}",
            f"{metrics[f'ndcg@{k}']:.4f}"
        ])
    
    results_table.append([
        "Coverage",
        f"{metrics['coverage']:.4f}",
        "-",
        "-",
        "-"
    ])
    
    print(tabulate(
        results_table,
        headers=["K", "Precision", "Recall", "F1", "NDCG"],
        tablefmt="grid"
    ))
    
    return {
        "model": model_name,
        "metrics": metrics,
        "recommendations": recommendations
    }

def manual_analysis(train_df: pd.DataFrame, test_df: pd.DataFrame, 
                    recommendations: dict, n_samples: int = 3):
    """
    Ручной разбор результатов для нескольких пользователей.
    """
    print(f"\n{'='*60}")
    print("РУЧНОЙ РАЗБОР РЕЗУЛЬТАТОВ")
    print(f"{'='*60}")
    
    # Берём первых N пользователей из теста
    test_users = list(test_df['user_id'].unique())[:n_samples]
    
    for user_id in test_users:
        print(f"\n--- Пользователь {user_id} ---")
        
        # Что пользователь оценил в train
        user_train = train_df[train_df['user_id'] == user_id]
        print(f"Оценок в train: {len(user_train)}")
        print(f"Средний рейтинг: {user_train['rating'].mean():.2f}")
        
        liked_items = user_train[user_train['rating'] >= 4]['item_id'].tolist()
        print(f"Понравившихся предметов (rating >= 4): {len(liked_items)}")
        if len(liked_items) > 0:
            print(f"  ID: {liked_items[:5]}{'...' if len(liked_items) > 5 else ''}")
        
        # Что в тесте
        user_test = test_df[test_df['user_id'] == user_id]
        relevant_items = set(user_test[user_test['rating'] >= 4]['item_id'].values)
        print(f"Релевантных в тесте: {len(relevant_items)}")
        
        # Рекомендации
        recs = recommendations.get(user_id, [])
        print(f"Рекомендаций: {len(recs)}")
        if len(recs) > 0:
            print(f"  Топ-5: {recs[:5]}")
            
            # Сколько попало в релевантные
            hits = len(set(recs) & relevant_items)
            print(f"  Попаданий в релевантные: {hits}/{len(relevant_items)}")

def main():
    parser = setup_parser()
    args = parser.parse_args()
    
    # Создаём директорию для результатов
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Загрузка данных
    print("Загрузка данных...")
    interactions, items_meta = load_data(args.data_dir)
    print(f"Взаимодействий: {len(interactions)}")
    print(f"Пользователей: {interactions['user_id'].nunique()}")
    print(f"Предметов: {interactions['item_id'].nunique()}")
    
    # Разделение данных
    print(f"\nРазделение данных (test_size={args.test_size})...")
    train_df, test_df = split_data(interactions, args.test_size)
    print(f"Train: {len(train_df)} взаимодействий")
    print(f"Test: {len(test_df)} взаимодействий")
    
    # Запуск экспериментов
    results = {}
    
    if args.model in ["content", "all"]:
        results["content"] = run_experiment(
            "content", train_df, test_df, items_meta, args.k, args.n_recs
        )
    
    if args.model in ["user-collab", "all"]:
        results["user-collab"] = run_experiment(
            "user-collab", train_df, test_df, items_meta, args.k, args.n_recs
        )
    
    if args.model in ["item-collab", "all"]:
        results["item-collab"] = run_experiment(
            "item-collab", train_df, test_df, items_meta, args.k, args.n_recs
        )
    
    # Ручной разбор
    if results:
        first_model = list(results.keys())[0]
        manual_analysis(train_df, test_df, results[first_model]["recommendations"])
    
    # Сохранение результатов
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    results_file = output_dir / f"results_{timestamp}.json"
    
    # Сохраняем только метрики (рекомендации слишком большие)
    save_data = {
        "timestamp": timestamp,
        "config": {
            "test_size": args.test_size,
            "n_recs": args.n_recs,
            "k_values": args.k
        },
        "results": {
            model: {"metrics": data["metrics"]}
            for model, data in results.items()
        }
    }
    
    with open(results_file, "w", encoding="utf-8") as f:
        json.dump(save_data, f, ensure_ascii=False, indent=2)
    
    print(f"\n✅ Результаты сохранены в: {results_file}")
    
    return 0

if __name__ == "__main__":
    sys.exit(main())