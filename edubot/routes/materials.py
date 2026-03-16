from flask import Blueprint, request, jsonify
from flask_login import login_required, current_user
from extensions import db
from models import StudyMaterial, SearchQuery
import uuid, os

materials_bp = Blueprint('materials', __name__)

@materials_bp.route('/api/materials/search', methods=['GET'])
@login_required
def search_materials():
    query = request.args.get('q', '').strip()
    
    # Log search query
    if query:
        search_log = SearchQuery(user_id=current_user.id, query=query)
        db.session.add(search_log)
        db.session.commit()
    
    if not query:
        materials = StudyMaterial.query.limit(10).all()
    else:
        materials = StudyMaterial.query.filter(
            StudyMaterial.topic.ilike(f'%{query}%') |
            StudyMaterial.title.ilike(f'%{query}%') |
            StudyMaterial.subject.ilike(f'%{query}%') |
            StudyMaterial.description.ilike(f'%{query}%')
        ).limit(10).all()
    return jsonify([m.to_dict() for m in materials])

@materials_bp.route('/api/search-history', methods=['GET'])
@login_required
def get_search_history():
    searches = SearchQuery.query.filter_by(user_id=current_user.id)\
        .order_by(SearchQuery.timestamp.desc()).limit(20).all()
    return jsonify([s.to_dict() for s in searches])

@materials_bp.route('/api/materials', methods=['POST'])
@login_required
def add_material():
    if current_user.role != 'teacher':
        return jsonify({'error': 'Only teachers can add materials'}), 403
    
    data = request.get_json()
    material = StudyMaterial(
        topic=data.get('topic', '').lower(),
        title=data.get('title', ''),
        material_type=data.get('material_type', 'link'),
        url=data.get('url', ''),
        description=data.get('description', ''),
        subject=data.get('subject', '')
    )
    db.session.add(material)
    db.session.commit()
    return jsonify({'success': True, 'material': material.to_dict()})

@materials_bp.route('/api/materials/upload', methods=['POST'])
@login_required
def upload_material():
    if current_user.role != 'teacher':
        return jsonify({'error': 'Only teachers can upload materials'}), 403
    
    file = request.files.get('file')
    if not file:
        return jsonify({'error': 'No file provided'}), 400
    
    filename = f"{uuid.uuid4()}_{file.filename}"
    path = os.path.join('static', 'uploads', filename)
    file.save(path)
    
    material = StudyMaterial(
        topic=request.form.get('topic', '').lower(),
        title=file.filename,
        material_type='pdf',
        file_path=path,
        description=request.form.get('description', ''),
        subject=request.form.get('subject', '')
    )
    db.session.add(material)
    db.session.commit()
    return jsonify({'success': True, 'material': material.to_dict()})

@materials_bp.route('/api/materials/subjects', methods=['GET'])
@login_required
def get_subjects():
    subjects = db.session.query(StudyMaterial.subject).distinct().all()
    return jsonify([s[0] for s in subjects if s[0]])
