from flask import Flask
from extensions import db, login_manager, socketio
import os

def create_app():
    app = Flask(__name__)
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'edubot-secret-2024')
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///edubot.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['UPLOAD_FOLDER'] = 'static/uploads'
    app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB

    db.init_app(app)
    login_manager.init_app(app)
    socketio.init_app(app, cors_allowed_origins="*", async_mode='threading')
    login_manager.login_view = 'auth.login'

    from routes.auth import auth_bp
    from routes.chat import chat_bp
    from routes.group import group_bp
    from routes.materials import materials_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(chat_bp)
    app.register_blueprint(group_bp)
    app.register_blueprint(materials_bp)

    with app.app_context():
        db.create_all()
        from models import seed_data
        seed_data()

    return app

if __name__ == '__main__':
    app = create_app()
    socketio.run(app, debug=True, host='0.0.0.0', port=5000)
