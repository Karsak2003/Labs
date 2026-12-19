#!/usr/bin/env python3
"""
Лабораторная работа №2: Граф информационно-аналитических веб-ресурсов
металлургической промышленности РФ и ближнего зарубежья.
"""

import argparse
import csv
import json
import sys
import time
from pathlib import Path
from typing import NamedTuple
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from tqdm import tqdm

from razdel import sentenize, tokenize
import pymorphy3

import graphviz


# ============================================================
# Константы и структуры данных
# ============================================================
AVAILABLE_PARSERS = ["html.parser", "lxml", "html5lib"]
AVAILABLE_FORMATS = ["pdf", "svg", "png"]

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)

TEXT_TAGS = ["p", "h1", "h2", "h3", "h4", "h5", "h6", "li", "article", "section"]

STOP_WORDS = {
    "и", "в", "во", "не", "что", "он", "на", "я", "с", "со", "как",
    "а", "то", "все", "она", "так", "его", "но", "да", "ты", "к",
    "у", "же", "вы", "за", "бы", "по", "только", "ее", "мне", "было",
    "вот", "от", "меня", "еще", "нет", "о", "из", "ему", "теперь",
    "когда", "даже", "ну", "вдруг", "ли", "если", "уже", "или", "ни",
    "быть", "был", "была", "были", "это", "для", "чтобы", "есть",
    "каждый", "который", "его", "её", "их", "мы", "вы", "они",
    "этот", "тот", "такой", "какой", "можно", "нужно", "иметь",
    "год", "года", "лет", "г", "т", "д", "руб", "тыс", "млн",
    "также", "однако", "кроме", "через", "между", "после", "перед",
    "при", "над", "под", "об", "без", "до",
}

EXCLUDED_POS = {"PREP", "CONJ", "PRCL", "INTJ", "NPRO", "NUMR", "Apro"}

_morph_analyzer = None

def _get_morph():
    global _morph_analyzer
    if _morph_analyzer is None:
        _morph_analyzer = pymorphy3.MorphAnalyzer()
    return _morph_analyzer

def load_blacklist(filepath: str = "blacklist.txt") -> set[str]:
    """Загружает чёрный список общих слов из файла (слова разделены пробелами)."""
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            content = f.read()
        return set(content.split())
    except FileNotFoundError:
        print(f"⚠️ Файл {filepath} не найден. Используется пустой чёрный список.", file=sys.stderr)
        return set()

class Resource(NamedTuple):
    url: str
    name: str
    terms: set[str]
    text_len: int

# ============================================================
# 1. CLI-парсер (argparse)
# ============================================================
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Построение графа металлургических веб-ресурсов",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Примеры:\n"
            "  python main.py urls.txt\n"
            "  python main.py urls.txt --parser lxml --threshold 3\n"
            "  python main.py urls.txt --no-render\n"
            "  python main.py urls.txt --render --format svg\n"
        ),
    )
    parser.add_argument("input_file", help="Путь к текстовому файлу со списком URL")
    parser.add_argument("--parser", choices=AVAILABLE_PARSERS, default="lxml", help="Парсер BeautifulSoup")
    parser.add_argument("--threshold", type=int, default=3, help="Мин. число общих терминов для ребра")
    parser.add_argument("--top-n", type=int, default=50, help="Сколько топ-терминов брать с каждой страницы")
    
    # ИСПРАВЛЕНИЕ: BooleanOptionalAction вместо "--render/--no-render"
    parser.add_argument(
        "--render",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Рендерить граф в файл (по умолчанию ДА). DOT сохраняется всегда",
    )
    
    parser.add_argument("--format", choices=AVAILABLE_FORMATS, default="pdf", help="Формат рендеринга")
    parser.add_argument("--output", default="metallurgy_graph", help="Базовое имя выходного файла (без расширения)")
    parser.add_argument("--timeout", type=int, default=15, help="Таймаут HTTP-запроса в секундах")
    parser.add_argument("--delay", type=float, default=0.5, help="Задержка между запросами в секундах")
    parser.add_argument("--blacklist", type=str, default="blacklist.txt", help="Путь к файлу с чёрным списком слов")
    return parser

# ============================================================
# 2. Загрузка и парсинг страницы
# ============================================================
def fetch_page(url: str, parser: str, timeout: int) -> BeautifulSoup | None:
    headers = {"User-Agent": DEFAULT_USER_AGENT}
    try:
        resp = requests.get(url, headers=headers, timeout=timeout)
        resp.raise_for_status()
        return BeautifulSoup(resp.text, parser)
    except requests.RequestException as e:
        print(f"  [!] Ошибка загрузки {url}: {e}", file=sys.stderr)
        return None
    except Exception as e:
        print(f"  [!] Ошибка парсинга {url}: {e}", file=sys.stderr)
        return None

# ============================================================
# 3. Извлечение текста и терминов
# ============================================================
def extract_text(soup: BeautifulSoup) -> str:
    for tag in soup(["script", "style", "nav", "footer", "header", "noscript"]):
        tag.decompose()
    pieces = []
    for tag in soup.find_all(TEXT_TAGS):
        text = tag.get_text(separator=" ", strip=True)
        if text:
            pieces.append(text)
    return " ".join(pieces)

def extract_terms(text: str, top_n: int, generic_words: set[str]) -> set[str]:
    if not text or len(text) < 50:
        return set()

    morph = _get_morph()
    term_freq: dict[str, int] = {}

    for sent in sentenize(text):
        tokens = list(tokenize(sent.text))
        parses = []
        for t in tokens:
            word = t.text.strip().lower()
            if word in STOP_WORDS or word in generic_words:
                parses.append(None)
                continue
            p = morph.parse(t.text)
            if not p:
                parses.append(None)
                continue
            best = p[0]
            if best.tag.POS in EXCLUDED_POS:
                parses.append(None)
                continue
            parses.append(best)

        for i in range(len(parses) - 1):
            cur = parses[i]
            nxt = parses[i + 1]
            if cur is None or nxt is None:
                continue

            if cur.tag.POS == "ADJF" and nxt.tag.POS == "NOUN":
                term = f"{cur.normal_form} {nxt.normal_form}"
                if nxt.normal_form not in generic_words and cur.normal_form not in generic_words:
                    term_freq[term] = term_freq.get(term, 0) + 1
            elif cur.tag.POS == "NOUN" and nxt.tag.POS == "NOUN":
                term = f"{cur.normal_form} {nxt.normal_form}"
                if nxt.normal_form not in generic_words and cur.normal_form not in generic_words:
                    term_freq[term] = term_freq.get(term, 0) + 1

        for p in parses:
            if p is not None and p.tag.POS == "NOUN":
                lemma = p.normal_form
                if len(lemma) >= 4 and lemma.isalpha() and lemma not in generic_words:
                    term_freq[lemma] = term_freq.get(lemma, 0) + 1

    sorted_terms = sorted(term_freq.items(), key=lambda x: -x[1])
    return {t for t, _ in sorted_terms[:top_n]}

def extract_domain(url: str) -> str:
    parsed = urlparse(url)
    host = parsed.netloc or parsed.path
    return host.replace("www.", "")

# ============================================================
# 4. Построение графа
# ============================================================
def build_graph(resources: list[Resource], threshold: int) -> graphviz.Digraph:
    if graphviz is None:
        raise RuntimeError("graphviz не установлен. Выполните: pip install graphviz")

    dot = graphviz.Digraph(name="MetallurgyGraph", comment="Граф металлургических веб-ресурсов", format="pdf")
    dot.attr(rankdir="LR", label="Граф металлургических веб-ресурсов\nСвязи по общим ключевым терминам", labelloc="t", fontsize="16")
    dot.attr("node", shape="box", style="filled", fillcolor="lightblue")
    dot.attr("edge", color="gray60")

    for r in resources:
        tooltip = f"{r.url}\nТерминов: {len(r.terms)}"
        dot.node(r.name, label=r.name, URL=r.url, tooltip=tooltip)

    edges_count = 0
    for i in range(len(resources)):
        for j in range(i + 1, len(resources)):
            common = resources[i].terms & resources[j].terms
            if len(common) >= threshold:
                penwidth = min(1.0 + len(common) * 0.3, 5.0)
                dot.edge(
                    resources[i].name, resources[j].name,
                    penwidth=str(penwidth), label=str(len(common)),
                    tooltip=", ".join(sorted(list(common))[:10]),
                )
                edges_count += 1

    print(f"✅ Граф построен: {len(resources)} узлов, {edges_count} рёбер")
    return dot

# ============================================================
# 5. Сохранение артефактов в папку output
# ============================================================
def export_terms(resources: list[Resource], output_base: str) -> None:
    data = []
    for r in resources:
        data.append({
            "url": r.url, "name": r.name, "terms_count": len(r.terms),
            "text_len": r.text_len, "terms": sorted(list(r.terms))
        })
    
    json_path = f"{output_base}_terms.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"💾 Термины сохранены в JSON: {json_path}")

    csv_path = f"{output_base}_terms.csv"
    with open(csv_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["url", "name", "terms_count", "text_len", "terms"])
        for item in data:
            writer.writerow([item["url"], item["name"], item["terms_count"], item["text_len"], " | ".join(item["terms"])])
    print(f"💾 Термины сохранены в CSV: {csv_path}")

def save_graph(dot, output_base: str, render: bool, fmt: str) -> None:
    dot_path = f"{output_base}.dot"
    with open(dot_path, "w", encoding="utf-8") as file:
        file.write(dot.source)
    print(f"💾 DOT-файл сохранён: {dot_path}")

    if render:
        dot.format = fmt
        rendered_path = dot.render(filename=output_base, cleanup=True)
        print(f"🖼️ Граф отрендерен в: {rendered_path}")
    else:
        print("ℹ️  Рендеринг пропущен (--no-render)")

# ============================================================
# 6. Основная логика
# ============================================================
def load_urls(path: str) -> list[str]:
    urls = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if not line.startswith(("http://", "https://")):
                line = "https://" + line
            urls.append(line)
    return urls

def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    # ИСПРАВЛЕНИЕ: Создание папки output, если её нет
    output_dir = Path("output")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Формируем полный путь для выходных файлов внутри папки output
    output_base = str(output_dir / args.output)

    if graphviz is None:
        print("❌ graphviz не установлен", file=sys.stderr)
        return 1

    if args.render:
        import shutil
        if shutil.which("dot") is None:
            print("❌ Системный graphviz (бинарь 'dot') не найден. Установите его через apt/choco/brew", file=sys.stderr)
            return 1

    urls = load_urls(args.input_file)
    if len(urls) < 25:
        print(f"⚠️  В списке только {len(urls)} URL. По заданию требуется минимум 25.", file=sys.stderr)

    # Загрузка чёрного списка
    generic_words = load_blacklist(args.blacklist)

    print(f"🌐 Парсер BS4: {args.parser}")
    print(f"🔗 URL-ов в списке: {len(urls)}")
    print(f"🎯 Порог пересечения терминов: {args.threshold}")
    print(f"📊 Топ-N терминов с каждой страницы: {args.top_n}")
    print(f"🖼️  Рендеринг: {'ДА (' + args.format + ')' if args.render else 'НЕТ'}")
    print(f"📁 Выходная директория: {output_dir.absolute()}")
    print("─" * 60)

    resources: list[Resource] = []
    failed = 0

    for url in tqdm(urls, desc="Сбор ресурсов"):
        soup = fetch_page(url, args.parser, args.timeout)
        if soup is None:
            failed += 1
            continue

        text = extract_text(soup)
        terms = extract_terms(text, args.top_n, generic_words)

        if not terms:
            print(f"  [!] Нет терминов на {url}", file=sys.stderr)
            continue

        resources.append(Resource(url=url, name=extract_domain(url), terms=terms, text_len=len(text)))
        time.sleep(args.delay)

    print("─" * 60)
    print(f"✅ Успешно обработано: {len(resources)}")
    print(f"❌ Ошибок: {failed}")

    if len(resources) < 2:
        print("❌ Недостаточно ресурсов для построения графа", file=sys.stderr)
        return 1

    dot = build_graph(resources, args.threshold)
    save_graph(dot, output_base, args.render, args.format)
    export_terms(resources, output_base)

    print("\n📈 Статистика по ресурсам:")
    for r in sorted(resources, key=lambda x: len(x.terms), reverse=True)[:5]:
        print(f"  • {r.name:<30} терминов: {len(r.terms):<4} текста: {r.text_len}")

    return 0

if __name__ == "__main__":
    sys.exit(main())