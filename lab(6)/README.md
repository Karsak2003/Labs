
# Практика 5: Тематическое моделирование (LDA + NMF)

Реализация тематического моделирования с автоматическим подбором числа тем и интерпретацией результатов. Поддержка **русского и английского языков** с автоопределением.

## 🎯 Цель работы

- Реализовать два алгоритма тематического моделирования: **LDA** (Latent Dirichlet Allocation) и **NMF** (Non-negative Matrix Factorization)
- Автоматический подбор оптимального числа тем через метрику **coherence**
- Интерпретация тем на реальных данных
- Поддержка **двуязычных корпусов** (русский + английский)

## 🛠️ Стек технологий

| Компонент | Библиотека | Назначение |
|-----------|------------|------------|
| LDA   | `gensim` | Латентное размещение Дирихле |
| NMF | `scikit-learn` | Неотрицательная матричная факторизация |
| Морфология (RU) | `pymorphy3` | Лемматизация русского текста |
| Морфология (EN) | `nltk` | Лемматизация английского текста (WordNet) |
| Определение языка | `langdetect` | Автоопределение языка документа |
| Визуализация | `matplotlib` | Графики coherence, облака слов |
| CLI | `argparse` | Интерфейс командной строки |
| Прогресс | `tqdm` | Индикатор прогресса |

## 📋 Требования

- **Python** 3.11 или новее
- **NLTK data** (скачивается автоматически при первом запуске)

## 🚀 Установка

### 1. Клонирование и виртуальное окружение

```bash
git clone https://github.com/Karsak2003/Labs.git
cd Labs/lab\(6\)

# Создание виртуального окружения
python -m venv .venv

# Активация (Windows)
.venv\Scripts\activate

# Активация (Linux/macOS)
source .venv/bin/activate
```

### 2. Установка зависимостей

```bash
pip install -r requirements.txt
```

### 3. Загрузка данных NLTK

**Обязательно** для работы с английским текстом:

```bash
python -c "import nltk; nltk.download('punkt'); nltk.download('wordnet'); nltk.download('stopwords'); nltk.download('averaged_perceptron_tagger'); nltk.download('omw-1.4')"
```

### 4. Сбор данных

Для работы требуются **реальные данные**. Соберите два датасета:

#### Датасет 1: Новости с Habr.com (русский)

```bash
cd data
python collect_habr_news.py
cd ..
```

Соберёт ~200 новостей с habr.com в `data/habr_news.csv`.

#### Датасет 2: Описания товаров (английский)

```bash
cd data
python collect_products.py
cd ..
```

Соберёт ~200 описаний книг с books.toscrape.com в `data/products_descriptions.csv`.

**Альтернатива**: русскоязычные описания товаров из Википедии:

```bash
cd data
python collect_ru_products.py
cd ..
```
> Может работать нестабильно. Рекомендую использовать только английский датасет
## 📖 Использование

### Базовый запуск

```bash
# LDA на новостях Habr (русский)
python topic_modeling.py --dataset habr --method lda --topics 5 --output-dir output/habr

# NMF на описаниях товаров (английский)
python topic_modeling.py --dataset products --method nmf --topics 5 --output-dir output/products

# Оба метода на обоих датасетах
python topic_modeling.py --dataset habr --method both --topics 5 --output-dir output/habr_both
python topic_modeling.py --dataset products --method both --topics 5 --output-dir output/products_both
```

### Аргументы CLI

| Аргумент | Тип | По умолчанию | Описание |
|----------|-----|--------------|----------|
| `--dataset` | str | `habr` | Датасет: `habr`, `products`, или путь к CSV |
| `--method` | str | `lda` | Метод: `lda`, `nmf`, `both` |
| `--topics` | int | `5` | Число тем для моделирования |
| `--output-dir` | str | `output` | Директория для сохранения результатов |

### Примеры команд

```bash
# 1. LDA с 10 темами на новостях
python topic_modeling.py --dataset habr --method lda --topics 10 --output-dir output/habr_10

# 2. NMF с 3 темами на товарах
python topic_modeling.py --dataset products --method nmf --topics 3 --output-dir output/products_3

# 3. Оба метода на пользовательском CSV
python topic_modeling.py --dataset path/to/my_data.csv --method both --topics 7 --output-dir output/custom

# 4. Полный прогон (все комбинации)
python topic_modeling.py --dataset habr --method both --topics 5 --output-dir output/habr_full
python topic_modeling.py --dataset products --method both --topics 5 --output-dir output/products_full
```

## 📊 Выходные файлы

После запуска в `output/` создаются:

```
output/
├── habr/
│   ├── lda_topics.json          # Темы LDA + coherence
│   ├── nmf_topics.json          # Темы NMF
│   ├── lda_coherence_curve.png  # График coherence для LDA
│   └── nmf_coherence_curve.png  # График coherence для NMF
└── products/
    ├── lda_topics.json
    ├── nmf_topics.json
    └── ...
```

### Формат JSON

```json
{
  "coherence": 0.5234,
  "topics": [
    {
      "topic_id": 0,
      "words": ["ноутбук", "процессор", "память", "диск", "видеокарта"],
      "top_words_str": "ноутбук, процессор, память, диск, видеокарта"
    },
    ...
  ]
}
```

## 🌍 Двуязычная поддержка

### Автоопределение языка

Скрипт автоматически определяет язык каждого документа:
- **Русский** → `pymorphy3` (лемматизация, POS-теггинг)
- **Английский** → `nltk` (WordNetLemmatizer, POS-теггинг)

### Обработка русского текста

1. Регулярка `[^а-яА-ЯёЁ\s]` — сохраняет букву "ё"
2. Лемматизация через `pymorphy3.MorphAnalyzer()`
3. Фильтрация по POS: существительные, прилагательные, глаголы
4. Удаление стоп-слов (русский список)

### Обработка английского текста

1. Регулярка `[^a-zA-Z\s]` — только латиница
2. Лемматизация через `nltk.WordNetLemmatizer()`
3. POS-теггинг через `nltk.pos_tag()`
4. Фильтрация по POS: NN (noun), JJ (adjective), VB (verb)
5. Удаление стоп-слов (английский список из NLTK)

### Статистика по языкам

При запуске выводится статистика:

```
📊 Статистика предобработки:
  • Исходных документов: 200
  • Пустых после лемматизации: 0
  • Коротких (< 2 слов): 5
  • Прошло фильтр: 195
  • Языки: русский=0, английский=200
```

## 🏗️ Архитектура

```
┌─────────────────────────────────────────────────────────┐
│  1. Загрузка данных (habr / products / custom CSV)      │
└─────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────┐
│  2. Предобработка:                                      │
│     • Автоопределение языка (langdetect)                │
│     • Лемматизация (pymorphy3 / nltk)                   │
│     • Фильтрация (стоп-слова, POS, длина)               │
└─────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────┐
│  3. Тематическое моделирование:                         │
│     • LDA (gensim) — вероятностная модель               │
│     • NMF (sklearn) — матричная факторизация            │
│     • Coherence c_v — оценка качества                   │
└─────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────┐
│  4. Визуализация и экспорт:                             │
│     • JSON с темами и coherence                         │
│     • PNG графиков coherence                            │
│     • CSV топ-слов                                      │
└─────────────────────────────────────────────────────────┘
```

## 📈 Метрики качества

### Coherence (c_v)

Мера семантической связности темы. Вычисляется через нормализованную точность попарных совпадений топ-слов.

- **Диапазон**: 0.0 — 1.0
- **Интерпретация**: чем выше, тем более осмысленна тема
- **Оптимальное число тем**: максимум на кривой coherence

### Пример вывода

```
============================================================
LDA: 5 тем
============================================================
Coherence: 0.5234
Тема 0: ноутбук, процессор, память, диск, видеокарта
Тема 1: книга, роман, автор, история, литература
Тема 2: экран, дисплей, разрешение, графика, монитор
Тема 3: клавиатура, мышь, наушники, колонки, принтер
Тема 4: роутер, wifi, сеть, интернет, подключение
💾 Сохранено в: output/habr/lda_topics.json
```

## 🔧 Технические детали

### Ленивая инициализация анализаторов

`MorphAnalyzer` и `WordNetLemmatizer` создаются **один раз** при первом вызове:

```python
_morph_analyzer = None
_nltk_lemmatizer = None

def _get_morph():
    global _morph_analyzer
    if _morph_analyzer is None:
        import pymorphy3
        _morph_analyzer = pymorphy3.MorphAnalyzer()
    return _morph_analyzer
```

Это критично для производительности на больших корпусах.

### Порог фильтрации

Документы с **менее чем 2 словами** после лемматизации отбрасываются. Порог можно изменить в `preprocess_documents()`:

```python
if len(lemmas) >= 2:  # Было: >= 3
    docs.append(lemmas)
```

### Обработка пустых документов

Если все документы отфильтрованы, скрипт выводит диагностику:

```
❌ ВСЕ документы отфильтрованы!
💡 Запустите: python data/debug_preprocessing.py
```

## 📂 Структура проекта

```
lab(6)/
├── topic_modeling.py              # Основной скрипт (LDA + NMF)
├── requirements.txt               # Зависимости Python
├── README.md                      # Этот файл
├── REPORT.md                      # Отчёт с интерпретацией тем
├── data/
│   ├── collect_habr_news.py       # Сбор новостей (RU)
│   ├── collect_products.py        # Сбор товаров (EN)
│   ├── collect_ru_products.py     # Сбор товаров (RU, Википедия)
│   ├── debug_preprocessing.py     # Диагностика предобработки
│   ├── habr_news.csv              # Датасет 1 (RU)
│   └── products_descriptions.csv  # Датасет 2 (EN)
└── output/
    ├── habr/                      # Результаты для новостей
    │   ├── lda_topics.json
    │   └── nmf_topics.json
    └── products/                  # Результаты для товаров
        ├── lda_topics.json
        └── nmf_topics.json
```

## 🐛 Диагностика

### Проблема: 0 документов после фильтрации

**Симптом**: `Документов после фильтрации: 0`

**Причины**:
1. Тексты на английском, но используется только русский лемматизатор
2. Все слова попали в стоп-слова
3. Регулярка удаляет весь текст

**Решение**:
```bash
# Запустите диагностику
cd data
python debug_preprocessing.py
```

### Проблема: NLTK не скачан

**Симптом**: `Resource punkt not found`

**Решение**:
```bash
python -c "import nltk; nltk.download('punkt'); nltk.download('wordnet'); nltk.download('stopwords'); nltk.download('averaged_perceptron_tagger'); nltk.download('omw-1.4')"
```

### Проблема: Низкий coherence

**Симптом**: `Coherence: 0.2` (очень низкий)

**Причины**:
1. Мало документов (< 100)
2. Слишком много тем для малого корпуса
3. Документы слишком короткие

**Решение**:
- Уменьшите число тем: `--topics 3`
- Соберите больше данных
- Проверьте качество предобработки

## 📊 Примеры результатов

### LDA на новостях Habr (русский)

```
Тема 0: программирование, разработка, код, python, javascript
Тема 1: искусственный, интеллект, машинное, обучение, нейросеть
Тема 2: веб, сайт, фронтенд, backend, api
Тема 3: linux, ubuntu, сервер, администрирование, docker
Тема 4: мобильный, android, ios, приложение, смартфон
```

**Coherence**: 0.48 — хорошее разделение тем

### NMF на описаниях книг (английский)

```
Topic 0: novel, story, character, plot, fiction
Topic 1: history, war, world, century, battle
Topic 2: science, research, theory, study, data
Topic 3: business, company, market, strategy, management
Topic 4: art, design, color, style, painting
```

**Coherence**: 0.52 — отличное разделение тем

## 🎓 Теоретическое обоснование

### LDA (Latent Dirichlet Allocation)

Вероятностная модель, предполагающая, что каждый документ — смесь тем, а каждая тема — распределение слов.

**Плюсы**:
- Интерпретируемые темы
- Работает на разреженных данных
- Хорошо масштабируется

**Минусы**:
- Требует много данных для обучения
- Чувствителен к предобработке

### NMF (Non-negative Matrix Factorization)

Матричная факторизация: разложение терм-документной матрицы на две неотрицательные матрицы (W и H).

**Плюсы**:
- Быстрее LDA
- Лучше работает на коротких текстах
- Детерминированный результат

**Минусы**:
- Требует разреженной матрицы (TF-IDF)
- Менее вероятностная интерпретация
