# Ma Veille Personnalisée

> **Application de veille intelligente locale** pour organiser, analyser et recevoir des recommandations de contenu personnalisées.

---

## 📌 À propos

Cette application vous permet de :
- **Stocker** vos contenus préférés (articles, vidéos, livres, papiers scientifiques)
- **Analyser** automatiquement les sujets abordés
- **Recevoir** des recommandations personnalisées
- **Identifier** vos lacunes de connaissance
- **Exporter** vos données (conformément au RGPD)

Toutes vos données restent **locales** sur votre machine. Aucune information n'est envoyée vers des serveurs externes.

---

## 🚀 Installation

### Prérequis
- Python 3.8 ou supérieur
- pip (gestionnaire de paquets Python)

### Étapes

1. **Cloner le dépôt** :
   ```bash
   git clone https://github.com/gaetanmonset-svg/Application.git
   cd Application
   ```

2. **Créer un environnement virtuel** (recommandé) :
   ```bash
   python -m venv venv
   source venv/bin/activate  # Sur Linux/Mac
   # OU
   venv\Scripts\activate  # Sur Windows
   ```

3. **Installer les dépendances** :
   ```bash
   pip install -r requirements.txt
   ```

4. **Installer le modèle de langue pour spaCy** (pour l'analyse NLP) :
   ```bash
   python -m spacy download fr_core_news_sm
   ```
   *(Si vous voulez utiliser une autre langue, remplacez `fr` par `en` pour l'anglais, etc.)*

5. **Configurer l'application** :
   - Copiez le fichier `.env.example` en `.env` :
     ```bash
     cp .env.example .env
     ```
   - Modifiez `.env` si nécessaire (par défaut, tout est déjà configuré).

6. **Lancer l'application** :
   ```bash
   python backend/app.py
   ```

7. **Accéder à l'application** :
   Ouvrez votre navigateur et allez sur :
   [http://localhost:5000](http://localhost:5000)

---

## 📁 Structure du projet

```
Application/
├── backend/               # Backend Flask
│   ├── app.py             # Point d'entrée de l'API
│   ├── config.py          # Configuration
│   ├── database.py        # Gestion de la base SQLite
│   ├── models.py          # Modèles de données
│   └── utils/             # Utilitaires (RGPD, etc.)
│       └── rgpd.py        # Fonctions RGPD
│
├── frontend/              # Frontend
│   ├── static/            # Fichiers statiques
│   │   ├── css/           # Styles CSS
│   │   │   └── style.css
│   │   └── js/            # JavaScript
│   │       └── app.js     # Logique frontend
│   └── templates/         # Pages HTML (Jinja2)
│       ├── index.html     # Accueil
│       ├── add.html       # Ajouter un contenu
│       ├── library.html   # Bibliothèque
│       ├── subjects.html  # Mes sujets
│       ├── recommendations.html # Recommandations
│       └── rgpd.html      # Page RGPD
│
├── data/                  # Données locales
│   ├── database.db        # Base SQLite (créée automatiquement)
│   └── uploads/           # Fichiers uploadés
│
├── scripts/               # Scripts utilitaires
│
├── .env.example           # Exemple de configuration
├── .gitignore             # Fichiers à ignorer
├── requirements.txt       # Dépendances Python
└── README.md              # Ce fichier
```

---

## 🎯 Fonctionnalités

### ✅ Implémentées
- [x] **Gestion des contenus** : Ajout, modification, suppression
- [x] **Système de tags** : Organisation par sujets
- [x] **Base de données locale** : SQLite (pas de serveur nécessaire)
- [x] **Interface web** : HTML/CSS/JS moderne
- [x] **RGPD** : Droit à l'oubli, export des données
- [x] **Filtrage** : Par type, tag, recherche

### 🚧 À venir
- [ ] **Analyse NLP avancée** : Extraction automatique de tags
- [ ] **Système de recommandation** : Basé sur la similarité des tags
- [ ] **Détection de lacunes** : Identification des sujets connexes non couverts
- [ ] **Import automatique** : Depuis des flux RSS, YouTube, arXiv
- [ ] **Génération de références** : Format APA, Harvard pour les citations

---

## 🔧 Configuration

### Variables d'environnement

| Variable | Description | Valeur par défaut |
|----------|-------------|------------------|
| `DATABASE_PATH` | Chemin vers la base SQLite | `./data/database.db` |
| `UPLOAD_FOLDER` | Dossier pour les uploads | `./data/uploads` |
| `SECRET_KEY` | Clé secrète Flask | Générée aléatoirement |
| `PORT` | Port de l'application | `5000` |
| `HOST` | Host de l'application | `0.0.0.0` |
| `DEBUG` | Mode debug | `True` |
| `MAX_UPLOAD_SIZE` | Taille max des uploads (Mo) | `10` |
| `NLP_LANGUAGE` | Langue pour l'analyse NLP | `fr` |

---

## 📡 API

### Endpoints disponibles

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| GET | `/api/contents` | Liste tous les contenus |
| POST | `/api/contents` | Ajoute un contenu |
| GET | `/api/contents/<id>` | Récupère un contenu |
| PUT | `/api/contents/<id>` | Met à jour un contenu |
| DELETE | `/api/contents/<id>` | Supprime un contenu |
| GET | `/api/tags` | Liste tous les tags |
| GET | `/api/knowledge/gaps` | Liste les lacunes de connaissance |
| POST | `/api/rgpd/delete-all` | Supprime toutes les données (RGPD) |
| GET | `/api/rgpd/export` | Exporte les données (RGPD) |

---

## 🔒 RGPD

Cette application respecte les principes du **Règlement Général sur la Protection des Données** :

- **Stockage local** : Aucune donnée n'est envoyée vers des serveurs externes.
- **Droit à l'oubli** : Suppression complète des données via `/api/rgpd/delete-all`.
- **Droit à la portabilité** : Export des données via `/api/rgpd/export`.
- **Minimisation des données** : Seules les informations nécessaires sont stockées.

Pour exercer vos droits, allez sur la page [RGPD](http://localhost:5000/rgpd).

---

## 🐛 Dépannage

### Problèmes courants

1. **Erreur "ModuleNotFoundError: No module named 'flask'"**
   → Exécutez `pip install -r requirements.txt`

2. **Erreur "[E050] Can't find model 'fr_core_news_sm'"**
   → Exécutez `python -m spacy download fr_core_news_sm`

3. **La base de données n'est pas créée**
   → Vérifiez que le dossier `data/` existe et que vous avez les permissions d'écriture.

4. **L'application ne démarre pas**
   → Vérifiez que le port 5000 est disponible : `lsof -i :5000` (Linux/Mac)

### Logs

Les erreurs sont affichées dans la console où vous avez lancé l'application. Pour plus de détails, activez le mode debug dans `.env` :
```
DEBUG=True
```

---

## 🤝 Contribution

Les contributions sont les bienvenues ! Voici comment contribuer :

1. **Forker** le dépôt
2. **Créer une branche** (`git checkout -b feature/ma-fonctionnalite`)
3. **Commiter** vos modifications (`git commit -m 'Ajout de ma fonctionnalité'`)
4. **Pousser** vers la branche (`git push origin feature/ma-fonctionnalite`)
5. **Ouvrir une Pull Request**

---

## 📜 Licence

Ce projet est sous licence **MIT**. Vous êtes libre de l'utiliser, le modifier et le distribuer.

---

## 📞 Contact

Pour toute question ou suggestion, n'hésitez pas à ouvrir une **Issue** sur GitHub ou à me contacter directement.

---

> **Note** : Ce projet est en développement actif. Les fonctionnalités peuvent évoluer rapidement.
