"""
Лабораторна робота №3
Тема: Реалізація асинхронного перекладу тексту в Python
       з використанням модуля googletrans

Програма:
    1) читає текст з файлу,
    2) розбиває його на речення,
    3) визначає мову оригіналу,
    4) перекладає текст спочатку послідовно (синхронний режим),
       потім паралельно (асинхронний режим),
    5) виводить результати та порівнює час виконання.

Модуль googletrans 4.0.2 використовує asyncio: методи translate() і
detect() — корутини, тому навіть «синхронна» версія викликається через
asyncio (просто послідовно — await по одному в циклі), а «асинхронна»
запускає всі корутини одночасно через asyncio.gather().
"""

import asyncio
import re
import time
from pathlib import Path

from googletrans import Translator, LANGUAGES, LANGCODES


# ---------- Допоміжна функція: код мови <-> назва ----------

def CodeLang(lang: str) -> str:
    """
    Якщо передано назву мови ('English', 'english') — повертає її код ('en').
    Якщо передано код ('en', 'EN') — повертає назву ('english').
    Якщо мова невідома — повертає рядок з повідомленням про помилку.
    """
    if not isinstance(lang, str) or not lang.strip():
        return "Помилка: параметр lang має бути непорожнім рядком"

    key = lang.strip().lower()

    # LANGUAGES:  {'en': 'english', 'uk': 'ukrainian', ...}
    # LANGCODES:  {'english': 'en', 'ukrainian': 'uk', ...}
    if key in LANGUAGES:           # передали код -> повертаємо назву
        return LANGUAGES[key]
    if key in LANGCODES:           # передали назву -> повертаємо код
        return LANGCODES[key]

    return f"Помилка: мова '{lang}' не знайдена"


def _to_code(lang: str) -> str:
    """
    Внутрішній помічник: завжди приводить ввід до коду мови.
    Якщо вже код — повертає його; якщо назва — конвертує через CodeLang.
    """
    key = lang.strip().lower()
    if key in LANGUAGES:
        return key                  # це вже код
    if key in LANGCODES:
        return LANGCODES[key]       # це назва -> код
    raise ValueError(f"Невідома мова: '{lang}'")


# ---------- Основні функції з завдання ----------

async def TransLate(text: str, lang: str) -> str:
    """
    Асинхронний переклад тексту 'text' на мову 'lang'.
    Параметр 'lang' може бути або кодом ('en', 'EN'), або назвою ('English').
    Повертає перекладений текст або повідомлення про помилку.
    """
    try:
        target_code = _to_code(lang)
    except ValueError as e:
        return f"Помилка: {e}"

    try:
        async with Translator() as translator:
            result = await translator.translate(text, dest=target_code)
            return result.text
    except Exception as e:
        return f"Помилка перекладу: {e}"


async def LangDetect(txt: str) -> tuple[str, float | None]:
    """
    Розпізнає мову тексту. Повертає кортеж (код_мови, confidence).
    У googletrans 4.0.2 confidence іноді None — обробляємо це.
    """
    async with Translator() as translator:
        detection = await translator.detect(txt)
        # detection.lang і detection.confidence можуть бути списками,
        # якщо на вхід пішов список рядків. Тут вхід — рядок,
        # тож очікуємо скаляри.
        return detection.lang, detection.confidence


# ---------- Робота з файлом і реченнями ----------

def read_text_file(path: str) -> str:
    """Читає текстовий файл у UTF-8. Кидає виняток у випадку проблем."""
    return Path(path).read_text(encoding="utf-8").strip()


def split_into_sentences(text: str) -> list[str]:
    """
    Розбиває текст на речення за знаками '.', '!', '?'.
    Зберігає знак пунктуації в кінці речення. Достатньо для лабораторної.
    """
    # розбиваємо, зберігаючи розділювач
    parts = re.split(r'(?<=[.!?])\s+', text)
    # відкидаємо порожні рядки
    return [s.strip() for s in parts if s.strip()]


# ---------- Синхронний (послідовний) режим ----------

async def run_sequential(sentences: list[str], target_lang: str
                         ) -> tuple[str, float, list[str]]:
    """
    Послідовно: визначає мову всього тексту, потім по черзі перекладає
    кожне речення. Імітує синхронний підхід — кожне речення чекає
    завершення попереднього.
    """
    full_text = " ".join(sentences)

    async with Translator() as translator:
        # 1) визначення мови
        detection = await translator.detect(full_text)
        src_lang = detection.lang

        # 2) переклад речень — ПО ОДНОМУ, з await у циклі
        translations = []
        for sentence in sentences:
            result = await translator.translate(sentence, dest=target_lang)
            translations.append(result.text)

    return src_lang, detection.confidence, translations


# ---------- Асинхронний (паралельний) режим ----------

async def run_concurrent(sentences: list[str], target_lang: str
                         ) -> tuple[str, float, list[str]]:
    """
    Паралельно: визначення мови І переклад усіх речень запускаються
    одночасно через asyncio.gather. Поки одна мережева відповідь чекає,
    інші вже летять. Це і є виграш у часі.
    """
    full_text = " ".join(sentences)

    async with Translator() as translator:
        # створюємо список корутин: 1 на детекцію + N на переклад
        detect_task = translator.detect(full_text)
        translate_tasks = [
            translator.translate(s, dest=target_lang) for s in sentences
        ]

        # gather запускає ВСЕ одночасно і чекає завершення всіх
        results = await asyncio.gather(detect_task, *translate_tasks)

    detection = results[0]
    translations = [r.text for r in results[1:]]
    return detection.lang, detection.confidence, translations


# ---------- main ----------

async def main():
    INPUT_FILE = "Steve_Jobs.txt"
    TARGET_LANG = "en"               # мова перекладу за варіантом

    # 1) Читання файлу
    print("=" * 70)
    try:
        text = read_text_file(INPUT_FILE)
        print(f"Файл:                {INPUT_FILE}")
    except FileNotFoundError:
        print(f"Помилка: файл '{INPUT_FILE}' не знайдено")
        return
    except Exception as e:
        print(f"Помилка читання файлу: {e}")
        return

    # 2) Розбиття на речення
    sentences = split_into_sentences(text)

    # 3) Базова статистика
    print(f"К-сть символів:      {len(text)}")
    print(f"К-сть речень:        {len(sentences)}")
    print("=" * 70)

    # 4) Визначення мови оригіналу (окремо, для виводу)
    lang_code, confidence = await LangDetect(text)
    lang_name = CodeLang(lang_code)
    conf_str = f"{confidence:.2f}" if confidence is not None else "N/A"
    print(f"Мова оригіналу:      {lang_name} (код: {lang_code}, "
          f"confidence: {conf_str})")
    print()
    print("Оригінальний текст:")
    print("-" * 70)
    print(text)
    print("-" * 70)

    # 5) Інформація про цільову мову
    target_name = CodeLang(TARGET_LANG)
    print(f"\nМова перекладу:      {target_name} (код: {TARGET_LANG})")
    print("=" * 70)

    # 6) СИНХРОННИЙ режим (послідовний)
    print("\n[СИНХРОННИЙ РЕЖИМ — послідовно]")
    t0 = time.perf_counter()
    src_seq, conf_seq, translations_seq = await run_sequential(
        sentences, TARGET_LANG
    )
    sync_time = time.perf_counter() - t0

    print("Переклад:")
    print("-" * 70)
    print(" ".join(translations_seq))
    print("-" * 70)
    print(f"Час виконання:       {sync_time:.3f} с")

    # 7) АСИНХРОННИЙ режим (паралельний)
    print("\n[АСИНХРОННИЙ РЕЖИМ — паралельно через asyncio.gather]")
    t0 = time.perf_counter()
    src_async, conf_async, translations_async = await run_concurrent(
        sentences, TARGET_LANG
    )
    async_time = time.perf_counter() - t0

    print("Переклад:")
    print("-" * 70)
    print(" ".join(translations_async))
    print("-" * 70)
    print(f"Час виконання:       {async_time:.3f} с")

    # 8) Підсумок
    print("\n" + "=" * 70)
    print("ПІДСУМОК")
    print("=" * 70)
    print(f"Синхронний час:      {sync_time:.3f} с")
    print(f"Асинхронний час:     {async_time:.3f} с")
    if async_time > 0:
        speedup = sync_time / async_time
        print(f"Прискорення:         x{speedup:.2f}")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
