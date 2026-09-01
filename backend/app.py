"""
Application Flask principale.
Point d'entrée du backend.
"""
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import os
from backend.config import config
from backend.database import (
    init_db, add_content, get_contents, get_content, update_content, delete_content,
    get_all_tags, get_knowledge_gaps, delete_all_user_data, export_user_data
)

# Initialiser l'application Flask
app = Flask(__name__)
CORS(app)  # Autoriser les requêtes CORS (pour le frontend)

# Configuration de Flask
app.config['SECRET_KEY'] = config.SECRET_KEY
app.config['UPLOAD_FOLDER'] = config.UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = config.MAX_UPLOAD_SIZE * 1024 * 1024  # Convertir Mo en octets

# Initialiser la base de données
init_db()


@app.route('/')
def index():
    """Page d'accueil."""
    return send_from_directory(
        os.path.join(os.path.dirname(__file__), '../frontend/templates'),
        'index.html'
    )


# Routes pour servir les pages HTML statiques
@app.route('/add')
def add_page():
    """Page d'ajout de contenu."""
    return send_from_directory(
        os.path.join(os.path.dirname(__file__), '../frontend/templates'),
        'add.html'
    )


@app.route('/library')
def library_page():
    """Page de la bibliothèque."""
    return send_from_directory(
        os.path.join(os.path.dirname(__file__), '../frontend/templates'),
        'library.html'
    )


@app.route('/subjects')
def subjects_page():
    """Page des sujets et lacunes."""
    return send_from_directory(
        os.path.join(os.path.dirname(__file__), '../frontend/templates'),
        'subjects.html'
    )


@app.route('/recommendations')
def recommendations_page():
    """Page des recommandations."""
    return send_from_directory(
        os.path.join(os.path.dirname(__file__), '../frontend/templates'),
        'recommendations.html'
    )


@app.route('/rgpd')
def rgpd_page():
    """Page RGPD."""
    return send_from_directory(
        os.path.join(os.path.dirname(__file__), '../frontend/templates'),
        'rgpd.html'
    )


# Routes pour les contenus

@app.route('/api/contents', methods=['POST'])
def create_content():
    """
    Crée un nouveau contenu.
    
    Expects JSON:
    {
        "title": "Titre du contenu",
        "url": "https://...",
        "type": "article|video|book|paper|other",
        "description": "Description...",
        "tags": ["tag1", "tag2"]
    }
    """
    try:
        data = request.get_json()
        if not data or 'title' not in data:
            return jsonify({'error': 'Le titre est obligatoire'}), 400
        
        content_id = add_content(
            title=data['title'],
            url=data.get('url'),
            content_type=data.get('type', 'other'),
            description=data.get('description'),
            tags=data.get('tags', [])
        )
        
        return jsonify({'id': content_id, 'status': 'success'}), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/contents', methods=['GET'])
def list_contents():
    """
    Liste tous les contenus (avec filtres optionnels).
    
    Query params:
    - tag: Filtrer par tag
    - type: Filtrer par type de contenu
    - limit: Limite le nombre de résultats
    """
    try:
        tag = request.args.get('tag')
        content_type = request.args.get('type')
        limit = request.args.get('limit', type=int)
        
        contents = get_contents(tag=tag, content_type=content_type, limit=limit)
        return jsonify(contents), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/contents/<int:content_id>', methods=['GET'])
def get_single_content(content_id):
    """Récupère un contenu spécifique."""
    try:
        content = get_content(content_id)
        if content:
            return jsonify(content.to_dict()), 200
        else:
            return jsonify({'error': 'Contenu non trouvé'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/contents/<int:content_id>', methods=['PUT'])
def update_single_content(content_id):
    """Met à jour un contenu."""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'Aucune donnée fournie'}), 400
        
        success = update_content(content_id, **data)
        if success:
            return jsonify({'status': 'success'}), 200
        else:
            return jsonify({'error': 'Contenu non trouvé'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/contents/<int:content_id>', methods=['DELETE'])
def delete_single_content(content_id):
    """Supprime un contenu."""
    try:
        success = delete_content(content_id)
        if success:
            return jsonify({'status': 'success'}), 200
        else:
            return jsonify({'error': 'Contenu non trouvé'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# Routes pour les tags

@app.route('/api/tags', methods=['GET'])
def list_tags():
    """Liste tous les tags."""
    try:
        tags = get_all_tags()
        return jsonify(tags), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# Routes pour les lacunes de connaissance

@app.route('/api/knowledge/gaps', methods=['GET'])
def get_gaps():
    """
    Récupère les lacunes de connaissance.
    
    Query params:
    - threshold: Seuil de confiance (défaut: 50)
    """
    try:
        threshold = request.args.get('threshold', default=50, type=int)
        gaps = get_knowledge_gaps(threshold=threshold)
        return jsonify(gaps), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# Routes RGPD

@app.route('/api/rgpd/delete-all', methods=['POST'])
def rgpd_delete_all():
    """
    Supprime toutes les données utilisateur (droit à l'oubli).
    Requiert une confirmation dans le body.
    
    Expects JSON:
    {
        "confirm": true
    }
    """
    try:
        data = request.get_json()
        if not data or not data.get('confirm'):
            return jsonify({'error': 'Confirmation requise'}), 400
        
        result = delete_all_user_data()
        return jsonify(result), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/rgpd/export', methods=['GET'])
def rgpd_export():
    """
    Exporte toutes les données utilisateur (droit à la portabilité).
    
    Query params:
    - format: 'json' ou 'csv' (défaut: json)
    """
    try:
        format = request.args.get('format', default='json')
        data = export_user_data(format=format)
        
        if format == 'json':
            return jsonify({'data': data}), 200
        else:
            # Pour CSV, on retourne un fichier téléchargeable
            # (à améliorer plus tard)
            return jsonify({'data': data}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


# Route pour servir les fichiers statiques (frontend)
@app.route('/static/<path:path>')
def serve_static(path):
    """Sert les fichiers statiques du frontend."""
    return send_from_directory(
        os.path.join(os.path.dirname(__file__), '../frontend/static'),
        path
    )


if __name__ == '__main__':
    # Créer le dossier uploads s'il n'existe pas
    os.makedirs(config.UPLOAD_FOLDER, exist_ok=True)
    
    # Démarrer le serveur
    app.run(host=config.HOST, port=config.PORT, debug=config.DEBUG)
