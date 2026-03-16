from flask import Blueprint, render_template, request, jsonify
from flask_login import login_required, current_user
from flask_socketio import emit, join_room, leave_room
from extensions import db, socketio
from models import Group, GroupMember, Message, User
from translation import translate_text, get_language_name

group_bp = Blueprint('group', __name__)

@group_bp.route('/groups')
@login_required
def groups_page():
    my_groups = db.session.query(Group).join(GroupMember)\
        .filter(GroupMember.user_id == current_user.id).all()
    all_groups = Group.query.all()
    return render_template('groups.html', my_groups=my_groups, all_groups=all_groups, user=current_user)

@group_bp.route('/groups/<int:group_id>')
@login_required
def group_chat(group_id):
    group = Group.query.get_or_404(group_id)
    member = GroupMember.query.filter_by(group_id=group_id, user_id=current_user.id).first()
    if not member:
        return jsonify({'error': 'Not a member'}), 403
    
    messages = Message.query.filter_by(group_id=group_id)\
        .order_by(Message.timestamp).limit(50).all()
    members = db.session.query(User).join(GroupMember)\
        .filter(GroupMember.group_id == group_id).all()
    
    return render_template('group_chat.html', group=group, messages=messages,
                          members=members, user=current_user)

@group_bp.route('/api/groups', methods=['POST'])
@login_required
def create_group():
    data = request.get_json()
    name = data.get('name', '').strip()
    description = data.get('description', '')
    
    if not name:
        return jsonify({'error': 'Group name required'}), 400
    
    group = Group(name=name, description=description, created_by=current_user.id)
    db.session.add(group)
    db.session.flush()
    
    member = GroupMember(group_id=group.id, user_id=current_user.id)
    db.session.add(member)
    db.session.commit()
    
    return jsonify({'success': True, 'group_id': group.id, 'name': group.name})

@group_bp.route('/api/groups/<int:group_id>/join', methods=['POST'])
@login_required
def join_group(group_id):
    group = Group.query.get_or_404(group_id)
    existing = GroupMember.query.filter_by(group_id=group_id, user_id=current_user.id).first()
    if not existing:
        member = GroupMember(group_id=group_id, user_id=current_user.id)
        db.session.add(member)
        db.session.commit()
    return jsonify({'success': True})

@group_bp.route('/api/groups', methods=['GET'])
@login_required
def list_groups():
    groups = Group.query.all()
    result = []
    for g in groups:
        member_count = GroupMember.query.filter_by(group_id=g.id).count()
        is_member = GroupMember.query.filter_by(group_id=g.id, user_id=current_user.id).first() is not None
        result.append({'id': g.id, 'name': g.name, 'description': g.description,
                      'member_count': member_count, 'is_member': is_member})
    return jsonify(result)

# SocketIO Events
@socketio.on('join_group')
def handle_join(data):
    group_id = data['group_id']
    join_room(f'group_{group_id}')
    emit('user_joined', {'username': current_user.username, 'user_id': current_user.id},
         room=f'group_{group_id}')

@socketio.on('leave_group')
def handle_leave(data):
    group_id = data['group_id']
    leave_room(f'group_{group_id}')

@socketio.on('group_message')
def handle_group_message(data):
    group_id = data['group_id']
    content = data['message']
    user_lang = current_user.language
    
    # Save original message
    msg = Message(
        group_id=group_id,
        user_id=current_user.id,
        role='user',
        content=content,
        original_content=content,
        language=user_lang,
        message_type='text'
    )
    db.session.add(msg)
    db.session.commit()
    
    # Get all members and their languages
    members = db.session.query(User).join(GroupMember)\
        .filter(GroupMember.group_id == group_id).all()
    
    # Build translations for each unique language
    translations = {}
    for member in members:
        lang = member.language
        if lang not in translations:
            if lang == user_lang:
                translations[lang] = content
            else:
                translations[lang] = translate_text(content, user_lang, lang)
    
    # Emit to room with all translations
    emit('new_group_message', {
        'message_id': msg.id,
        'user_id': current_user.id,
        'username': current_user.username,
        'role': current_user.role,
        'original_content': content,
        'original_lang': user_lang,
        'original_lang_name': get_language_name(user_lang),
        'translations': translations,
        'timestamp': msg.timestamp.isoformat()
    }, room=f'group_{group_id}')
