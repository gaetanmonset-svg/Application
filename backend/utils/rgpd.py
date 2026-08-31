"""
Utilitaires pour le RGPD.
Inclut des fonctions pour l'anonymisation, le chiffrement, etc.
"""
import re
import hashlib
import os
from backend.config import config


def anonymize_text(text):
    """
    Anonymise les données sensibles dans un texte.
    
    Args:
        text (str): Texte à anonymiser
    
    Returns:
        str: Texte anonymisé
    """
    if not text:
        return text
    
    # Remplacer les emails
    text = re.sub(r'\S+@\S+', '[EMAIL]', text)
    
    # Remplacer les numéros de téléphone (format français et international)
    text = re.sub(r'\b(?:0|\+33|\+32|\+41)\s*[1-9](?:[\s.-]*\d{2}){4}\b', '[PHONE]', text)
    
    # Remplacer les adresses IP
    text = re.sub(r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b', '[IP]', text)
    
    # Remplacer les numéros de sécurité sociale (format français)
    text = re.sub(r'\b\d{13}\b', '[SSN]', text)
    
    # Remplacer les numéros de carte bancaire (simplifié)
    text = re.sub(r'\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b', '[CARD]', text)
    
    return text


def hash_sensitive_data(data, salt=None):
    """
    Hache les données sensibles avec un sel.
    
    Args:
        data (str): Donnée à hacher
        salt (str): Sel (optionnel, généré si non fourni)
    
    Returns:
        tuple: (hash, salt)
    """
    if salt is None:
        salt = os.urandom(16).hex()
    
    salted_data = f"{salt}{data}"
    hash_object = hashlib.sha256(salted_data.encode())
    return hash_object.hexdigest(), salt


def sanitize_filename(filename):
    """
    Nettoie un nom de fichier pour éviter les problèmes de sécurité.
    
    Args:
        filename (str): Nom du fichier
    
    Returns:
        str: Nom de fichier nettoyé
    """
    # Remplacer les caractères spéciaux
    filename = re.sub(r'[^\w\-. ]', '_', filename)
    # Supprimer les espaces en trop
    filename = re.sub(r'\s+', ' ', filename).strip()
    # Limiter la longueur
    return filename[:255]


def check_file_extension(filename, allowed_extensions):
    """
    Vérifie si l'extension d'un fichier est autorisée.
    
    Args:
        filename (str): Nom du fichier
        allowed_extensions (list): Liste des extensions autorisées (ex: ['.pdf', '.txt'])
    
    Returns:
        bool: True si l'extension est autorisée
    """
    ext = os.path.splitext(filename)[1].lower()
    return ext in allowed_extensions


def get_allowed_extensions():
    """
    Retourne la liste des extensions de fichiers autorisées.
    
    Returns:
        list: Extensions autorisées
    """
    return ['.pdf', '.txt', '.epub', '.md', '.json', '.csv']


def validate_content_data(data):
    """
    Valide les données d'un contenu avant insertion.
    
    Args:
        data (dict): Données à valider
    
    Returns:
        tuple: (bool, dict) - (est_valide, erreurs)
    """
    errors = {}
    
    if 'title' not in data or not data['title'].strip():
        errors['title'] = 'Le titre est obligatoire'
    
    if 'title' in data and len(data['title']) > 500:
        errors['title'] = 'Le titre ne peut pas dépasser 500 caractères'
    
    if 'url' in data and data['url']:
        if not data['url'].startswith(('http://', 'https://')):
            errors['url'] = 'L\'URL doit commencer par http:// ou https://'
    
    if 'type' in data and data['type'] not in ['article', 'video', 'book', 'paper', 'other']:
        errors['type'] = 'Type de contenu invalide'
    
    if 'tags' in data:
        for tag in data['tags']:
            if not isinstance(tag, str) or not tag.strip():
                errors['tags'] = 'Les tags doivent être des chaînes non vides'
                break
    
    return len(errors) == 0, errors
