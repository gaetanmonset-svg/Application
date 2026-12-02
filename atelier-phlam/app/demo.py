"""Jeu de données de démonstration (fictif). N'agit que sur une base vide."""
import random
from datetime import date, timedelta

from .db import now_iso

REQS = [
    ("Support de miroir motorisé 2 axes", "SQ", "MECA", "conception", "haute", "Conception d'un support cinématique compatible ultravide pour le piège magnéto-optique."),
    ("Chambre à vide — bride CF40 supplémentaire", "SQ", "MECA", "modification", "normale", "Ajout d'un piquage CF40 sur l'enceinte principale."),
    ("Carte d'asservissement de température laser", "DYSCO", "ELEC", "conception", "haute", "Régulation PID ±1 mK pour diode laser 780 nm."),
    ("Porte-échantillon fibre optique", "PHOT", "MECA", "fabrication", "normale", "Série de 10 supports en V pour clivage de fibres."),
    ("Réparation alimentation HT photomultiplicateur", "PMI", "ELEC", "reparation", "urgente", "Alimentation en défaut, manip arrêtée."),
    ("Boîtier blindé pour préamplificateur", "PMI", "ELEC", "fabrication", "normale", "Boîtier aluminium avec connectique BNC."),
    ("Cellule de mesure haute pression", "PMI", "MECA", "conception", "haute", "Cellule 50 bar avec hublots saphir."),
    ("Maintenance tour conventionnel", "COMMUN", "MECA", "maintenance", "basse", "Vidange et contrôle des jeux."),
    ("Monture de réseau de diffraction", "PHOT", "OPTI", "fabrication", "normale", "Monture rotative avec vernier."),
    ("Interface d'acquisition Python pour oscilloscope", "DYSCO", "ELEC", "conseil", "basse", "Aide à la mise en place du pilotage VISA."),
    ("Microfluidique : moule PMMA", "DYSCO", "MECA", "fabrication", "normale", "Usinage d'un moule pour canaux 200 µm."),
    ("Banc de caractérisation de fibres", "PHOT", "OPTI", "conception", "haute", "Alignement et intégration du banc."),
    ("Serveur de calcul — remplacement disques", "PCMT", "ELEC", "reparation", "haute", "Deux disques en alerte SMART."),
    ("Support cryostat", "SQ", "MECA", "fabrication", "normale", "Pièce d'adaptation cryostat / table optique."),
]

# (titre, équipe, statut, responsable, mois avant début, mois jusqu'à l'échéance, description,
#  index des demandes REQS, préfixes des achats INVS)
PROJECTS = [
    ("Piège magnéto-optique 2e génération", "SQ", "actif", "A. Lefebvre", 5, 4,
     "Nouvelle enceinte ultravide et optique de piégeage pour les expériences d'atomes froids.",
     [0, 1, 13], ["Pompe turbomoléculaire"]),
    ("Banc de caractérisation de fibres", "PHOT", "actif", "M. Bernard", 4, 2,
     "Banc d'injection, de clivage et de mesure spectrale pour les fibres microstructurées.",
     [3, 8, 11], ["Laser accordable", "Analyseur de spectre"]),
    ("Stabilisation laser 780 nm", "DYSCO", "actif", "S. Dubois", 3, 1,
     "Asservissement en température et acquisition automatisée pour la source 780 nm.",
     [2, 9], ["Oscilloscope"]),
    ("Spectroscopie haute pression", "PMI", "actif", "J. Moreau", 6, -1,
     "Cellule 50 bar, détection par photomultiplicateur et électronique bas bruit.",
     [4, 5, 6], ["Spectromètre FTIR"]),
    ("Microfluidique en écoulement", "DYSCO", "preparation", "C. Martin", 0, 6,
     "Puces PMMA pour l'étude d'écoulements à faible nombre de Reynolds.",
     [10], []),
    ("Modernisation de l'atelier mécanique", "COMMUN", "actif", "T. Roussel", 8, 14,
     "Renouvellement du parc machines, outillage et logiciels de CAO.",
     [7], ["Centre d'usinage", "Fraiseuse", "Imprimante 3D", "Tour CN", "Licence logiciel CAO"]),
]

INVS = [
    ("Centre d'usinage 5 axes", "COMMUN", "MECA", "MACHINE", "CPER", 1, 185000, "P1", "arbitrage", 1),
    ("Fraiseuse conventionnelle (renouvellement)", "COMMUN", "MECA", "MACHINE", "CNRS", 1, 42000, "P2", "valide", 0),
    ("Imprimante 3D résine haute résolution", "COMMUN", "MECA", "OUTIL", "ULILLE", 1, 9500, "P2", "commande", 0),
    ("Oscilloscope 4 voies 1 GHz", "DYSCO", "ELEC", "MESURE", "ANR", 2, 14500, "P1", "valide", 0),
    ("Station de soudage CMS", "COMMUN", "ELEC", "OUTIL", "CNRS", 1, 3800, "P3", "propose", 0),
    ("Laser accordable 1550 nm", "PHOT", "OPTI", "OPTLAS", "EUROPE", 1, 68000, "P1", "propose", 1),
    ("Pompe turbomoléculaire", "SQ", "MECA", "VIDE", "ANR", 2, 11000, "P1", "livre", 0),
    ("Analyseur de spectre optique", "PHOT", "OPTI", "MESURE", "REGION", 1, 32000, "P2", "propose", 2),
    ("Licence logiciel CAO mécanique (3 postes)", "COMMUN", "MECA", "LOGICIEL", "CNRS", 3, 2900, "P2", "valide", 1),
    ("Nœuds de calcul GPU", "PCMT", "ELEC", "ELECINF", "CPER", 4, 18000, "P2", "propose", 2),
    ("Armoire de stockage produits sécurisée", "COMMUN", None, "INFRA", "ULILLE", 2, 2400, "P1", "valide", 0),
    ("Spectromètre FTIR — mise à niveau", "PMI", "OPTI", "MESURE", "REGION", 1, 45000, "P2", "arbitrage", 3),
    ("Tour CN d'établi", "COMMUN", "MECA", "MACHINE", "PROPRES", 1, 36000, "P3", "propose", 3),
]


def seed_demo(conn, instance):
    if conn.execute("SELECT COUNT(*) FROM requests").fetchone()[0] or \
       conn.execute("SELECT COUNT(*) FROM investments").fetchone()[0]:
        return False
    rnd = random.Random(8523)
    today = date.today()
    y = today.year
    s = instance["settings"]
    ts = now_iso()
    people = ["C. Martin", "A. Lefebvre", "S. Dubois", "M. Bernard", "L. Petit", "J. Moreau"]
    techs = ["T. Roussel", "N. Garnier", "P. Lambert", ""]
    statuses = ["nouvelle", "validee", "en_cours", "en_cours", "en_attente", "terminee", "terminee", "terminee"]
    req_ids = []
    for n, (title, team, svc, kind, prio, desc) in enumerate(REQS, start=1):
        d_req = today - timedelta(days=rnd.randint(3, 160))
        st = statuses[n % len(statuses)]
        est = rnd.choice([4, 8, 12, 16, 24, 40])
        spent = 0 if st in ("nouvelle", "validee") else round(est * rnd.uniform(0.3, 1.2), 1)
        d_done = (d_req + timedelta(days=rnd.randint(5, 60))) if st == "terminee" else None
        if d_done and d_done > today:
            d_done = today
        wanted = d_req + timedelta(days=rnd.randint(10, 90))
        ref = f"{s.get('request_prefix', 'ATL')}-{d_req.year}-{n:04d}"
        cur = conn.execute(
            "INSERT INTO requests(ref,title,description,team_code,requester,requester_email,service_code,kind,"
            "priority,status,assignee,date_requested,date_wanted,date_done,est_hours,spent_hours,material_cost,"
            "created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (ref, title, desc, team, rnd.choice(people), "", svc, kind, prio, st,
             "" if st == "nouvelle" else rnd.choice(techs), d_req.isoformat(), wanted.isoformat(),
             d_done.isoformat() if d_done else None, est, spent, round(rnd.uniform(0, 600), 2), ts, ts))
        rid = cur.lastrowid
        req_ids.append(rid)
        conn.execute("INSERT INTO request_events(request_id,at,author,type,text,hours) VALUES (?,?,?,?,?,0)",
                     (rid, d_req.isoformat() + " 09:00:00", "démo", "created", "Demande créée (données de démonstration)"))
        if spent:
            conn.execute("INSERT INTO request_events(request_id,at,author,type,text,hours) VALUES (?,?,?,?,?,?)",
                         (rid, d_req.isoformat() + " 17:00:00", "démo", "time", "Usinage / réalisation", spent))
    for n, (title, team, svc, cat, fund, qty, pu, prio, st, dy) in enumerate(INVS, start=1):
        year = y + dy
        ref = f"{s.get('invest_prefix', 'INV')}-{year}-{n:04d}"
        cur = conn.execute(
            "INSERT INTO investments(ref,title,justification,year,team_code,service_code,category_code,funding_code,"
            "quantity,unit_price_ht,vat_rate,priority,status,owner,supplier,quote_ref,expected_date,created_at,updated_at)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (ref, title, "Ligne de démonstration.", year, team, svc, cat, fund, qty, pu, s.get("vat_rate", 20),
             prio, st, rnd.choice(people), "", "", None, ts, ts))
        conn.execute("INSERT INTO investment_events(investment_id,at,author,type,text) VALUES (?,?,?,?,?)",
                     (cur.lastrowid, ts, "démo", "created", "Ligne créée (données de démonstration)"))
        if title.startswith("Centre d'usinage"):
            for rid in req_ids[:2]:
                conn.execute("INSERT OR IGNORE INTO investment_requests VALUES (?,?)", (cur.lastrowid, rid))
    prj_prefix = s.get("project_prefix", "PRJ")
    for n, (title, team, st, lead, back, ahead, desc, req_idx, inv_prefixes) in enumerate(PROJECTS, start=1):
        start = today - timedelta(days=30 * back)
        target = today + timedelta(days=30 * ahead)
        cur = conn.execute(
            "INSERT INTO projects(ref,title,description,team_code,lead,status,date_start,date_target,created_at,"
            "updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (f"{prj_prefix}-{start.year}-{n:04d}", title, desc, team, lead, st, start.isoformat(),
             target.isoformat(), ts, ts))
        pid = cur.lastrowid
        conn.execute("INSERT INTO project_events(project_id,at,author,type,text) VALUES (?,?,?,?,?)",
                     (pid, start.isoformat() + " 09:00:00", "démo", "created", "Projet créé (données de démonstration)"))
        for k in req_idx:
            conn.execute("UPDATE requests SET project_id=? WHERE id=?", (pid, req_ids[k]))
        for prefix in inv_prefixes:
            conn.execute("UPDATE investments SET project_id=? WHERE title LIKE ?", (pid, prefix + "%"))
    fundings = [r[0] for r in conn.execute("SELECT code FROM ref_items WHERE kind='funding'")]
    base = {"CNRS": 60000, "ULILLE": 25000, "CPER": 200000, "REGION": 40000, "ANR": 50000, "EUROPE": 70000,
            "PROPRES": 20000}
    for dy in range(0, 4):
        for f in fundings:
            conn.execute("INSERT OR IGNORE INTO budgets(year, funding_code, amount) VALUES (?,?,?)",
                         (y + dy, f, base.get(f, 10000)))
    conn.commit()
    return True
