"""
Translation Layer
Translates user input to English for processing, then back to user's language.
Uses deep-translator as primary, fallback to simple mapping.
"""

LANGUAGE_NAMES = {
    'en': 'English', 'ta': 'Tamil', 'hi': 'Hindi', 'es': 'Spanish',
    'fr': 'French', 'de': 'German', 'zh': 'Chinese', 'ar': 'Arabic',
    'ja': 'Japanese', 'ko': 'Korean', 'pt': 'Portuguese', 'ru': 'Russian',
    'it': 'Italian', 'nl': 'Dutch', 'tr': 'Turkish', 'vi': 'Vietnamese',
    'th': 'Thai', 'id': 'Indonesian', 'ms': 'Malay', 'bn': 'Bengali',
    'te': 'Telugu', 'ml': 'Malayalam', 'kn': 'Kannada', 'mr': 'Marathi',
    'gu': 'Gujarati', 'pa': 'Punjabi', 'ur': 'Urdu'
}

def translate_text(text, source_lang, target_lang):
    """Translate text from source to target language."""
    if source_lang == target_lang or not text.strip():
        return text

    try:
        from deep_translator import GoogleTranslator
        translator = GoogleTranslator(source=source_lang, target=target_lang)
        result = translator.translate(text)
        return result if result else text
    except Exception as e:
        print(f"Translation error: {e}")
        # Return original text if translation fails
        return text

def translate_to_english(text, source_lang):
    """Translate any language text to English for AI processing."""
    if source_lang == 'en':
        return text
    return translate_text(text, source_lang, 'en')

def translate_from_english(text, target_lang):
    """Translate English AI response to target language."""
    if target_lang == 'en':
        return text
    return translate_text(text, 'en', target_lang)

def get_language_name(code):
    return LANGUAGE_NAMES.get(code, code.upper())

def detect_language(text):
    """Detect language of input text."""
    try:
        from langdetect import detect
        return detect(text)
    except:
        return 'en'
