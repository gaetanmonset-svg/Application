"""
Gestion de la base de données SQLite.
Inclut les fonctions de base pour manipuler les contenus et les tags.
"""
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.models import Base, Content, Tag, UserKnowledge, content_tag_association
from backend.config import config
from datetime import datetime

# Créer le moteur SQLAlchemy
engine = create_engine(f'sqlite:///{config.DATABASE_PATH}')

# Créer une session
Session = sessionmaker(bind=engine)

def init_db():
    """
    Initialise la base de données et crée les tables si elles n'existent pas.
    """
    # Créer le dossier data si nécessaire
    os.makedirs(os.path.dirname(config.DATABASE_PATH), exist_ok=True)
    
    # Créer toutes les tables
    Base.metadata.create_all(engine)
    print(f"Base de données initialisée à : {config.DATABASE_PATH}")


def get_session():
    """Retourne une nouvelle session de base de données."""
    return Session()


# Fonctions pour les contenus

def add_content(title, url=None, content_type='other', description=None, 
                 file_path=None, source=None, tags=None):
    """
    Ajoute un nouveau contenu à la base de données.
    
    Args:
        title (str): Titre du contenu
        url (str): URL du contenu (optionnel)
        content_type (str): Type de contenu ('article', 'video', etc.)
        description (str): Description (optionnel)
        file_path (str): Chemin vers le fichier uploadé (optionnel)
        source (str): Source du contenu (optionnel)
        tags (list): Liste de noms de tags (optionnel)
    
    Returns:
        int: ID du contenu créé
    """
    session = get_session()
    try:
        # Créer le contenu
        content = Content(
            title=title,
            url=url,
            content_type=content_type,
            description=description,
            file_path=file_path,
            source=source,
            date_added=datetime.now().strftime('%Y-%m-%d')
        )
        session.add(content)
        session.flush()  # Pour obtenir l'ID
        
        # Ajouter les tags
        if tags:
            for tag_name in tags:
                # Vérifier si le tag existe déjà
                tag = session.query(Tag).filter_by(name=tag_name.lower()).first()
                if not tag:
                    tag = Tag(name=tag_name.lower())
                    session.add(tag)
                    session.flush()
                content.tags.append(tag)
        
        session.commit()
        return content.id
    except Exception as e:
        session.rollback()
        raise e
    finally:
        session.close()


def get_content(content_id):
    """
    Récupère un contenu par son ID.
    
    Args:
        content_id (int): ID du contenu
    
    Returns:
        Content: Objet Content ou None
    """
    session = get_session()
    try:
        return session.query(Content).filter_by(id=content_id).first()
    finally:
        session.close()


def get_contents(tag=None, content_type=None, limit=None):
    """
    Récupère une liste de contenus avec filtres optionnels.
    
    Args:
        tag (str): Filtrer par tag (optionnel)
        content_type (str): Filtrer par type de contenu (optionnel)
        limit (int): Limite le nombre de résultats (optionnel)
    
    Returns:
        list: Liste de dictionnaires (contenus)
    """
    session = get_session()
    try:
        query = session.query(Content)
        
        if tag:
            # Filtrer par tag (jointure avec la table d'association)
            query = query.join(Content.tags).filter(Tag.name == tag.lower())
        
        if content_type:
            query = query.filter(Content.content_type == content_type)
        
        if limit:
            query = query.limit(limit)
        
        contents = query.all()
        return [content.to_dict() for content in contents]
    finally:
        session.close()


def update_content(content_id, **kwargs):
    """
    Met à jour un contenu.
    
    Args:
        content_id (int): ID du contenu
        **kwargs: Champs à mettre à jour
    
    Returns:
        bool: True si la mise à jour a réussi
    """
    session = get_session()
    try:
        content = session.query(Content).filter_by(id=content_id).first()
        if not content:
            return False
        
        for key, value in kwargs.items():
            if hasattr(content, key):
                setattr(content, key, value)
        
        session.commit()
        return True
    except Exception as e:
        session.rollback()
        raise e
    finally:
        session.close()


def delete_content(content_id):
    """
    Supprime un contenu et ses associations.
    
    Args:
        content_id (int): ID du contenu
    
    Returns:
        bool: True si la suppression a réussi
    """
    session = get_session()
    try:
        content = session.query(Content).filter_by(id=content_id).first()
        if not content:
            return False
        
        # Supprimer les associations avec les tags
        session.execute(
            content_tag_association.delete().where(
                content_tag_association.c.content_id == content_id
            )
        )
        
        # Supprimer le contenu
        session.delete(content)
        session.commit()
        return True
    except Exception as e:
        session.rollback()
        raise e
    finally:
        session.close()


# Fonctions pour les tags

def get_all_tags():
    """
    Récupère tous les tags.
    
    Returns:
        list: Liste de dictionnaires (tags)
    """
    session = get_session()
    try:
        tags = session.query(Tag).all()
        return [{'id': tag.id, 'name': tag.name} for tag in tags]
    finally:
        session.close()


def get_tag(tag_id):
    """
    Récupère un tag par son ID.
    
    Args:
        tag_id (int): ID du tag
    
    Returns:
        Tag: Objet Tag ou None
    """
    session = get_session()
    try:
        return session.query(Tag).filter_by(id=tag_id).first()
    finally:
        session.close()


# Fonctions pour les connaissances utilisateur

def update_knowledge_level(tag_name, confidence_level):
    """
    Met à jour le niveau de connaissance pour un tag.
    
    Args:
        tag_name (str): Nom du tag
        confidence_level (int): Niveau de confiance (0-100)
    
    Returns:
        bool: True si la mise à jour a réussi
    """
    session = get_session()
    try:
        tag = session.query(Tag).filter_by(name=tag_name.lower()).first()
        if not tag:
            return False
        
        # Vérifier si une entrée existe déjà
        knowledge = session.query(UserKnowledge).filter_by(tag_id=tag.id).first()
        if knowledge:
            knowledge.confidence_level = confidence_level
            knowledge.last_reviewed = datetime.now().strftime('%Y-%m-%d')
        else:
            knowledge = UserKnowledge(
                tag_id=tag.id,
                confidence_level=confidence_level,
                last_reviewed=datetime.now().strftime('%Y-%m-%d')
            )
            session.add(knowledge)
        
        session.commit()
        return True
    except Exception as e:
        session.rollback()
        raise e
    finally:
        session.close()


def get_knowledge_gaps(threshold=50):
    """
    Récupère les lacunes de connaissance (tags avec un niveau de confiance < threshold).
    
    Args:
        threshold (int): Seuil de confiance (0-100)
    
    Returns:
        list: Liste de dictionnaires (tags avec niveau de confiance)
    """
    session = get_session()
    try:
        gaps = session.query(UserKnowledge).filter(
            UserKnowledge.confidence_level < threshold
        ).all()
        return [
            {
                'tag': gap.tag.name,
                'confidence': gap.confidence_level,
                'last_reviewed': gap.last_reviewed
            }
            for gap in gaps
        ]
    finally:
        session.close()


# Fonctions RGPD

def delete_all_user_data():
    """
    Supprime toutes les données utilisateur (droit à l'oubli RGPD).
    
    Returns:
        dict: Rapport de suppression
    """
    session = get_session()
    try:
        # Compter avant suppression
        content_count = session.query(Content).count()
        tag_count = session.query(Tag).count()
        knowledge_count = session.query(UserKnowledge).count()
        
        # Supprimer tout
        session.query(UserKnowledge).delete()
        session.query(content_tag_association).delete()
        session.query(Content).delete()
        session.query(Tag).delete()
        
        session.commit()
        
        return {
            'status': 'success',
            'deleted': {
                'contents': content_count,
                'tags': tag_count,
                'knowledge_entries': knowledge_count
            }
        }
    except Exception as e:
        session.rollback()
        raise e
    finally:
        session.close()


def export_user_data(format='json'):
    """
    Exporte toutes les données utilisateur (droit à la portabilité RGPD).
    
    Args:
        format (str): 'json' ou 'csv'
    
    Returns:
        str: Données exportées au format demandé
    """
    session = get_session()
    try:
        contents = session.query(Content).all()
        tags = session.query(Tag).all()
        knowledge = session.query(UserKnowledge).all()
        
        data = {
            'contents': [content.to_dict() for content in contents],
            'tags': [{'id': tag.id, 'name': tag.name} for tag in tags],
            'knowledge': [
                {
                    'tag': k.tag.name,
                    'confidence': k.confidence_level,
                    'last_reviewed': k.last_reviewed
                }
                for k in knowledge
            ]
        }
        
        if format == 'json':
            import json
            return json.dumps(data, indent=2, ensure_ascii=False)
        elif format == 'csv':
            import pandas as pd
            # Convertir en DataFrames
            contents_df = pd.DataFrame([c.to_dict() for c in contents])
            tags_df = pd.DataFrame([{'id': t.id, 'name': t.name} for t in tags])
            knowledge_df = pd.DataFrame([
                {'tag': k.tag.name, 'confidence': k.confidence_level, 'last_reviewed': k.last_reviewed}
                for k in knowledge
            ])
            return {
                'contents': contents_df.to_csv(index=False),
                'tags': tags_df.to_csv(index=False),
                'knowledge': knowledge_df.to_csv(index=False)
            }
        else:
            raise ValueError(f"Format non supporté : {format}")
    finally:
        session.close()
