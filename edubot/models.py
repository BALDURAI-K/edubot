from extensions import db, login_manager
from flask_login import UserMixin
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256))
    language = db.Column(db.String(10), default='en')
    role = db.Column(db.String(20), default='student')  # student / teacher
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    messages = db.relationship('Message', backref='user', lazy=True)
    group_memberships = db.relationship('GroupMember', backref='user', lazy=True)
    searches = db.relationship('SearchQuery', backref='user', lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {'id': self.id, 'username': self.username, 'email': self.email,
                'language': self.language, 'role': self.role}


class Conversation(db.Model):
    __tablename__ = 'conversations'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    title = db.Column(db.String(200), default='New Conversation')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    messages = db.relationship('Message', backref='conversation', lazy=True, cascade='all, delete-orphan')


class Message(db.Model):
    __tablename__ = 'messages'
    id = db.Column(db.Integer, primary_key=True)
    conversation_id = db.Column(db.Integer, db.ForeignKey('conversations.id'), nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    role = db.Column(db.String(20), nullable=False)  # user / assistant / system
    content = db.Column(db.Text, nullable=False)
    original_content = db.Column(db.Text)  # original language content
    language = db.Column(db.String(10), default='en')
    message_type = db.Column(db.String(20), default='text')  # text / voice / image / file
    file_path = db.Column(db.String(300))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    group_id = db.Column(db.Integer, db.ForeignKey('groups.id'), nullable=True)

    def to_dict(self):
        return {
            'id': self.id, 'role': self.role, 'content': self.content,
            'language': self.language, 'message_type': self.message_type,
            'file_path': self.file_path, 'timestamp': self.timestamp.isoformat(),
            'username': self.user.username if self.user else 'Bot'
        }


class StudyMaterial(db.Model):
    __tablename__ = 'study_materials'
    id = db.Column(db.Integer, primary_key=True)
    topic = db.Column(db.String(200), nullable=False)
    title = db.Column(db.String(300), nullable=False)
    material_type = db.Column(db.String(20))  # pdf / video / link / note
    url = db.Column(db.String(500))
    file_path = db.Column(db.String(300))
    description = db.Column(db.Text)
    subject = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id, 'topic': self.topic, 'title': self.title,
            'material_type': self.material_type, 'url': self.url,
            'file_path': self.file_path, 'description': self.description,
            'subject': self.subject
        }


class Group(db.Model):
    __tablename__ = 'groups'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    members = db.relationship('GroupMember', backref='group', lazy=True)
    messages = db.relationship('Message', backref='group', lazy=True)


class GroupMember(db.Model):
    __tablename__ = 'group_members'
    id = db.Column(db.Integer, primary_key=True)
    group_id = db.Column(db.Integer, db.ForeignKey('groups.id'))
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    joined_at = db.Column(db.DateTime, default=datetime.utcnow)


class SearchQuery(db.Model):
    __tablename__ = 'search_queries'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    query = db.Column(db.String(300), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'query': self.query,
            'timestamp': self.timestamp.isoformat()
        }


def seed_data():
    """Seed initial study materials"""
    if StudyMaterial.query.count() == 0:
        materials = [
            StudyMaterial(topic='data science', title='Introduction to Data Science', material_type='link',
                         url='https://www.kaggle.com/learn/data-science', description='Kaggle Data Science course',
                         subject='Data Science'),
            StudyMaterial(topic='data science', title='Python for Data Analysis', material_type='video',
                         url='https://www.youtube.com/watch?v=r-uOLxNrNk8', description='YouTube tutorial on pandas',
                         subject='Data Science'),
            StudyMaterial(topic='machine learning', title='ML Crash Course', material_type='link',
                         url='https://developers.google.com/machine-learning/crash-course', description='Google ML course',
                         subject='Machine Learning'),
            StudyMaterial(topic='python', title='Python Documentation', material_type='link',
                         url='https://docs.python.org/3/', description='Official Python docs',
                         subject='Programming'),
            StudyMaterial(topic='mathematics', title='Khan Academy Math', material_type='link',
                         url='https://www.khanacademy.org/math', description='Free math lessons',
                         subject='Mathematics'),
            StudyMaterial(topic='web development', title='MDN Web Docs', material_type='link',
                         url='https://developer.mozilla.org/', description='Complete web dev reference',
                         subject='Web Development'),
            StudyMaterial(topic='artificial intelligence', title='MIT OpenCourseWare AI', material_type='link',
                         url='https://ocw.mit.edu/courses/6-034-artificial-intelligence-fall-2010/', description='MIT AI course',
                         subject='AI'),
            StudyMaterial(topic='database', title='SQL Tutorial', material_type='link',
                         url='https://www.w3schools.com/sql/', description='Learn SQL basics',
                         subject='Databases'),
        ]
        db.session.bulk_save_objects(materials)
        db.session.commit()
