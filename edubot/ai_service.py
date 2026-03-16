"""
AI Service - Uses local Ollama (gemma3:1b) for intelligent real-time responses.
Supports streaming tokens via SocketIO for live typing effect.
"""
import json
import requests
from models import StudyMaterial

OLLAMA_URL = "http://localhost:11434/api/chat"
OLLAMA_MODEL = "gemma3:1b"

SYSTEM_PROMPT = """You are EduBot, an intelligent multi-lingual educational assistant. You help students with:
1. Answering academic questions across all subjects
2. Explaining concepts clearly with examples
3. Providing study guidance and tips
4. Helping with assignments and projects
5. Recommending study strategies

You are proficient in multiple languages, especially English and Tamil. 
Always respond in the same language as the user's message unless asked otherwise.
Be encouraging, patient, and thorough. When explaining complex topics, break them down step by step.
Always maintain a supportive and educational tone. Keep responses concise but complete."""


def get_ai_response(user_message, conversation_history=None, language='en'):
    """Get a complete AI response (non-streaming) from Ollama."""
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    if conversation_history:
        for msg in conversation_history[-10:]:
            role = msg.get('role', 'user')
            if role in ('user', 'assistant'):
                messages.append({"role": role, "content": msg['content']})

    messages.append({"role": "user", "content": user_message})

    try:
        response = requests.post(
            OLLAMA_URL,
            json={"model": OLLAMA_MODEL, "messages": messages, "stream": False},
            timeout=120
        )
        if response.status_code == 200:
            data = response.json()
            return data.get("message", {}).get("content", "").strip()
        else:
            print(f"Ollama error {response.status_code}: {response.text}")
            return generate_fallback_response(user_message)
    except requests.exceptions.ConnectionError:
        print("Ollama not running — falling back to static response.")
        return generate_fallback_response(user_message)
    except Exception as e:
        print(f"AI error: {e}")
        return generate_fallback_response(user_message)


def stream_ai_response(user_message, conversation_history=None, sid=None, socketio=None):
    """
    Stream Ollama tokens in real-time via SocketIO.
    Emits 'bot_token' events for each chunk and 'bot_done' when complete.
    Returns the full assembled response string.
    """
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    if conversation_history:
        for msg in conversation_history[-10:]:
            role = msg.get('role', 'user')
            if role in ('user', 'assistant'):
                messages.append({"role": role, "content": msg['content']})

    messages.append({"role": "user", "content": user_message})

    full_response = ""

    try:
        with requests.post(
            OLLAMA_URL,
            json={"model": OLLAMA_MODEL, "messages": messages, "stream": True},
            stream=True,
            timeout=120
        ) as resp:
            if resp.status_code != 200:
                fallback = generate_fallback_response(user_message)
                if socketio and sid:
                    socketio.emit('bot_token', {'token': fallback}, to=sid)
                    socketio.emit('bot_done', {}, to=sid)
                return fallback

            for line in resp.iter_lines():
                if not line:
                    continue
                try:
                    chunk = json.loads(line.decode('utf-8'))
                    token = chunk.get("message", {}).get("content", "")
                    if token:
                        full_response += token
                        if socketio and sid:
                            socketio.emit('bot_token', {'token': token}, to=sid)
                    if chunk.get("done"):
                        break
                except json.JSONDecodeError:
                    continue

        if socketio and sid:
            socketio.emit('bot_done', {}, to=sid)

    except requests.exceptions.ConnectionError:
        fallback = generate_fallback_response(user_message)
        full_response = fallback
        if socketio and sid:
            socketio.emit('bot_token', {'token': fallback}, to=sid)
            socketio.emit('bot_done', {}, to=sid)
    except Exception as e:
        print(f"Streaming error: {e}")
        fallback = generate_fallback_response(user_message)
        full_response = fallback
        if socketio and sid:
            socketio.emit('bot_token', {'token': fallback}, to=sid)
            socketio.emit('bot_done', {}, to=sid)

    return full_response


def generate_fallback_response(user_message):
    """Static fallback when Ollama is unavailable."""
    msg = user_message.lower()

    if any(w in msg for w in ['hello', 'hi', 'hey']):
        return "Hello! 👋 I'm EduBot, your educational assistant. I can help you with:\n• Answering subject questions\n• Finding study materials\n• Explaining concepts\n• Assignment guidance\n\nWhat would you like to learn today?"

    if any(w in msg for w in ['what is', "what's", 'explain', 'define']):
        return "Great question! I'd be happy to explain that concept. Could you tell me which subject this is for? (e.g., Mathematics, Science, Computer Science) This helps me tailor the explanation to your level."

    if any(w in msg for w in ['help', 'how to', 'how do']):
        return "I'm here to help! 📚 Please share more details about what you're working on and I'll guide you step by step."

    if any(w in msg for w in ['exam', 'test', 'study tip']):
        return "Here are some effective study tips:\n\n1. **Spaced Repetition** - Review over multiple days\n2. **Active Recall** - Test yourself without notes\n3. **Mind Maps** - Visualise concept connections\n4. **Practice Problems** - Apply what you've learnt\n5. **Sleep Well** - Memory consolidates during sleep\n\nWould you like tips for a specific subject?"

    return "I'm EduBot, your educational assistant! 🎓 I'm here to help you learn and understand any subject. Could you elaborate on your question or tell me which subject you need help with?"


def find_study_materials(query):
    """Search database for relevant study materials."""
    query_lower = query.lower()
    keywords = (
        query_lower
        .replace('give me', '')
        .replace('notes for', '')
        .replace('materials for', '')
        .strip()
        .split()
    )

    materials = []
    for keyword in keywords:
        if len(keyword) > 2:
            results = StudyMaterial.query.filter(
                StudyMaterial.topic.ilike(f'%{keyword}%') |
                StudyMaterial.title.ilike(f'%{keyword}%') |
                StudyMaterial.subject.ilike(f'%{keyword}%')
            ).limit(5).all()
            materials.extend(results)

    seen, unique = set(), []
    for m in materials:
        if m.id not in seen:
            seen.add(m.id)
            unique.append(m)

    return [m.to_dict() for m in unique[:6]]


def analyze_image(image_path):
    """Extract text from uploaded image using OCR."""
    try:
        from PIL import Image
        import pytesseract
        img = Image.open(image_path)
        text = pytesseract.image_to_string(img)
        if text and text.strip():
            return f"[Extracted text from image]:\n{text.strip()}\n\nPlease analyze this text or answer my questions about it."
        else:
            return "[Image uploaded] No readable text found in the image. Please describe what you see or ask a question about it!"
    except Exception as e:
        print(f"OCR Error: {e}")
        return "[Image uploaded] I can see you've shared an image. Please describe what you see or type out any text/equations from the image, and I'll help explain or solve it!"


def extract_text_from_file(file_path):
    """Extract text content from uploaded files."""
    try:
        if file_path.endswith('.txt'):
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()
        elif file_path.endswith('.pdf'):
            try:
                import PyPDF2
                with open(file_path, 'rb') as f:
                    reader = PyPDF2.PdfReader(f)
                    return ''.join(page.extract_text() for page in reader.pages)
            except Exception:
                return "PDF uploaded. Please describe what you'd like help with from this document."
    except Exception:
        return None
