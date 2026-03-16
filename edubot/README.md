# 🎓 EduBot — Multilingual Educational Chatbot

A full-featured, language-agnostic educational chatbot built with Flask. Supports multilingual chat, voice interaction, group study rooms with real-time translation, and intelligent study material discovery.

---

## 🚀 Features

| Module | Description |
|--------|-------------|
| 🔐 Auth | Login / Signup with language preference and role (student/teacher) |
| 💬 Chat | AI-powered chat with text, voice, image, and file input |
| 🧠 Memory | Conversation history stored in SQLite, sent as context to AI |
| 🌐 Translation | Auto-translate user input → English for AI → back to user language |
| 🎤 Voice | Speech-to-Text input + Text-to-Speech output (Web Speech API) |
| 📚 Materials | Find PDFs, videos, links for any study topic |
| 👥 Groups | Real-time group chat with per-user language translation (SocketIO) |
| 🗄️ Database | SQLite via SQLAlchemy (easily swap to PostgreSQL/MySQL) |

---

## 📁 Project Structure

```
edubot/
├── app.py                  # Flask app factory + SocketIO init
├── models.py               # SQLAlchemy models + seed data
├── translation.py          # Translation layer (deep-translator)
├── ai_service.py           # Anthropic Claude API integration
├── requirements.txt
├── routes/
│   ├── auth.py             # Login, signup, logout, language update
│   ├── chat.py             # Individual chat with AI + file handling
│   ├── group.py            # Group creation, join, SocketIO events
│   └── materials.py        # Study material search + upload
├── templates/
│   ├── login.html          # Login + Signup (tabbed)
│   ├── chat.html           # Main chat interface
│   ├── groups.html         # Group discovery + real-time group chat
│   └── group_chat.html     # Redirect shim
└── static/
    └── uploads/            # Uploaded files stored here
```

---

## ⚙️ Setup Instructions

### 1. Install Dependencies

```bash
cd edubot
pip install -r requirements.txt
```

### 2. Set Environment Variables

```bash
export SECRET_KEY="your-secret-key-here"
export ANTHROPIC_API_KEY="sk-ant-..."   # Optional — fallback responses work without it
```

### 3. Run the App

```bash
python app.py
```

Open: http://localhost:5000

---

## 🌐 Supported Languages

English, Tamil, Hindi, Spanish, French, German, Chinese, Arabic, Japanese, Korean, Portuguese, Telugu, Malayalam, Kannada, Bengali, Marathi, Gujarati, Urdu, Russian, Turkish, and more.

---

## 🗄️ Database

Default: SQLite (`instance/edubot.db`)

To use PostgreSQL:
```python
# In app.py, change:
app.config['SQLALCHEMY_DATABASE_URI'] = 'postgresql://user:pass@localhost/edubot'
```

Install: `pip install psycopg2-binary`

---

## 🎓 Study Material Keywords

The bot detects these keywords to trigger material search:
`notes`, `materials`, `resources`, `find`, `give me`, `show me`, `tutorial`, `course`, `lesson`

**Example:** "Give notes for Data Science" → AI response + links/PDFs

---

## 👥 Group Chat Translation Flow

```
Teacher (English) → "Let's study photosynthesis"
    ↓
SocketIO broadcasts to all members
    ↓
Student (Tamil) sees: "ஒளிச்சேர்க்கையை படிப்போம்"
Student (Hindi) sees: "आइए प्रकाश संश्लेषण का अध्ययन करें"
```

---

## 🔌 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/login` | Login |
| POST | `/signup` | Register |
| GET | `/chat` | Chat UI |
| POST | `/api/chat` | Send message |
| GET | `/api/conversations` | List conversations |
| DELETE | `/api/conversations/<id>/messages` | Clear chat |
| GET | `/api/materials/search?q=` | Search materials |
| POST | `/api/groups` | Create group |
| POST | `/api/groups/<id>/join` | Join group |
| POST | `/api/update-language` | Change language |
| SocketIO | `group_message` | Send group message |
| SocketIO | `new_group_message` | Receive translated message |
