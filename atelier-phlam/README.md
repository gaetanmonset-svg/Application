# Atelier PhLAM — demandes d'atelier & plan pluriannuel d'investissement

Application web pour gérer les **demandes d'intervention des services techniques** (mécanique, électronique & informatique, optique & instrumentation) et le **plan pluriannuel d'investissement** du laboratoire, avec le lien entre les deux.

- Python 3.9+ et **Flask**. La base **SQLite** tient dans un seul fichier.
- Le front est en JavaScript natif : aucun CDN, aucune police externe, aucun appel réseau sortant. L'application fonctionne sur un intranet isolé.
- Tout ce qui est propre au laboratoire (nom, couleurs, équipes, services, financeurs, catégories, taux) est dans un fichier JSON. On transpose l'application à une autre structure **sans toucher au code**.

![Tableau de bord](docs/captures/dashboard.png)

## Démarrage rapide

**Windows** : double-cliquez sur `lancer.bat`. La première fois, il installe les dépendances.

**Linux / macOS** :
```bash
./lancer.sh            # base vide
./lancer.sh --demo     # avec données fictives pour découvrir
```
Ouvrez ensuite <http://127.0.0.1:5000>.

À la main :
```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python run.py --demo
```

**Docker** :
```bash
docker build -t atelier .
docker run -p 5000:5000 -v atelier-data:/data atelier
```

### Accès depuis d'autres postes du réseau
```bash
python run.py --host 0.0.0.0 --port 5000
```
Si `waitress` est installé (il l'est via `requirements.txt`), il sert l'application en mode production. **Sur un réseau partagé, définissez un mot de passe** (voir ci-dessous).

## Fonctionnalités

### Projets (point d'entrée principal)
- Un **projet** regroupe tout ce qui concourt à une même réalisation (un banc, une manip, une rénovation) : ses demandes d'atelier et, éventuellement, ses achats.
- Références automatiques `PRJ-2026-0001`. Cycle : en préparation → en cours ⇄ en pause → terminé, ou abandonné (motif obligatoire). Un projet clos n'accepte plus de nouvelles demandes.
- La fiche projet calcule l'**avancement** (demandes terminées / demandes du projet), les heures passées, estimées et restantes, et le coût atelier. Elle porte aussi un journal.
- Depuis la fiche : « Nouvelle demande » (pré-remplie avec le projet et son équipe), rattachement d'une demande existante, ajout d'un achat.
- Le tableau de bord est centré sur les projets en cours.
- Supprimer un projet ne supprime pas ses demandes ni ses achats : ils redeviennent « hors projet ».

### Demandes d'atelier
- Formulaire de demande : équipe, service, type d'intervention, priorité, description, date souhaitée, heures estimées, coût matière.
- Références automatiques `ATL-2026-0001`, avec numérotation annuelle.
- **Cycle de vie** contrôlé : nouvelle → validée → en cours ⇄ en attente → terminée. Une demande peut être refusée ou annulée, avec un motif obligatoire. Les transitions incohérentes sont bloquées.
- **Journal** horodaté et signé : commentaires et heures passées. Les heures négatives servent aux corrections.
- **Coût complet** = heures passées × taux horaire + matière.
- Vue liste avec filtres, recherche et tri, plus une vue **Kanban** avec glisser-déposer.
- Les retards sont signalés : date souhaitée dépassée sur une demande ouverte.

### Plan pluriannuel d'investissement
Section secondaire, repliée en bas du menu (« Investissements »).
- Chaque ligne porte : année, catégorie, financement, équipe bénéficiaire (ou mutualisé), service, quantité × prix HT, TVA, priorité P1/P2/P3, porteur, fournisseur, devis, justification.
- Cycle : proposé → en arbitrage → validé → commandé → livré, ou bien reporté / refusé (motif obligatoire).
- Le **report** à l'année suivante est tracé. La **duplication** sert aux achats récurrents.
- **Vue matricielle** année × catégorie, équipe, financement, service ou priorité, avec la part engagée. Chaque cellule mène aux lignes concernées.
- **Enveloppes** par financeur et par année, avec le reste à programmer (en rouge s'il est dépassé).
- Les montants sont calculés en **TTC** ou en **HT**, au choix dans les paramètres.
- Une page d'impression est prévue pour le conseil de laboratoire ou le dialogue de gestion.

### Intégration atelier ↔ investissement
- Depuis une demande : **« Inscrire au plan d'investissement »**. La ligne est pré-remplie (équipe, service, porteur, justification qui cite la demande) et reste liée à la demande.
- Le lien manuel fonctionne dans les deux sens : plusieurs demandes peuvent justifier un même équipement.
- Le tableau de bord montre la charge de l'atelier par service, les demandes par équipe, le plan pluriannuel face aux enveloppes et les urgences.

### Données
- Exports CSV « à la française » (`;`, UTF-8 avec BOM) : ils s'ouvrent directement dans Excel ou LibreOffice.
- **Import CSV du plan** depuis un tableur existant. Les en-têtes sont reconnus avec souplesse, et les codes comme les libellés sont acceptés. Le fichier est vérifié avant import : si une seule ligne est en erreur, rien n'est importé.
- **Sauvegarde / restauration** complète en JSON. La restauration est transactionnelle : en cas d'échec, rien n'est perdu.
- Les référentiels se modifient depuis l'interface. Un élément déjà utilisé se désactive mais ne se supprime pas.

## Configuration

| Variable d'environnement | Rôle | Défaut |
|---|---|---|
| `ATELIER_CONFIG` | Fichier de configuration d'instance | `config/instance.phlam.json` |
| `ATELIER_DB` | Chemin de la base SQLite | `data/atelier.db` |
| `ATELIER_PASSWORD` | Mot de passe partagé (vide = pas d'authentification) | vide |
| `ATELIER_SECRET_KEY` | Clé de session. **À fixer** si un mot de passe est défini, sinon les sessions sautent à chaque redémarrage | aléatoire |
| `ATELIER_DEMO` | `1` = charge les données de démonstration si la base est vide | vide |
| `HOST`, `PORT` | Adresse d'écoute | `127.0.0.1`, `5000` |

## Transposer l'application ailleurs

1. Copiez `config/instance.example.json` vers `config/mon-labo.json`.
2. Adaptez :
   - `branding` : nom, sigle, tutelles, accroche, logo (`logo_url` vers une image placée dans `app/static/img/`).
   - `palette` : `ink` = bandeau, `primary`, `accent`, `spectrum` = dégradé signature.
   - `settings` : taux horaire, TVA, horizon, préfixes des références.
   - `referentials` : équipes, services, financements, catégories, avec leurs couleurs.
3. Lancez avec `ATELIER_CONFIG=config/mon-labo.json python run.py`, et une base neuve via `ATELIER_DB`.

Les référentiels du JSON ne sont **insérés qu'une fois**, dans une base vide ou pour les codes absents. Ensuite, c'est l'interface qui fait foi.

## Système visuel « Laboratoire clair »

- Fond blanc, texte noir et **un seul bleu** (`#1747c9`) pour les actions et la navigation : l'interface s'efface derrière les données.
- Police **IBM Plex Sans** (et Plex Mono pour les références), embarquée dans `app/static/fonts/` sous licence SIL OFL : aucun appel réseau, compatible intranet isolé.
- Libellés en casse normale, cartes à filet fin sans ombre, menu latéral gris clair.
- **Une couleur par équipe** : pastilles, bordures des cartes Kanban, graphiques.
- Logo-marque original (orbites atomiques). Ce n'est **pas** le logo officiel PhLAM / CNRS ; pour utiliser les logos officiels, renseignez `logo_url`.
- Mode clair / sombre, responsive (mobile, tablette), styles d'impression.

> ⚠ **À vérifier.** Je n'ai pas pu consulter le site du PhLAM : il est bloqué depuis l'environnement où l'application a été construite. Les **couleurs d'équipe sont donc une proposition**, pas la charte officielle. La **liste des équipes** (Systèmes Quantiques, DYSCO, Photonique, PCMT, PMI) a été reconstituée d'après les organigrammes trouvés en recherche web. Corrigez noms et couleurs dans `config/instance.phlam.json`, ou dans *Paramètres & données* si la base existe déjà.

## Tests

```bash
pip install pytest
python -m pytest -q tests                  # 36 tests API (tous les cas métier)
python run.py --demo --port 5055 &         # puis, avec Node + Playwright :
BASE=http://127.0.0.1:5055 node tests/e2e.js   # parcours complet dans Chromium
```

## API (JSON)

| Méthode | Route | |
|---|---|---|
| GET | `/api/meta` | branding, paramètres, référentiels, énumérations |
| GET/POST | `/api/projects` | liste avec agrégats (filtres `open`, `status`, `team`, `q`) / création |
| GET/PUT/DELETE | `/api/projects/<id>` | détail avec demandes, achats et journal |
| POST | `/api/projects/<id>/status` · `/events` | statut, note de journal |
| GET/POST | `/api/requests` | liste (filtres `status`, `open`, `team`, `service`, `q`, `sort`) / création |
| GET/PUT/DELETE | `/api/requests/<id>` | |
| POST | `/api/requests/<id>/status` · `/events` · `/to-investment` | statut, journal, inscription au plan |
| GET/POST | `/api/investments` | liste (filtres `year`, `from`, `to`, `status`, `team`, `funding`, `category`, `q`) / création |
| GET/PUT/DELETE | `/api/investments/<id>` | |
| POST | `/api/investments/<id>/status` · `/postpone` · `/duplicate` · `/links` | |
| GET | `/api/plan?from=&to=&group=` | matrice pluriannuelle |
| GET/PUT | `/api/budgets` | enveloppes |
| GET | `/api/dashboard` | indicateurs |
| GET/POST/PUT/DELETE | `/api/refs`, `/api/settings` | référentiels, paramètres |
| GET | `/api/export/requests.csv` · `investments.csv` · `backup.json` | |
| POST | `/api/import/investments[?dry_run=1]` · `/api/import/backup` | |

## Limites connues

- Pas de comptes individuels : il y a un mot de passe partagé optionnel, et le nom saisi par chacun est enregistré dans l'historique. Pour une authentification CAS / Shibboleth, il faut placer l'application derrière le reverse-proxy de l'établissement.
- Pas d'envoi d'e-mails de notification.
- Pas de pièces jointes (plans, devis). Mettez un lien vers l'espace de stockage du labo dans la description.
