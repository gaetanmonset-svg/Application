/* Test de bout en bout dans Chromium (Playwright).
   Usage : BASE=http://127.0.0.1:5055 SHOTS=./shots node tests/e2e.js
   Le serveur doit tourner avec --demo sur une base neuve. */
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");

const BASE = process.env.BASE || "http://127.0.0.1:5055";
const SHOTS = process.env.SHOTS || "";
let failures = 0;
const ok = (cond, msg) => { if (cond) console.log("  ✓", msg); else { failures++; console.log("  ✗", msg); } };

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, acceptDownloads: true });
  const page = await ctx.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push("pageerror: " + e.message));
  page.on("console", (m) => { if (m.type() === "error") errors.push("console: " + m.text()); });
  page.on("dialog", (d) => d.dismiss());
  const shot = async (name) => { if (SHOTS) { fs.mkdirSync(SHOTS, { recursive: true }); await page.screenshot({ path: path.join(SHOTS, name + ".png"), fullPage: true }); } };
  const goto = async (hash) => { await page.goto(BASE + "/" + hash); await page.waitForSelector("#main .pagehead, #main .hero, #main .empty, #main .card", { timeout: 8000 }); await page.waitForTimeout(150); };

  console.log("Navigation de toutes les pages");
  for (const [hash, name] of [["#/", "dashboard"], ["#/demandes", "requests"], ["#/tableau", "board"], ["#/demandes/nouvelle", "new-request"],
    ["#/plan", "plan"], ["#/investissements", "investments"], ["#/enveloppes", "budgets"], ["#/parametres", "settings"], ["#/aide", "help"]]) {
    await goto(hash);
    const txt = await page.textContent("#main");
    ok(!/Erreur :/.test(txt), `page ${name} s'affiche sans erreur`);
    await shot(name);
  }
  await goto("#/");
  ok((await page.locator(".kpi").count()) === 4, "4 indicateurs au tableau de bord");
  ok((await page.locator(".hero .chip").count()) >= 5, "équipes affichées avec leurs couleurs");
  ok((await page.locator("svg.chart rect").count()) > 3, "graphique du plan rendu");

  console.log("Nom de l'utilisateur");
  await page.click("#userbtn");
  await page.fill("#modal textarea[name=v]", "Gaëtan Test");
  await page.click("#modal button[type=submit]");
  await page.waitForTimeout(200);
  ok((await page.textContent("#username")) === "Gaëtan Test", "nom enregistré et affiché");

  console.log("Création d'une demande (avec erreurs de validation puis succès)");
  await goto("#/demandes/nouvelle");
  await page.fill("#reqform [name=title]", "");
  await page.click("#reqform button[type=submit]");
  await page.waitForSelector(".field.invalid");
  ok((await page.locator(".field.invalid").count()) >= 4, "erreurs affichées par champ");
  await page.fill("#reqform [name=title]", "Bride <script>alert(1)</script> CF63");
  await page.selectOption("#reqform [name=team_code]", "PMI");
  await page.selectOption("#reqform [name=service_code]", "MECA");
  await page.selectOption("#reqform [name=kind]", "fabrication");
  await page.selectOption("#reqform [name=priority]", "urgente");
  await page.fill("#reqform [name=requester_email]", "mauvais");
  await page.click("#reqform button[type=submit]");
  await page.waitForTimeout(300);
  ok(await page.locator('[data-field=requester_email].invalid').count() === 1, "e-mail invalide signalé");
  await page.fill("#reqform [name=requester_email]", "test@univ-lille.fr");
  await page.fill("#reqform [name=est_hours]", "6");
  await page.fill("#reqform [name=description]", "Ligne 1\nLigne 2");
  await page.click("#reqform button[type=submit]");
  await page.waitForURL(/#\/demandes\/\d+$/);
  await page.waitForSelector(".pagehead h1");
  ok((await page.textContent(".pagehead h1")).includes("<script>"), "titre échappé (pas d'injection HTML)");
  const reqUrl = page.url();
  await shot("request-detail");

  console.log("Workflow de la demande");
  await page.click('[data-status="validee"]');
  await page.waitForSelector('.badge.st-validee');
  await page.click('[data-status="en_cours"]');
  await page.waitForSelector('.pagehead .badge.st-en_cours');
  await page.fill("#evform [name=text]", "Usinage bride");
  await page.fill("#evform [name=hours]", "2,5".replace(",", "."));
  await page.click("#evform button");
  await page.waitForSelector(".timeline .t-time");
  ok((await page.textContent(".props")).length > 0 && (await page.textContent("#main")).includes("2,5 h"), "temps passé enregistré");
  ok((await page.textContent(".timeline")).includes("Gaëtan Test"), "auteur tracé dans le journal");
  await page.fill("#evform [name=text]", "Commentaire simple");
  await page.click("#evform button");
  await page.waitForSelector(".timeline .t-comment");
  ok(true, "commentaire ajouté");
  // refus avec motif obligatoire : vérifie qu'on ne peut pas valider vide
  const hasCancel = await page.locator('[data-status="annulee"]').count();
  ok(hasCancel === 1, "annulation proposée depuis « en cours »");

  console.log("Modification");
  await page.click("#btn-edit");
  await page.fill("#modal [name=assignee]", "T. Roussel");
  await page.click("#modal button[type=submit]");
  await page.waitForTimeout(300);
  ok((await page.textContent(".props")).includes("T. Roussel"), "modification enregistrée");

  console.log("Inscription au plan d'investissement depuis la demande");
  await page.click("#btn-inv");
  await page.waitForSelector("#modal [name=category_code]");
  ok((await page.inputValue("#modal [name=title]")).includes("Bride"), "formulaire pré-rempli depuis la demande");
  await page.click("#modal button[type=submit]");
  await page.waitForTimeout(300);
  ok(await page.locator("#modal .field.invalid").count() >= 2, "catégorie et financement exigés");
  await page.selectOption("#modal [name=category_code]", "VIDE");
  await page.selectOption("#modal [name=funding_code]", "CNRS");
  await page.fill("#modal [name=unit_price_ht]", "3500");
  ok((await page.textContent("#amountpreview")).replace(/\s/g, "").includes("4200,00€TTC"), "aperçu du montant TTC");
  await page.click("#modal button[type=submit]");
  await page.waitForSelector(".linklist a[href^='#/investissements/']");
  ok(true, "ligne créée et liée à la demande");
  await page.click(".linklist a[href^='#/investissements/']");
  await page.waitForSelector("#statusform");
  ok((await page.textContent("#main")).includes("Créée depuis la demande"), "historique de la ligne");
  await shot("investment-detail");

  console.log("Décision, report, duplication");
  await page.selectOption("#statusform [name=status]", "valide");
  await page.click("#statusform button");
  await page.waitForSelector(".pagehead .badge.st-valide");
  ok(true, "ligne validée");
  const yearBefore = await page.textContent(".pagehead .badge:not([class*=st-])");
  await page.click("#btn-postpone");
  await page.fill("#modal textarea[name=v]", "Arbitrage budgétaire");
  await page.click("#modal button[type=submit]");
  await page.waitForTimeout(400);
  const yearAfter = await page.textContent(".pagehead .badge:not([class*=st-])");
  ok(Number(yearAfter) === Number(yearBefore) + 1, `report ${yearBefore} → ${yearAfter}`);
  await page.selectOption("#statusform [name=status]", "refuse");
  await page.click("#statusform button");
  await page.waitForSelector("#modal textarea[name=v]");
  await page.click("#modal button[type=submit]");
  await page.waitForTimeout(200);
  ok(await page.locator("#modal .field.invalid").count() === 1, "motif obligatoire pour refuser");
  await page.click("#modal [data-close]");
  await page.click("#btn-dup");
  await page.waitForTimeout(400);
  ok((await page.textContent(".pagehead .eyebrow")).includes("INV-"), "duplication ouvre la copie");

  console.log("Lignes du plan : création, filtres");
  await goto("#/investissements");
  const before = await page.locator("table.data tbody tr").count();
  await page.click("#btn-newinv");
  await page.fill("#modal [name=title]", "Microscope numérique");
  await page.selectOption("#modal [name=category_code]", "MESURE");
  await page.selectOption("#modal [name=funding_code]", "ULILLE");
  await page.selectOption("#modal [name=team_code]", "PHOT");
  await page.fill("#modal [name=quantity]", "2");
  await page.fill("#modal [name=unit_price_ht]", "1250");
  await page.click("#modal button[type=submit]");
  await page.waitForTimeout(400);
  ok((await page.locator("table.data tbody tr").count()) === before + 1, "nouvelle ligne listée");
  await page.selectOption("#invfilters [name=funding]", "ULILLE");
  await page.waitForTimeout(400);
  const rows = await page.locator("table.data tbody tr").count();
  ok(rows >= 1 && rows < before, `filtre financement (${rows} lignes)`);
  await page.selectOption("#invfilters [name=funding]", "");
  await page.waitForTimeout(300);

  console.log("Plan pluriannuel");
  await goto("#/plan");
  for (const g of ["team", "funding", "service", "priority", "category"]) {
    await page.selectOption("#planfilters [name=group]", g);
    await page.waitForTimeout(350);
    ok((await page.locator("table.plan tbody tr").count()) > 0, `regroupement par ${g}`);
  }
  await page.locator("table.plan tbody a").first().click();
  await page.waitForURL(/#\/investissements\?/);
  await page.waitForSelector("table.data");
  ok((await page.locator("table.data tbody tr").count()) > 0, "clic sur une cellule → lignes filtrées");

  console.log("Enveloppes");
  await goto("#/enveloppes");
  const inp = page.locator("input[data-funding=CNRS]").first();
  await inp.fill("75000");
  await page.click("#budgetform .modal__foot button");
  await page.waitForTimeout(400);
  ok((await page.locator("input[data-funding=CNRS]").first().inputValue()) === "75000", "enveloppe enregistrée");
  await shot("budgets");

  console.log("Kanban (glisser-déposer)");
  await goto("#/tableau");
  const card = page.locator('.col[data-status="nouvelle"] .ticket').first();
  const n0 = await page.locator('.col[data-status="validee"] .ticket').count();
  await card.dragTo(page.locator('.col[data-status="validee"]'));
  await page.waitForTimeout(500);
  ok((await page.locator('.col[data-status="validee"] .ticket').count()) === n0 + 1, "carte déplacée → statut changé");
  const t1 = page.locator('.col[data-status="validee"] .ticket').first();
  const t1id = await t1.getAttribute("data-id");
  await t1.dragTo(page.locator('.col[data-status="terminee"]'));
  await page.waitForTimeout(500);
  const st = await (await page.request.get(BASE + "/api/requests/" + t1id)).json();
  ok(st.status === "validee", "transition interdite (validée → terminée) refusée, carte inchangée");
  ok((await page.textContent("#toasts")).includes("Transition impossible"), "message d'erreur affiché");

  console.log("Liste des demandes : filtres, recherche, tri");
  await goto("#/demandes");
  await page.fill("#reqfilters input[type=search]", "CF63");
  await page.waitForTimeout(700);
  ok((await page.locator("table.data tbody tr").count()) === 1, "recherche plein texte");
  await page.fill("#reqfilters input[type=search]", "");
  await page.waitForTimeout(700);
  ok((await page.locator("table.data tbody tr").count()) > 10, "recherche effacée");
  await page.selectOption("#reqfilters [name=status]", "__open");
  await page.waitForTimeout(400);
  ok(page.url().includes("open=1"), "filtre « ouvertes » dans l'URL");
  await page.selectOption("#reqfilters [name=team]", "PMI");
  await page.waitForTimeout(400);
  const teams = await page.locator("table.data tbody .chip").allTextContents();
  console.log("    équipes :", teams.join(","), page.url());
  ok(teams.length > 0 && teams.every((t) => t.trim() === "PMI"), "filtre équipe");

  console.log("Paramètres & référentiels");
  await goto("#/parametres");
  await page.fill("#setform [name=hourly_rate]", "55");
  await page.click("#setform button");
  await page.waitForTimeout(400);
  ok((await page.inputValue("#setform [name=hourly_rate]")) === "55", "taux horaire modifié");
  const addForm = page.locator('form[data-refadd="team"]');
  await addForm.locator("[name=code]").fill("NEWT");
  await addForm.locator("[name=label]").fill("Nouvelle équipe test");
  await addForm.locator("button").click();
  await page.waitForTimeout(400);
  ok((await page.textContent("#main")).includes("NEWT"), "équipe ajoutée au référentiel");
  await addForm.locator("[name=code]").fill("NEWT");
  await addForm.locator("[name=label]").fill("Doublon");
  await page.locator('form[data-refadd="team"] button').click();
  await page.waitForTimeout(300);
  ok(await page.locator('form[data-refadd="team"] .field.invalid').count() === 1, "doublon de code refusé");

  console.log("Import CSV (erreur puis succès)");
  const SP = process.env.TMPDIR_E2E || "/tmp";
  const bad = path.join(SP, "bad.csv"), good = path.join(SP, "good.csv");
  const y = new Date().getFullYear();
  fs.writeFileSync(bad, `Année;Intitulé;Financement;Catégorie\n${y};X;INCONNU;Machine-outil\n`);
  fs.writeFileSync(good, `Année;Intitulé;Financement;Catégorie;Montant TTC;Équipe\n${y + 1};Cryostat à circulation;ANR;Vide & cryogénie;48000;Systèmes Quantiques (atomes froids)\n${y + 2};Laser femtoseconde;Europe (ERC, Horizon, FEDER);Optique / laser;250000;PHOT\n`);
  await page.setInputFiles("#importform [name=file]", bad);
  await page.click("#importform button");
  await page.waitForSelector("#importresult .callout.danger");
  ok((await page.textContent("#importresult")).includes("Ligne 2"), "erreur d'import localisée à la ligne");
  await page.setInputFiles("#importform [name=file]", good);
  await page.click("#importform button");
  await page.waitForSelector("#modal button[type=submit]");
  await page.click("#modal button[type=submit]");
  await page.waitForSelector("#importresult .callout:not(.danger)");
  ok((await page.textContent("#importresult")).includes("2 ligne(s) importée(s)"), "import de 2 lignes");

  console.log("Téléchargements");
  for (const href of ["/api/export/requests.csv", "/api/export/investments.csv", "/api/export/backup.json"]) {
    const r = await page.request.get(BASE + href);
    ok(r.ok() && (await r.body()).length > 100, `export ${href}`);
  }

  console.log("Thème sombre & mobile");
  await page.click("#themebtn");
  await goto("#/");
  ok((await page.evaluate(() => document.documentElement.dataset.theme)) === "dark", "thème sombre actif");
  await shot("dashboard-dark");
  await page.click("#themebtn");
  const mob = await browser.newPage({ viewport: { width: 390, height: 844 } });
  mob.on("pageerror", (e) => errors.push("mobile pageerror: " + e.message));
  await mob.goto(BASE + "/#/");
  await mob.waitForSelector(".kpi");
  ok(!(await mob.isVisible("#sidenav")) || (await mob.evaluate(() => getComputedStyle(document.querySelector("#sidenav")).transform !== "none")), "menu replié sur mobile");
  await mob.click("#navtoggle");
  await mob.waitForTimeout(300);
  await mob.click('#sidenav a[data-nav="plan"]');
  await mob.waitForSelector("table.plan");
  ok(true, "navigation mobile");
  if (SHOTS) await mob.screenshot({ path: path.join(SHOTS, "mobile.png"), fullPage: false });

  console.log("Route inconnue");
  await page.goto(BASE + "/#/nimporte-quoi");
  await page.waitForSelector(".empty");
  ok((await page.textContent(".empty")).includes("introuvable"), "page introuvable gérée");
  await page.goto(BASE + "/#/demandes/999999");
  await page.waitForSelector(".callout.danger");
  ok((await page.textContent(".callout.danger")).includes("introuvable"), "demande inexistante gérée");

  // retour sur la demande créée
  await page.goto(reqUrl);
  await page.waitForSelector(".pagehead h1");

  const real = errors.filter((e) => !/409|CONFLICT|400|BAD REQUEST|404|NOT FOUND/i.test(e));
  ok(real.length === 0, "aucune erreur JavaScript" + (real.length ? " : " + real.join(" | ") : ""));
  await browser.close();
  console.log(failures ? `\n${failures} échec(s)` : "\nTous les tests E2E passent.");
  process.exit(failures ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(2); });
