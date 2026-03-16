from flask import Blueprint, render_template, redirect, url_for, request, flash, jsonify
from flask_login import login_user, logout_user, login_required, current_user
from extensions import db
from models import User

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('chat.chat_page'))
    return redirect(url_for('auth.login'))

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('chat.chat_page'))
    
    if request.method == 'POST':
        data = request.get_json() if request.is_json else request.form
        email = data.get('email', '').strip()
        password = data.get('password', '')
        
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            login_user(user, remember=True)
            if request.is_json:
                return jsonify({'success': True, 'redirect': url_for('chat.chat_page')})
            return redirect(url_for('chat.chat_page'))
        
        if request.is_json:
            return jsonify({'success': False, 'error': 'Invalid email or password'}), 401
        flash('Invalid email or password', 'error')
    
    return render_template('login.html')

@auth_bp.route('/signup', methods=['GET', 'POST'])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for('chat.chat_page'))
    
    if request.method == 'POST':
        data = request.get_json() if request.is_json else request.form
        username = data.get('username', '').strip()
        email = data.get('email', '').strip()
        password = data.get('password', '')
        language = data.get('language', 'en')
        role = data.get('role', 'student')
        
        if not username or not email or not password:
            msg = 'All fields are required'
            return jsonify({'success': False, 'error': msg}) if request.is_json else (flash(msg, 'error'), render_template('signup.html'))[1]
        
        if User.query.filter_by(email=email).first():
            msg = 'Email already registered'
            return jsonify({'success': False, 'error': msg}) if request.is_json else (flash(msg, 'error'), render_template('signup.html'))[1]
        
        if User.query.filter_by(username=username).first():
            msg = 'Username already taken'
            return jsonify({'success': False, 'error': msg}) if request.is_json else (flash(msg, 'error'), render_template('signup.html'))[1]
        
        user = User(username=username, email=email, language=language, role=role)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        
        login_user(user)
        if request.is_json:
            return jsonify({'success': True, 'redirect': url_for('chat.chat_page')})
        return redirect(url_for('chat.chat_page'))
    
    return render_template('signup.html')

@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('auth.login'))

@auth_bp.route('/api/update-language', methods=['POST'])
@login_required
def update_language():
    data = request.get_json()
    lang = data.get('language', 'en')
    current_user.language = lang
    db.session.commit()
    return jsonify({'success': True, 'language': lang})

@auth_bp.route('/api/user-info')
@login_required
def user_info():
    return jsonify(current_user.to_dict())
