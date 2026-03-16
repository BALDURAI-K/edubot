from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required, current_user
from flask_socketio import emit
from extensions import db, socketio
from models import Conversation, Message
from translation import translate_to_english, translate_from_english, translate_text, get_language_name
from ai_service import get_ai_response, stream_ai_response, find_study_materials, extract_text_from_file, analyze_image
import os
import uuid

chat_bp = Blueprint('chat', __name__)

@chat_bp.route('/chat')
@login_required
def chat_page():
    conversations = Conversation.query.filter_by(user_id=current_user.id)\
        .order_by(Conversation.updated_at.desc()).limit(20).all()
    return render_template('chat.html', conversations=conversations, user=current_user)

@chat_bp.route('/api/conversations', methods=['GET'])
@login_required
def get_conversations():
    convs = Conversation.query.filter_by(user_id=current_user.id)\
        .order_by(Conversation.updated_at.desc()).limit(20).all()
    return jsonify([{'id': c.id, 'title': c.title, 'updated_at': c.updated_at.isoformat()} for c in convs])

@chat_bp.route('/api/conversations', methods=['POST'])
@login_required
def new_conversation():
    conv = Conversation(user_id=current_user.id, title='New Conversation')
    db.session.add(conv)
    db.session.commit()
    return jsonify({'id': conv.id, 'title': conv.title})

@chat_bp.route('/api/conversations/<int:conv_id>/messages', methods=['GET'])
@login_required
def get_messages(conv_id):
    conv = Conversation.query.filter_by(id=conv_id, user_id=current_user.id).first_or_404()
    messages = Message.query.filter_by(conversation_id=conv_id).order_by(Message.timestamp).all()
    return jsonify([m.to_dict() for m in messages])

@chat_bp.route('/api/conversations/<int:conv_id>/messages', methods=['DELETE'])
@login_required
def clear_conversation(conv_id):
    conv = Conversation.query.filter_by(id=conv_id, user_id=current_user.id).first_or_404()
    Message.query.filter_by(conversation_id=conv_id).delete()
    db.session.commit()
    return jsonify({'success': True})

@chat_bp.route('/api/translate', methods=['POST'])
@login_required
def translate_message():
    data = request.get_json()
    message_id = data.get('message_id')
    target_lang = data.get('target_lang', current_user.language)
    
    msg = Message.query.filter_by(id=message_id).first_or_404()
    # If original_content exists (e.g. from English processing), use it as base
    source_text = msg.original_content if msg.original_content else msg.content
    
    translated_text = translate_text(source_text, 'en' if msg.original_content else msg.language, target_lang)
    
    return jsonify({
        'success': True,
        'translated_text': translated_text
    })

@chat_bp.route('/api/chat', methods=['POST'])
@login_required
def send_message():
    user_lang = current_user.language
    
    # Handle file upload
    file_path = None
    file_content = None
    message_type = 'text'
    
    if request.files.get('file'):
        file = request.files['file']
        filename = f"{uuid.uuid4()}_{file.filename}"
        save_path = os.path.join('static', 'uploads', filename)
        file.save(save_path)
        file_path = save_path
        message_type = 'image' if file.content_type.startswith('image/') else 'file'
        
        if message_type == 'image':
            file_content = analyze_image(save_path)
        else:
            file_content = extract_text_from_file(save_path)
    
    user_message = request.form.get('message', '') if request.files else request.json.get('message', '')
    conv_id = request.form.get('conv_id') if request.files else request.json.get('conv_id')
    input_type = request.form.get('type', 'text') if request.files else request.json.get('type', 'text')
    
    if input_type == 'voice':
        message_type = 'voice'
    
    if not user_message and not file_path:
        return jsonify({'error': 'No message provided'}), 400
    
    # Get or create conversation
    if conv_id:
        conv = Conversation.query.filter_by(id=conv_id, user_id=current_user.id).first()
    else:
        conv = None
    
    if not conv:
        title = user_message[:50] + '...' if len(user_message) > 50 else user_message
        conv = Conversation(user_id=current_user.id, title=title or 'File Upload')
        db.session.add(conv)
        db.session.flush()
    
    # Save user message (original language)
    user_msg = Message(
        conversation_id=conv.id,
        user_id=current_user.id,
        role='user',
        content=user_message,
        original_content=user_message,
        language=user_lang,
        message_type=message_type,
        file_path=file_path
    )
    db.session.add(user_msg)
    
    # Translation Layer: Translate to English for AI processing
    if user_lang != 'en' and user_message:
        english_message = translate_to_english(user_message, user_lang)
    else:
        english_message = user_message
    
    # Combine with file content
    if file_content:
        english_message = f"{english_message}\n\n[File content: {file_content}]" if english_message else file_content
    
    # Build conversation history for context memory
    # Build conversation history for context memory
    history_msgs = Message.query.filter_by(conversation_id=conv.id)\
        .order_by(Message.timestamp).all()
    
    # Update conversation title if first message
    if len(history_msgs) <= 1:
        conv.title = user_message[:60] + ('...' if len(user_message) > 60 else '')
    
    from datetime import datetime
    conv.updated_at = datetime.utcnow()
    db.session.commit()
    
    return jsonify({
        'success': True,
        'conv_id': conv.id,
        'conv_title': conv.title,
        'user_message': user_msg.to_dict(),
        'file_content': file_content,
        'language': user_lang,
        'language_name': get_language_name(user_lang)
    })


# ─── Real-time SocketIO streaming chat ────────────────────────────────────────

@socketio.on('chat_message')
def handle_chat_message(data):
    """Receive a message, stream Ollama tokens back token-by-token."""
    if not hasattr(current_user, 'id'):
        emit('bot_error', {'error': 'Not authenticated'})
        return

    from flask_socketio import rooms
    sid = request.sid  # client's socket id

    user_message = data.get('message', '').strip()
    conv_id = data.get('conv_id')
    user_lang = current_user.language
    input_type = data.get('type', 'text')

    if not user_message:
        emit('bot_error', {'error': 'Empty message'})
        return

    # --- Persist (or create) conversation ---
    if conv_id:
        conv = Conversation.query.filter_by(id=conv_id, user_id=current_user.id).first()
    else:
        conv = None

    if not conv:
        title = user_message[:50] + ('...' if len(user_message) > 50 else '')
        conv = Conversation(user_id=current_user.id, title=title)
        db.session.add(conv)
        db.session.flush()

    # --- Translate user input to English for AI ---
    english_message = translate_to_english(user_message, user_lang) if user_lang != 'en' else user_message

    # --- Build history for context ---
    history_msgs = Message.query.filter_by(conversation_id=conv.id).order_by(Message.timestamp).all()
    history = []
    for m in history_msgs[-10:]:
        content = m.content
        if m.role == 'user' and m.language and m.language != 'en':
            content = translate_to_english(content, m.language)
        history.append({'role': m.role, 'content': content})

    # --- Save user message ---
    user_msg = Message(
        conversation_id=conv.id,
        user_id=current_user.id,
        role='user',
        content=user_message,
        original_content=user_message,
        language=user_lang,
        message_type=input_type
    )
    db.session.add(user_msg)
    db.session.commit()

    # Inform client that we saved their message
    emit('user_message_saved', {
        'conv_id': conv.id,
        'conv_title': conv.title,
        'message': user_msg.to_dict()
    })

    # --- Stream AI response in background thread ---
    app_obj = __import__('flask').current_app._get_current_object()
    def _stream():
        with app_obj.app_context():
            # stream_ai_response emits bot_token + bot_done directly
            ai_text = stream_ai_response(
                english_message,
                conversation_history=history,
                sid=sid,
                socketio=socketio
            )
    
            # Translate back if needed
            final_text = translate_from_english(ai_text, user_lang) if user_lang != 'en' else ai_text
    
            # Persist AI message
            ai_msg = Message(
                conversation_id=conv.id,
                role='assistant',
                content=final_text,
                original_content=ai_text,
                language=user_lang,
                message_type='text'
            )
            db.session.add(ai_msg)
    
            # Study materials
            material_keywords = ['notes', 'materials', 'resources', 'find', 'give me', 'show me']
            materials = []
            if any(kw in user_message.lower() for kw in material_keywords):
                materials = find_study_materials(english_message)
    
            from datetime import datetime
            conv.updated_at = datetime.utcnow()
            db.session.commit()
    
            # Send final metadata to client
            socketio.emit('bot_message_saved', {
                'conv_id': conv.id,
                'message': ai_msg.to_dict(),
                'materials': materials
            }, to=sid)

    socketio.start_background_task(_stream)


@socketio.on('chat_message_from_file')
def handle_chat_message_from_file(data):
    """Receive a ping that a file was uploaded via REST, and stream the AI response."""
    if not hasattr(current_user, 'id'):
        emit('bot_error', {'error': 'Not authenticated'})
        return

    sid = request.sid
    conv_id = data.get('conv_id')
    user_message = data.get('user_message', '').strip()
    file_content = data.get('file_content', '')
    user_lang = current_user.language

    conv = Conversation.query.filter_by(id=conv_id, user_id=current_user.id).first()
    if not conv:
        emit('bot_error', {'error': 'Conversation not found'})
        return

    # Translate user input to English
    english_message = translate_to_english(user_message, user_lang) if user_lang != 'en' and user_message else user_message
    
    # Combine with file content
    if file_content:
        english_message = f"{english_message}\n\n[File content: {file_content}]" if english_message else file_content

    # Build history
    history_msgs = Message.query.filter_by(conversation_id=conv.id).order_by(Message.timestamp).all()
    history = []
    # We skip the very last message in history because it's the user message that was just saved via REST
    for m in history_msgs[-11:-1]:
        content = m.content
        if m.role == 'user' and m.language and m.language != 'en':
            content = translate_to_english(content, m.language)
        history.append({'role': m.role, 'content': content})

    app_obj = __import__('flask').current_app._get_current_object()
    def _stream():
        with app_obj.app_context():
            ai_text = stream_ai_response(
                english_message,
                conversation_history=history,
                sid=sid,
                socketio=socketio
            )
    
            final_text = translate_from_english(ai_text, user_lang) if user_lang != 'en' else ai_text
    
            ai_msg = Message(
                conversation_id=conv.id,
                role='assistant',
                content=final_text,
                original_content=ai_text,
                language=user_lang,
                message_type='text'
            )
            db.session.add(ai_msg)
    
            material_keywords = ['notes', 'materials', 'resources', 'find', 'give me', 'show me']
            materials = []
            if any(kw in english_message.lower() for kw in material_keywords):
                materials = find_study_materials(english_message)
    
            from datetime import datetime
            conv.updated_at = datetime.utcnow()
            db.session.commit()
    
            socketio.emit('bot_message_saved', {
                'conv_id': conv.id,
                'message': ai_msg.to_dict(),
                'materials': materials
            }, to=sid)

    socketio.start_background_task(_stream)

