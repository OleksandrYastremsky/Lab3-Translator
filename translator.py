import asyncio
import re
import time
from pathlib import Path

from googletrans import Translator, LANGUAGES, LANGCODES

def CodeLang(lang: str) -> str:
    if not isinstance(lang, str) or not lang.strip():
        return "Помилка: параметр lang має бути непорожнім рядком"

    key = lang.strip().lower()
    if key in LANGUAGES:        
        return LANGUAGES[key]
    if key in LANGCODES:          
        return LANGCODES[key]

    return f"Помилка: мова '{lang}' не знайдена"

def _to_code(lang: str) -> str:
    key = lang.strip().lower()
    if key in LANGUAGES:
        return key  
    if key in LANGCODES:
        return LANGCODES[key]
    raise ValueError(f"Невідома мова: '{lang}'")

async def TransLate(text: str, lang: str) -> str:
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
    async with Translator() as translator:
        detection = await translator.detect(txt)
        return detection.lang, detection.confidence

def read_text_file(path: str) -> str:
    return Path(path).read_text(encoding="utf-8").strip()


def split_into_sentences(text: str) -> list[str]:
    parts = re.split(r'(?<=[.!?])\s+', text)
    return [s.strip() for s in parts if s.strip()]

async def run_sequential(sentences: list[str], target_lang: str
                         ) -> tuple[str, float, list[str]]:
    full_text = " ".join(sentences)

    async with Translator() as translator:
        detection = await translator.detect(full_text)
        src_lang = detection.lang
        translations = []
        for sentence in sentences:
            result = await translator.translate(sentence, dest=target_lang)
            translations.append(result.text)

    return src_lang, detection.confidence, translations

async def run_concurrent(sentences: list[str], target_lang: str
                         ) -> tuple[str, float, list[str]]:
    full_text = " ".join(sentences)

    async with Translator() as translator:
        detect_task = translator.detect(full_text)
        translate_tasks = [
            translator.translate(s, dest=target_lang) for s in sentences
        ]
        results = await asyncio.gather(detect_task, *translate_tasks)

    detection = results[0]
    translations = [r.text for r in results[1:]]
    return detection.lang, detection.confidence, translations

async def main():
    INPUT_FILE = "Steve_Jobs.txt"
    TARGET_LANG = "en"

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

    sentences = split_into_sentences(text)

    print(f"К-сть символів:      {len(text)}")
    print(f"К-сть речень:        {len(sentences)}")
    print("=" * 70)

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

    target_name = CodeLang(TARGET_LANG)
    print(f"\nМова перекладу:      {target_name} (код: {TARGET_LANG})")
    print("=" * 70)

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
