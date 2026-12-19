#!/usr/bin/env python3
"""
Сбор новостей с Habr.com для тематического моделирования.
"""

import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
from tqdm import tqdm
import re

def collect_habr_news(n_pages=20, delay=1.0):
    """
    Собирает новости с Habr.com.
    
    Args:
        n_pages: количество страниц для обхода
        delay: задержка между запросами
    
    Returns:
        DataFrame с колонками: title, text, url, date
    """
    base_url = "https://habr.com/ru/all/page{}/"
    
    articles = []
    
    for page in tqdm(range(1, n_pages + 1), desc="Сбор страниц"):
        url = base_url.format(page)
        
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }
            resp = requests.get(url, headers=headers, timeout=15)
            resp.raise_for_status()
            
            soup = BeautifulSoup(resp.text, "lxml")
            
            # Ищем статьи
            article_blocks = soup.find_all("article", class_="tm-articles-list__item")
            
            for block in article_blocks:
                # Заголовок
                title_tag = block.find("a", class_="tm-title__link")
                if not title_tag:
                    continue
                
                title = title_tag.get_text(strip=True)
                article_url = title_tag.get("href")
                if not article_url.startswith("http"):
                    article_url = "https://habr.com" + article_url
                
                # Дата
                date_tag = block.find("time")
                date = date_tag.get("datetime", "") if date_tag else ""
                
                # Краткое описание (если есть)
                summary_tag = block.find("div", class_="article-formatted")
                summary = summary_tag.get_text(strip=True) if summary_tag else ""
                
                # Если нет полного текста, берём summary
                if not summary:
                    summary = title  # fallback
                
                articles.append({
                    "title": title,
                    "text": summary,
                    "url": article_url,
                    "date": date
                })
            
            time.sleep(delay)
            
        except Exception as e:
            print(f"Ошибка на странице {page}: {e}")
            continue
    
    df = pd.DataFrame(articles)
    
    # Удаляем дубликаты
    df = df.drop_duplicates(subset=["url"])
    
    return df

if __name__ == "__main__":
    print("Сбор новостей с Habr.com...")
    df = collect_habr_news(n_pages=20, delay=1.0)
    
    # Сохраняем
    df.to_csv("habr_news.csv", index=False, encoding="utf-8")
    
    print(f"\n✅ Собрано {len(df)} новостей")
    print(f"Сохранено в: data/habr_news.csv")
    print(f"\nПример:")
    print(df.head(3))