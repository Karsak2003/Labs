#!/usr/bin/env python3
"""
Практика 5: Тематическое моделирование (двуязычная версия).
LDA (gensim) + NMF (sklearn) с автоподбором числа тем.
Поддерживает русский и английский языки с автоопределением.
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import List, Dict, Tuple

import numpy as np
import pandas as pd
from tqdm import tqdm

import nltk
# nltk.download('wordnet')

# ============================================================
# Ленивая инициализация анализаторов (создаются ОДИН раз)
# ============================================================
_morph_analyzer = None
_nltk_lemmatizer = None
_nltk_tagger_loaded = False

def _get_morph():
    """Ленивая инициализация pymorphy3."""
    global _morph_analyzer
    if _morph_analyzer is None:
        import pymorphy3
        _morph_analyzer = pymorphy3.MorphAnalyzer()
    return _morph_analyzer

def _get_nltk_lemmatizer():
    """Ленивая инициализация NLTK WordNetLemmatizer."""
    global _nltk_lemmatizer
    if _nltk_lemmatizer is None:
        import nltk
        _nltk_lemmatizer = nltk.WordNetLemmatizer()
    return _nltk_lemmatizer

# ============================================================
# Стоп-слова для двух языков
# ============================================================
STOP_WORDS_RU = {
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
    "при", "над", "под", "об", "без", "до", "от", "к", "по",
}

STOP_WORDS_EN = {
    "i", "me", "my", "myself", "we", "our", "ours", "ourselves", "you",
    "your", "yours", "yourself", "yourselves", "he", "him", "his",
    "himself", "she", "her", "hers", "herself", "it", "its", "itself",
    "they", "them", "their", "theirs", "themselves", "what", "which",
    "who", "whom", "this", "that", "these", "those", "am", "is", "are",
    "was", "were", "be", "been", "being", "have", "has", "had", "having",
    "do", "does", "did", "doing", "a", "an", "the", "and", "but", "if",
    "or", "because", "as", "until", "while", "of", "at", "by", "for",
    "with", "about", "against", "between", "into", "through", "during",
    "before", "after", "above", "below", "to", "from", "up", "down",
    "in", "out", "on", "off", "over", "under", "again", "further",
    "then", "once", "here", "there", "when", "where", "why", "how",
    "all", "any", "both", "each", "few", "more", "most", "other",
    "some", "such", "no", "nor", "not", "only", "own", "same", "so",
    "than", "too", "very", "s", "t", "can", "will", "just", "don",
    "should", "now",
}

# ============================================================
# Определение языка
# ============================================================
def detect_language(text: str) -> str:
    """
    Определяет язык текста.
    Возвращает 'ru' или 'en'.
    """
    # Быстрая эвристика по кириллице
    cyrillic_count = len(re.findall(r"[а-яА-ЯёЁ]", text))
    latin_count = len(re.findall(r"[a-zA-Z]", text))
    
    if cyrillic_count > latin_count * 2:
        return "ru"
    if latin_count > cyrillic_count * 2:
        return "en"
    
    # Если смешанный или непонятный — используем langdetect
    try:
        from langdetect import detect
        lang = detect(text)
        return "ru" if lang.startswith("ru") else "en"
    except Exception:
        # Fallback: если langdetect упал, используем эвристику
        return "ru" if cyrillic_count >= latin_count else "en"

# ============================================================
# Лемматизация для каждого языка
# ============================================================
def _lemmatize_ru(text: str) -> List[str]:
    """Лемматизация русского текста."""
    morph = _get_morph()
    
    # Оставляем только кириллицу
    text = re.sub(r"[^а-яА-ЯёЁ\s]", " ", text)
    text = text.lower()
    
    words = text.split()
    lemmas = []
    
    for word in words:
        if len(word) < 3 or word in STOP_WORDS_RU:
            continue
        
        parses = morph.parse(word)
        if not parses:
            continue
        
        best = parses[0]
        if best.tag.POS in ("NOUN", "ADJF", "VERB", "INFN"):
            lemmas.append(best.normal_form)
    
    return lemmas

def _get_wordnet_pos(treebank_tag: str) -> str:
    """Конвертирует POS-тег NLTK в формат WordNet."""
    from nltk.corpus import wordnet
    if treebank_tag.startswith("J"):
        return wordnet.ADJ
    elif treebank_tag.startswith("V"):
        return wordnet.VERB
    elif treebank_tag.startswith("N"):
        return wordnet.NOUN
    elif treebank_tag.startswith("R"):
        return wordnet.ADV
    return wordnet.NOUN

def _lemmatize_en(text: str) -> List[str]:
    """Лемматизация английского текста."""
    import nltk
    from nltk.corpus import wordnet
    
    lemmatizer = _get_nltk_lemmatizer()
    
    # Оставляем только латиницу
    text = re.sub(r"[^a-zA-Z\s]", " ", text)
    text = text.lower()
    
    words = text.split()
    if len(words) < 2:
        return []
    
    # POS-теггинг
    try:
        tagged = nltk.pos_tag(words)
    except Exception:
        tagged = [(w, "NN") for w in words]
    
    lemmas = []
    for word, tag in tagged:
        if len(word) < 3 or word in STOP_WORDS_EN:
            continue
        
        wn_pos = _get_wordnet_pos(tag)
        lemma = lemmatizer.lemmatize(word, pos=wn_pos)
        
        # Берём только значимые части речи
        if tag.startswith(("NN", "JJ", "VB")):
            lemmas.append(lemma)
    
    return lemmas

def lemmatize_text(text: str) -> List[str]:
    """
    Универсальная лемматизация с автоопределением языка.
    """
    if not text or len(text) < 10:
        return []
    
    lang = detect_language(text)
    
    if lang == "ru":
        return _lemmatize_ru(text)
    else:
        return _lemmatize_en(text)

# ============================================================
# Загрузка датасетов
# ============================================================
def load_dataset(dataset_name: str) -> Tuple[List[str], List[str]]:
    """
    Загружает датасет.
    
    Args:
        dataset_name: "habr", "products", или путь к CSV
    
    Returns:
        texts, titles
    """
    data_dir = Path("data")
    
    if dataset_name == "habr":
        csv_path = data_dir / "habr_news.csv"
        if not csv_path.exists():
            print(f"❌ Файл {csv_path} не найден. Запустите: python data/collect_habr_news.py")
            sys.exit(1)
        df = pd.read_csv(csv_path)
        texts = df["text"].fillna("").tolist()
        titles = df["title"].fillna("").tolist()
        
    elif dataset_name == "products":
        csv_path = data_dir / "products_descriptions.csv"
        if not csv_path.exists():
            print(f"❌ Файл {csv_path} не найден. Запустите: python data/collect_products.py")
            sys.exit(1)
        df = pd.read_csv(csv_path)
        texts = df["description"].fillna("").tolist()
        titles = df["title"].fillna("").tolist()
        
    else:
        csv_path = Path(dataset_name)
        if not csv_path.exists():
            print(f"❌ Файл {csv_path} не найден")
            sys.exit(1)
        df = pd.read_csv(csv_path)
        text_col = next((c for c in ["text", "description", "content"] if c in df.columns), None)
        title_col = next((c for c in ["title", "name"] if c in df.columns), None)
        if not text_col:
            print("❌ Не найдена колонка с текстом")
            sys.exit(1)
        texts = df[text_col].fillna("").tolist()
        titles = df[title_col].fillna("").tolist() if title_col else [""] * len(texts)
    
    return texts, titles

def preprocess_documents(texts: List[str]) -> List[List[str]]:
    """Предобработка документов с диагностикой и поддержкой двух языков."""
    docs = []
    empty_count = 0
    short_count = 0
    lang_stats = {"ru": 0, "en": 0}
    
    for text in tqdm(texts, desc="Лемматизация"):
        if not text or len(text) < 10:
            empty_count += 1
            continue
        
        # Определяем язык для статистики
        lang = detect_language(text)
        lang_stats[lang] += 1
        
        lemmas = lemmatize_text(text)
        
        if len(lemmas) == 0:
            empty_count += 1
            continue
        
        if len(lemmas) >= 2:  # Порог снижен с 3 до 2
            docs.append(lemmas)
        else:
            short_count += 1
    
    print(f"\n📊 Статистика предобработки:")
    print(f"  • Исходных документов: {len(texts)}")
    print(f"  • Пустых после лемматизации: {empty_count}")
    print(f"  • Коротких (< 2 слов): {short_count}")
    print(f"  • Прошло фильтр: {len(docs)}")
    print(f"  • Языки: русский={lang_stats['ru']}, английский={lang_stats['en']}")
    
    if len(docs) == 0:
        print("\n❌ ВСЕ документы отфильтрованы!")
        print("💡 Запустите: python data/debug_preprocessing.py")
    
    return docs

# ============================================================
# LDA (gensim)
# ============================================================
def run_lda(docs: List[List[str]], n_topics: int, output_dir: Path):
    """Запуск LDA."""
    from gensim import corpora
    from gensim.models import LdaModel
    from gensim.models.coherencemodel import CoherenceModel
    
    print(f"\n{'='*60}")
    print(f"LDA: {n_topics} тем")
    print(f"{'='*60}")
    
    dictionary = corpora.Dictionary(docs)
    corpus = [dictionary.doc2bow(doc) for doc in docs]
    
    model = LdaModel(
        corpus=corpus,
        id2word=dictionary,
        num_topics=n_topics,
        random_state=42,
        passes=10,
        alpha="auto"
    )
    
    coherence_model = CoherenceModel(
        model=model, texts=docs, dictionary=dictionary, coherence="c_v"
    )
    coherence = coherence_model.get_coherence()
    
    print(f"Coherence: {coherence:.4f}")
    
    topics = []
    for topic_id in range(n_topics):
        top_words = model.show_topic(topic_id, topn=10)
        words = [word for word, _ in top_words]
        topics.append({
            "topic_id": topic_id,
            "words": words,
            "top_words_str": ", ".join(words)
        })
        print(f"Тема {topic_id}: {', '.join(words[:5])}")
    
    output_dir.mkdir(parents=True, exist_ok=True)
    
    with open(output_dir / "lda_topics.json", "w", encoding="utf-8") as f:
        json.dump({"coherence": coherence, "topics": topics}, f, ensure_ascii=False, indent=2)
    
    print(f"💾 Сохранено в: {output_dir / 'lda_topics.json'}")
    
    return model, coherence, topics

# ============================================================
# NMF (sklearn)
# ============================================================
def run_nmf(docs: List[List[str]], n_topics: int, output_dir: Path):
    """Запуск NMF."""
    from sklearn.decomposition import NMF
    from sklearn.feature_extraction.text import TfidfVectorizer
    
    print(f"\n{'='*60}")
    print(f"NMF: {n_topics} тем")
    print(f"{'='*60}")
    
    texts_joined = [" ".join(doc) for doc in docs]
    vectorizer = TfidfVectorizer(max_features=5000)
    tfidf_matrix = vectorizer.fit_transform(texts_joined)
    
    model = NMF(n_components=n_topics, random_state=42, init="nndsvd")
    W = model.fit_transform(tfidf_matrix)
    H = model.components_
    
    feature_names = vectorizer.get_feature_names_out()
    
    topics = []
    for topic_id in range(n_topics):
        top_indices = H[topic_id].argsort()[-10:][::-1]
        top_words = [feature_names[i] for i in top_indices]
        topics.append({
            "topic_id": topic_id,
            "words": top_words,
            "top_words_str": ", ".join(top_words)
        })
        print(f"Тема {topic_id}: {', '.join(top_words[:5])}")
    
    coherence = 0.0
    
    output_dir.mkdir(parents=True, exist_ok=True)
    
    with open(output_dir / "nmf_topics.json", "w", encoding="utf-8") as f:
        json.dump({"coherence": coherence, "topics": topics}, f, ensure_ascii=False, indent=2)
    
    print(f"💾 Сохранено в: {output_dir / 'nmf_topics.json'}")
    
    return model, coherence, topics

# ============================================================
# CLI
# ============================================================
def main():
    parser = argparse.ArgumentParser(description="Тематическое моделирование (RU + EN)")
    parser.add_argument("--dataset", default="habr", help="habr, products, или путь к CSV")
    parser.add_argument("--method", default="lda", choices=["lda", "nmf", "both"])
    parser.add_argument("--topics", type=int, default=5, help="Число тем")
    parser.add_argument("--output-dir", default="output", help="Директория для результатов")
    
    args = parser.parse_args()
    
    print(f"Загрузка датасета: {args.dataset}")
    texts, titles = load_dataset(args.dataset)
    print(f"Документов: {len(texts)}")
    
    docs = preprocess_documents(texts)
    print(f"Документов после фильтрации: {len(docs)}")
    
    if len(docs) < 10:
        print(f"⚠️ Слишком мало документов ({len(docs)}) для тематического моделирования")
        sys.exit(1)
    
    output_dir = Path(args.output_dir)
    
    if args.method in ["lda", "both"]:
        run_lda(docs, args.topics, output_dir)
    
    if args.method in ["nmf", "both"]:
        run_nmf(docs, args.topics, output_dir)
    
    print("\n✅ Готово!")

if __name__ == "__main__":
    main()