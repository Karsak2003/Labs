#!/usr/bin/env python3
"""
Сбор описаний товаров (книг) с books.toscrape.com.
Это учебный стенд для тренировки скрапинга — стабильная структура, 1000 товаров.
"""

import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
from tqdm import tqdm
import re

BASE_URL = "https://books.toscrape.com/catalogue/page-{}.html"

def collect_products(n_pages=10):
    """
    Собирает описания книг с books.toscrape.com.
    
    Args:
        n_pages: количество страниц (максимум 50)
    
    Returns:
        DataFrame с колонками: title, description, price, url, category
    """
    products = []
    
    for page in tqdm(range(1, n_pages + 1), desc="Сбор страниц"):
        url = BASE_URL.format(page)
        
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }
            resp = requests.get(url, headers=headers, timeout=15)
            resp.raise_for_status()
            
            soup = BeautifulSoup(resp.text, "lxml")
            
            # Ищем карточки товаров
            cards = soup.find_all("article", class_="product_pod")
            
            if not cards:
                print(f"⚠️ На странице {page} не найдено карточек")
                continue
            
            for card in cards:
                # Название
                title_tag = card.find("h3")
                title = title_tag.find("a").get("title", "") if title_tag else ""
                
                # Цена
                price_tag = card.find("p", class_="price_color")
                price_text = price_tag.get_text(strip=True) if price_tag else ""
                # Убираем символ валюты
                price = re.sub(r"[^\d.]", "", price_text)
                
                # Рейтинг (звёзды)
                rating_tag = card.find("p", class_="star-rating")
                rating = rating_tag.get("class", [""])[1] if rating_tag else ""
                rating_map = {"One": "1", "Two": "2", "Three": "3", "Four": "4", "Five": "5"}
                rating = rating_map.get(rating, "")
                
                # URL товара
                link_tag = card.find("h3").find("a") if card.find("h3") else None
                product_url = link_tag.get("href", "") if link_tag else ""
                if product_url and not product_url.startswith("http"):
                    product_url = "https://books.toscrape.com/catalogue/" + product_url
                
                # Описание — получаем со страницы товара (упрощённо: используем название как описание)
                # Для полноценного сбора нужно делать отдельный запрос на страницу товара
                description = title  # fallback
                
                if title:
                    products.append({
                        "title": title,
                        "description": description,
                        "price": price,
                        "rating": rating,
                        "url": product_url,
                        "category": "books"
                    })
            
            time.sleep(0.5)
            
        except Exception as e:
            print(f"❌ Ошибка на странице {page}: {e}")
            continue
    
    df = pd.DataFrame(products)
    df = df.drop_duplicates(subset=["url"])
    
    return df

def collect_detailed_descriptions(df, n_items=50):
    """
    Опционально: собирает полные описания со страниц товаров.
    Медленно (доп. запрос на каждую книгу), но даёт реальный текст.
    """
    descriptions = []
    
    for _, row in tqdm(df.head(n_items).iterrows(), total=n_items, desc="Сбор описаний"):
        try:
            resp = requests.get(row["url"], timeout=15)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "lxml")
            
            desc_tag = soup.find("p", id="product_description")
            if desc_tag:
                # Берём текст до следующего <p> или до конца
                full_text = desc_tag.get_text(strip=True)
                # Иногда описание продолжается в следующем <p>
                next_p = desc_tag.find_next("p")
                if next_p and not next_p.get("class"):
                    full_text += " " + next_p.get_text(strip=True)
                descriptions.append(full_text)
            else:
                descriptions.append(row["title"])
            
            time.sleep(0.3)
            
        except Exception as e:
            print(f"⚠️ Ошибка при загрузке {row['url']}: {e}")
            descriptions.append(row["title"])
    
    # Обновляем DataFrame
    df.loc[:len(descriptions) - 1, "description"] = descriptions
    
    return df

if __name__ == "__main__":
    print("Сбор описаний товаров (книг) с books.toscrape.com...")
    
    # Шаг 1: собираем базовые данные
    df = collect_products(n_pages=10)
    print(f"\n✅ Собрано {len(df)} товаров (базовые данные)")
    
    # Шаг 2: собираем полные описания для первых 100 книг
    print("\nСбор полных описаний (это займёт ~1 минуту)...")
    df = collect_detailed_descriptions(df, n_items=100)
    
    # Сохраняем
    df.to_csv("products_descriptions.csv", index=False, encoding="utf-8")
    
    print(f"\n✅ Итого {len(df)} товаров с описаниями")
    print(f"Сохранено в: data/products_descriptions.csv")
    print(f"\nПример:")
    print(df[["title", "price", "description"]].head(3))
    print(f"\nСредняя длина описания: {df['description'].str.len().mean():.0f} символов")