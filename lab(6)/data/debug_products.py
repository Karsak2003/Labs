#!/usr/bin/env python3
"""Диагностика: что возвращает сайт."""

import requests
from bs4 import BeautifulSoup

url = "https://webscraper.io/test-sites/e-commerce/allinone/computers/laptops?page=1"
headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

resp = requests.get(url, headers=headers, timeout=15)
print(f"Статус: {resp.status_code}")
print(f"Длина HTML: {len(resp.text)}")

soup = BeautifulSoup(resp.text, "lxml")

# Проверяем разные селекторы
selectors_to_test = [
    "div.col-sm-4",
    "div.thumbnail",
    "div.card",
    "div.product",
    "a.title",
    "p.description",
    "h4.price",
    "img",
]

for sel in selectors_to_test:
    found = soup.select(sel)
    print(f"  {sel:<25} → {len(found)}")

# Сохраняем HTML для ручного анализа
with open("debug_products.html", "w", encoding="utf-8") as f:
    f.write(resp.text)
print("\n💾 HTML сохранён в debug_products.html — откройте в браузере и изучите структуру")