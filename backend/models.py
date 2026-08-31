"""
Modèles de données pour l'application.
Utilise SQLAlchemy pour l'ORM (optionnel, mais plus propre que du SQL brut).
"""
from sqlalchemy import Column, Integer, String, Text, Table, ForeignKey
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()

# Table d'association pour la relation many-to-many entre Content et Tag
content_tag_association = Table(
    'content_tag_association',
    Base.metadata,
    Column('content_id', Integer, ForeignKey('contents.id')),
    Column('tag_id', Integer, ForeignKey('tags.id'))
)


class Content(Base):
    """
    Représente un contenu (article, vidéo, livre, papier scientifique, etc.).
    """
    __tablename__ = 'contents'
    
    id = Column(Integer, primary_key=True)
    title = Column(String(500), nullable=False)  # Titre du contenu
    url = Column(String(1000))  # URL si applicable
    content_type = Column(String(50), nullable=False)  # 'article', 'video', 'book', 'paper', 'other'
    description = Column(Text)  # Description ou résumé
    file_path = Column(String(500))  # Chemin vers le fichier si uploadé
    source = Column(String(200))  # Source (ex: 'YouTube', 'arXiv', 'mon upload')
    date_added = Column(String(20))  # Date d'ajout (format YYYY-MM-DD)
    date_published = Column(String(20))  # Date de publication du contenu
    
    # Relation avec les tags (many-to-many)
    tags = relationship("Tag", secondary=content_tag_association, back_populates="contents")
    
    def __repr__(self):
        return f"<Content(id={self.id}, title='{self.title}', type='{self.content_type}')>"
    
    def to_dict(self):
        """Convertit l'objet en dictionnaire pour l'API."""
        return {
            'id': self.id,
            'title': self.title,
            'url': self.url,
            'type': self.content_type,
            'description': self.description,
            'file_path': self.file_path,
            'source': self.source,
            'date_added': self.date_added,
            'date_published': self.date_published,
            'tags': [tag.name for tag in self.tags]
        }


class Tag(Base):
    """
    Représente un tag (sujet, thème).
    """
    __tablename__ = 'tags'
    
    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)  # Nom du tag (en minuscules)
    
    # Relation avec les contenus (many-to-many)
    contents = relationship("Content", secondary=content_tag_association, back_populates="tags")
    
    def __repr__(self):
        return f"<Tag(id={self.id}, name='{self.name}')>"


class UserKnowledge(Base):
    """
    Stocke les connaissances de l'utilisateur sur un sujet.
    Utilisé pour détecter les lacunes.
    """
    __tablename__ = 'user_knowledge'
    
    id = Column(Integer, primary_key=True)
    tag_id = Column(Integer, ForeignKey('tags.id'))
    confidence_level = Column(Integer)  # Niveau de confiance (0-100)
    last_reviewed = Column(String(20))  # Date de la dernière révision
    
    # Relation avec le tag
    tag = relationship("Tag")
    
    def __repr__(self):
        return f"<UserKnowledge(tag='{self.tag.name}', confidence={self.confidence_level})>"
