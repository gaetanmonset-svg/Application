"""
Configuration de l'application.
Toutes les variables sensibles doivent être dans .env
"""
import os
from dotenv import load_dotenv

# Charger les variables d'environnement depuis .env
load_dotenv()


class Config:
    # Chemin vers la base de données SQLite
    DATABASE_PATH = os.getenv(
        'DATABASE_PATH', 
        os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'database.db')
    )
    
    # Dossier pour les uploads de fichiers
    UPLOAD_FOLDER = os.getenv(
        'UPLOAD_FOLDER',
        os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'uploads')
    )
    
    # Clé secrète pour Flask (à générer avec `python -c "import secrets; print(secrets.token_hex(32))"`)
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')
    
    # Port de l'application
    PORT = int(os.getenv('PORT', 5000))
    
    # Host (0.0.0.0 pour accepter les connexions externes)
    HOST = os.getenv('HOST', '0.0.0.0')
    
    # Debug mode (désactiver en production)
    DEBUG = os.getenv('DEBUG', 'True').lower() == 'true'
    
    # Limite de taille pour les uploads (en Mo)
    MAX_UPLOAD_SIZE = int(os.getenv('MAX_UPLOAD_SIZE', 10))  # 10 Mo
    
    # Langue par défaut pour l'analyse NLP
    NLP_LANGUAGE = os.getenv('NLP_LANGUAGE', 'fr')


# Instance de configuration
config = Config()
