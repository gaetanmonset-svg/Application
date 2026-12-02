/* Atelier — interface (vanilla JS, aucune dépendance, aucune ressource externe). */
(function () {
  "use strict";

  // ------------------------------------------------------------------ utils
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const ESC = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  const esc = (v) => (v === null || v === undefined ? "" : String(v).replace(/[&<>"']/g, (c) => ESC[c]));

  class Raw { constructor(s) { this.s = s; } toString() { return this.s; } }
  const raw = (s) => new Raw(s);
  // Gabarit HTML : tout est échappé sauf raw() et les tableaux de raw.
  function html(strings, ...vals) {
    let out = strings[0];
    vals.forEach((v, i) => {
      if (v instanceof Raw) out += v.s;
      else if (Array.isArray(v)) out += v.map((x) => (x instanceof Raw ? x.s : esc(x))).join("");
      else if (v === false || v === null || v === undefined) out += "";
      else out += esc(v);
      out += strings[i + 1];
    });
    return raw(out);
  }

  const nf0 = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 0 });
  const nf1 = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 });
  const nf2 = new Intl.NumberFormat("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const money = (v) => nf0.format(Math.round(v || 0)) + " €";
  const money2 = (v) => nf2.format(v || 0) + " €";
  const hours = (v) => nf1.format(v || 0) + " h";
  const fdate = (d) => (d ? new Date(d.length <= 10 ? d + "T00:00:00" : d.replace(" ", "T")).toLocaleDateString("fr-FR") : "—");
  const fdatetime = (d) => (d ? new Date(d.replace(" ", "T")).toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "short" }) : "");

  const S = {
    meta: null,
    user: localStorage.getItem("atelier.user") || "",
    filters: { requests: {}, investments: {}, plan: {} },
    reqView: localStorage.getItem("atelier.reqView") || "table",
  };

  // -------------------------------------------------------------------- API
  async function api(method, url, body, opts = {}) {
    const init = { method, headers: { "X-User": encodeURIComponent(S.user || "") }, credentials: "same-origin" };
    if (body instanceof FormData) init.body = body;
    else if (body !== undefined) {
      init.headers["Content-Type"] = "application/json";
      init.body = JSON.stringify(body);
    }
    let res;
    try {
      res = await fetch(url, init);
    } catch (e) {
      throw Object.assign(new Error("Serveur injoignable"), { status: 0 });
    }
    let data = null;
    const ct = res.headers.get("Content-Type") || "";
    if (ct.includes("application/json")) data = await res.json();
    if (res.status === 401 && !opts.noAuthRedirect) {
      S.meta = null;
      location.hash = "#/connexion";
    }
    if (!res.ok) {
      const err = new Error((data && data.error) || `Erreur ${res.status}`);
      err.status = res.status;
      err.fields = data && data.fields;
      err.data = data;
      throw err;
    }
    return data;
  }
  const GET = (u) => api("GET", u);
  const qs = (o) => {
    const p = new URLSearchParams();
    Object.entries(o).forEach(([k, v]) => { if (v !== "" && v !== null && v !== undefined) p.set(k, v); });
    const s = p.toString();
    return s ? "?" + s : "";
  };

  // -------------------------------------------------------------- toasts / modal
  function toast(msg, err = false) {
    const t = document.createElement("div");
    t.className = "toast" + (err ? " err" : "");
    t.textContent = msg;
    $("#toasts").appendChild(t);
    setTimeout(() => t.remove(), err ? 6000 : 3200);
  }
  const fail = (e) => { toast(e.message || String(e), true); };

  const modal = $("#modal");
  function openModal({ title, body, actions = [], onOpen, wide }) {
    modal.innerHTML = String(html`
      <form method="dialog" class="modal__form" novalidate>
        <div class="modal__head"><h2>${title}</h2>
          <button type="button" class="btn btn--ghost btn--sm" data-close style="margin-left:auto" aria-label="Fermer">✕</button></div>
        <div class="modal__body">${body}</div>
        <div class="modal__foot">
          <button type="button" class="btn" data-close>Annuler</button>
          ${actions.map((a, i) => html`<button type="${i === actions.length - 1 ? "submit" : "button"}" class="btn ${a.cls || "btn--primary"}" data-act="${i}">${a.label}</button>`)}
        </div>
      </form>`);
    modal.style.width = wide ? "min(980px, 96vw)" : "";
    const form = $("form", modal);
    $$("[data-close]", modal).forEach((b) => b.addEventListener("click", () => modal.close()));
    const run = async (a, btn) => {
      btn.disabled = true;
      try {
        const keep = await a.run(form);
        if (keep !== false) modal.close();
      } catch (e) {
        if (e.fields) showErrors(form, e.fields);
        fail(e);
      } finally { btn.disabled = false; }
    };
    actions.forEach((a, i) => {
      const btn = $(`[data-act="${i}"]`, modal);
      if (i === actions.length - 1) {
        form.addEventListener("submit", (ev) => { ev.preventDefault(); run(a, btn); });
      } else btn.addEventListener("click", () => run(a, btn));
    });
    if (!modal.open) modal.showModal();
    if (onOpen) onOpen(form);
    const first = $("input:not([type=hidden]),select,textarea", modal);
    if (first) first.focus();
    return form;
  }
  function confirmBox(title, message, label = "Confirmer", cls = "btn--danger") {
    return new Promise((resolve) => {
      let ok = false;
      openModal({ title, body: html`<p>${message}</p>`, actions: [{ label, cls, run: () => { ok = true; } }] });
      modal.addEventListener("close", () => resolve(ok), { once: true });
    });
  }
  function promptBox(title, label, { required = false, placeholder = "", value = "" } = {}) {
    return new Promise((resolve) => {
      let val = null;
      openModal({
        title,
        body: html`<label class="field"><span>${label}${required ? raw(' <b class="req">*</b>') : ""}</span>
          <textarea name="v" placeholder="${placeholder}" style="min-height:80px">${value}</textarea><span class="err"></span></label>`,
        actions: [{
          label: "Valider", run: (f) => {
            const v = f.v.value.trim();
            if (required && !v) { showErrors(f, { v: "Champ obligatoire" }); return false; }
            val = v;
          },
        }],
      });
      modal.addEventListener("close", () => resolve(val), { once: true });
    });
  }

  // ------------------------------------------------------------------ forms
  /* Définition de champ : {name,label,type,required,options:[{code,label}],help,step,min,full} */
  function fieldHTML(f, values) {
    const v = values[f.name] ?? f.default ?? "";
    const req = f.required ? raw(' <b class="req">*</b>') : "";
    let input;
    if (f.type === "select") {
      input = html`<select name="${f.name}" ${raw(f.required ? "required" : "")}>
        ${f.noEmpty ? "" : html`<option value="">${f.emptyLabel || (f.required ? "— choisir —" : "—")}</option>`}
        ${f.options.map((o) => html`<option value="${o.code}" ${raw(String(o.code) === String(v) ? "selected" : "")} ${raw(o.active === 0 && String(o.code) !== String(v) ? "disabled" : "")}>${o.label}${o.active === 0 ? " (inactif)" : ""}</option>`)}
      </select>`;
    } else if (f.type === "textarea") {
      input = html`<textarea name="${f.name}" rows="${f.rows || 5}">${v}</textarea>`;
    } else {
      input = html`<input name="${f.name}" type="${f.type || "text"}" value="${v}" ${raw(f.step ? `step="${f.step}"` : "")} ${raw(f.min !== undefined ? `min="${f.min}"` : "")} ${raw(f.max !== undefined ? `max="${f.max}"` : "")} ${raw(f.required ? "required" : "")} ${raw(f.placeholder ? `placeholder="${esc(f.placeholder)}"` : "")} ${raw(f.list ? `list="${f.list}"` : "")}>`;
    }
    return html`<label class="field" data-field="${f.name}" ${raw(f.full ? 'style="grid-column:1/-1"' : "")}>
      <span>${f.label}${req}</span>${input}${f.help ? html`<span class="help">${f.help}</span>` : ""}<span class="err"></span></label>`;
  }
  function formRows(rows, values = {}) {
    return rows.map((r) => (Array.isArray(r)
      ? html`<div class="form__row">${r.map((f) => fieldHTML(f, values))}</div>`
      : fieldHTML(r, values)));
  }
  function readForm(form, names) {
    const out = {};
    names.forEach((n) => {
      const el = form.elements[n];
      if (!el) return;
      out[n] = el.value.trim ? el.value.trim() : el.value;
    });
    return out;
  }
  function showErrors(form, fields) {
    $$(".field", form).forEach((f) => { f.classList.remove("invalid"); const e = $(".err", f); if (e) e.textContent = ""; });
    let first = null;
    Object.entries(fields || {}).forEach(([k, msg]) => {
      const f = $(`[data-field="${k}"]`, form) || (form.elements[k] && form.elements[k].closest(".field"));
      if (!f) return;
      f.classList.add("invalid");
      const e = $(".err", f);
      if (e) e.textContent = msg;
      first = first || f;
    });
    if (first) first.scrollIntoView({ block: "nearest" });
  }

  // ------------------------------------------------------------ référentiels
  const refs = (kind, activeOnly = false) => (S.meta.refs[kind] || []).filter((r) => !activeOnly || r.active);
  const ref = (kind, code) => (S.meta.refs[kind] || []).find((r) => r.code === code);
  const refLabel = (kind, code) => (code ? (ref(kind, code) || { label: code }).label : "—");
  const refColor = (kind, code) => (ref(kind, code) || { color: "#adb5bd" }).color;
  const chip = (kind, code, short = false) => (code
    ? html`<span class="chip" style="--c:${refColor(kind, code)}" title="${refLabel(kind, code)}">${short ? code : refLabel(kind, code)}</span>`
    : html`<span class="muted">—</span>`);
  const enumList = (k) => S.meta.enums[k];
  const enumLabel = (k, code) => (enumList(k).find((e) => e.code === code) || { label: code }).label;
  const reqStatus = (s) => html`<span class="badge st-${s}">${enumLabel("request_statuses", s)}</span>`;
  const invStatus = (s) => html`<span class="badge st-${s}">${enumLabel("invest_statuses", s)}</span>`;
  const prio = (p) => html`<span class="prio prio-${p}">${enumLabel("priorities", p)}</span>`;
  const iprio = (p) => html`<span class="prio prio-${p}" title="${enumLabel("invest_priorities", p)}">${p}</span>`;
  const optionsOf = (kind, activeOnly = true, current) => refs(kind).filter((r) => r.active || !activeOnly || r.code === current);
  const basis = () => (S.meta.settings.amount_basis || "TTC");

  // ------------------------------------------------------------------- router
  const routes = [];
  const route = (re, nav, fn) => routes.push({ re, nav, fn });
  let navToken = 0;

  async function render() {
    const hash = location.hash.replace(/^#/, "") || "/";
    const [path, query] = hash.split("?");
    const params = Object.fromEntries(new URLSearchParams(query || ""));
    const main = $("#main");
    const token = ++navToken;
    afterRender = null;
    if (modal.open) modal.close();
    try {
      if (!S.meta || S.meta.auth_required) {
        S.meta = await api("GET", "/api/meta", undefined, { noAuthRedirect: true });
      }
      if (S.meta.auth_required && path !== "/connexion") { location.hash = "#/connexion"; return; }
      for (const r of routes) {
        const m = path.match(r.re);
        if (!m) continue;
        $$(".sidenav a").forEach((a) => a.classList.toggle("active", a.dataset.nav === r.nav));
        const out = await r.fn(m.slice(1), params);
        if (token !== navToken) return; // navigation plus récente entre-temps
        if (out !== undefined) {
          main.innerHTML = String(out);
          if (r._after) r._after();
        }
        if (typeof afterRender === "function") { const f = afterRender; afterRender = null; f(main); }
        $("#sidenav").classList.remove("open");
        main.focus({ preventScroll: true });
        return;
      }
      main.innerHTML = String(html`<div class="empty"><strong>Page introuvable</strong><a href="#/">Retour au tableau de bord</a></div>`);
    } catch (e) {
      if (token !== navToken) return;
      if (e.status === 401) return;
      main.innerHTML = String(html`<div class="card"><div class="callout danger"><strong>Erreur :</strong> ${e.message}</div>
        <p><button class="btn" data-reload>Recharger</button></p></div>`);
    }
  }
  let afterRender = null;
  const after = (fn) => { afterRender = fn; };
  const go = (h) => { if (location.hash === h) render(); else location.hash = h; };

  // ------------------------------------------------------------------- login
  route(/^\/connexion$/, "", async () => {
    if (!S.meta.auth_required) { go("#/"); return; }
    after((m) => {
      $("#loginform", m).addEventListener("submit", async (ev) => {
        ev.preventDefault();
        try {
          await api("POST", "/api/login", { password: ev.target.password.value }, { noAuthRedirect: true });
          S.meta = null;
          go("#/");
        } catch (e) { fail(e); }
      });
    });
    return html`<div class="card login"><h1>Connexion</h1><p class="muted">Accès réservé — mot de passe partagé du service.</p>
      <form id="loginform" class="form"><label class="field"><span>Mot de passe</span><input type="password" name="password" autocomplete="current-password" required></label>
      <button class="btn btn--primary">Se connecter</button></form></div>`;
  });

  // --------------------------------------------------------------- dashboard
  route(/^\/$/, "dashboard", async () => {
    const [d, plan] = await Promise.all([GET("/api/dashboard"), GET("/api/plan?group=funding")]);
    const b = S.meta.branding;
    const r = d.requests, inv = d.investments;
    const services = refs("service");
    const maxLoad = Math.max(1, ...Object.values(r.load_by_service).map((x) => x.remaining_hours));
    const teamItems = refs("team").map((t) => ({ label: t.code, color: t.color, value: (r.by_team_year[t.code] || {}).count || 0 }));
    const totalTeam = teamItems.reduce((s, i) => s + i.value, 0);
    const pct = inv.envelope ? Math.round((inv.planned / inv.envelope) * 100) : null;
    const chart = Charts.stackedBars({
      title: "Plan pluriannuel par financement",
      labels: plan.years.map(String),
      series: plan.rows.map((row) => ({ label: row.label, color: row.color, values: plan.years.map((y) => row.values[y].planned) })),
      line: { label: "Enveloppes", color: "var(--text)", values: plan.years.map((y) => plan.envelopes[y]) },
      height: 260,
    });
    return html`
      <section class="hero">
        <svg class="waves" viewBox="0 0 420 160" aria-hidden="true">
          ${[0, 1, 2, 3, 4].map((k) => raw(`<path d="M0 ${80 + k * 6} ${Array.from({ length: 22 }, (_, i) => `Q ${i * 20 + 10} ${80 + k * 6 + (i % 2 ? -1 : 1) * (40 - k * 7)} ${(i + 1) * 20} ${80 + k * 6}`).join(" ")}" fill="none" stroke="${esc(b.palette.spectrum[k % b.palette.spectrum.length])}" stroke-width="2"/>`))}
        </svg>
        <div class="eyebrow">${b.org_short} · ${b.org_parent}</div>
        <h1>${b.app_name}</h1>
        <p>${b.tagline}</p>
        <div class="teams">${refs("team", true).map((t) => html`<span class="chip" style="--c:${t.color}">${t.label}</span>`)}</div>
      </section>

      <div class="grid grid--kpi">
        <a class="card kpi" href="#/demandes?open=1" style="--kpi-c:var(--primary)"><div class="kpi__label">Demandes ouvertes</div><div class="kpi__value">${r.open}</div><div class="kpi__sub">dont ${r.new} nouvelle(s) à examiner</div></a>
        <a class="card kpi" href="#/demandes?open=1&sort=wanted" style="--kpi-c:var(--danger)"><div class="kpi__label">En retard</div><div class="kpi__value">${r.late}</div><div class="kpi__sub">date souhaitée dépassée</div></a>
        <div class="card kpi" style="--kpi-c:var(--ok)"><div class="kpi__label">Terminées ${d.year}</div><div class="kpi__value">${r.done_year}</div><div class="kpi__sub">${r.avg_lead_days === null ? "délai moyen —" : `délai moyen ${nf1.format(r.avg_lead_days)} j`}</div></div>
        <a class="card kpi" href="#/investissements?year=${d.year}" style="--kpi-c:var(--accent)"><div class="kpi__label">Plan ${d.year} (${inv.basis})</div><div class="kpi__value">${Charts.shortMoney(inv.planned)}</div><div class="kpi__sub">engagé ${money(inv.committed)}${pct !== null ? ` · ${pct} % de l'enveloppe` : ""}</div></a>
      </div>

      <div class="grid grid--3" style="margin-top:1rem">
        <div class="card">
          <div class="card__head"><h2>Plan pluriannuel d'investissement</h2><a class="right small" href="#/plan">Détail →</a></div>
          ${raw(chart)}
        </div>
        <div class="card">
          <div class="card__head"><h2>Demandes ${d.year} par équipe</h2></div>
          ${raw(Charts.donut(teamItems, String(totalTeam), "demandes"))}
        </div>
      </div>

      <div class="grid grid--2" style="margin-top:1rem">
        <div class="card">
          <div class="card__head"><h2>Charge restante par service</h2><span class="right muted small">heures estimées − passées</span></div>
          <div class="bars">
            ${services.map((s) => {
              const l = r.load_by_service[s.code] || { count: 0, remaining_hours: 0 };
              return html`<div class="bar"><span class="name">${s.label}</span><span class="track"><span class="fill" style="width:${(l.remaining_hours / maxLoad) * 100}%;background:${s.color}"></span></span><span class="small nowrap">${hours(l.remaining_hours)} · ${l.count} dem.</span></div>`;
            })}
          </div>
        </div>
        <div class="card card--flush">
          <div class="card__head"><h2>À traiter en priorité</h2><a class="right small" href="#/tableau">Suivi →</a></div>
          ${r.attention.length ? html`<div class="tablewrap"><table class="data"><tbody>
            ${r.attention.map((a) => html`<tr data-href="#/demandes/${a.id}"><td class="mono small nowrap">${a.ref}</td><td class="title">${a.title}</td><td>${chip("team", a.team_code, true)}</td><td>${prio(a.priority)}</td><td class="${a.is_late ? "late" : "muted"} nowrap">${fdate(a.date_wanted)}</td></tr>`)}
          </tbody></table></div>` : html`<div class="empty">Rien d'urgent. 👌</div>`}
        </div>
      </div>`;
  });

  // ---------------------------------------------------------------- demandes
  const REQ_FIELDS = () => [
    { name: "title", label: "Intitulé", required: true, full: true, placeholder: "Ex. : support de miroir pour enceinte à vide" },
    [
      { name: "team_code", label: "Équipe demandeuse", type: "select", required: true, options: optionsOf("team") },
      { name: "service_code", label: "Service / atelier", type: "select", required: true, options: optionsOf("service") },
      { name: "kind", label: "Type d'intervention", type: "select", required: true, options: enumList("request_kinds") },
    ],
    [
      { name: "requester", label: "Demandeur", required: true, list: "dl-people" },
      { name: "requester_email", label: "E-mail", type: "email" },
      { name: "priority", label: "Priorité", type: "select", required: true, noEmpty: true, options: enumList("priorities"), default: "normale" },
    ],
    { name: "description", label: "Description du besoin", type: "textarea", full: true, rows: 6, help: "Matériaux, dimensions, tolérances, plans disponibles, contraintes (vide, cryo, haute tension…)" },
    [
      { name: "date_wanted", label: "Date souhaitée", type: "date" },
      { name: "est_hours", label: "Heures estimées", type: "number", step: "0.5", min: 0 },
      { name: "material_cost", label: "Coût matière (€)", type: "number", step: "0.01", min: 0 },
      { name: "assignee", label: "Pris en charge par", list: "dl-people" },
    ],
  ];
  const REQ_NAMES = ["title", "team_code", "service_code", "kind", "requester", "requester_email", "priority", "description", "date_wanted", "est_hours", "material_cost", "assignee"];

  function peopleDatalist(items) {
    const names = new Set();
    items.forEach((i) => { ["requester", "assignee", "owner"].forEach((k) => i[k] && names.add(i[k])); });
    if (S.user) names.add(S.user);
    return html`<datalist id="dl-people">${[...names].sort().map((n) => html`<option value="${n}">`)}</datalist>`;
  }

  route(/^\/demandes\/nouvelle$/, "new-request", async () => {
    const all = await GET("/api/requests");
    after((m) => {
      const form = $("#reqform", m);
      if (S.user && !form.requester.value) form.requester.value = S.user;
      form.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const btn = $("button[type=submit]", form);
        btn.disabled = true;
        try {
          const r = await api("POST", "/api/requests", readForm(form, REQ_NAMES));
          toast(`Demande ${r.ref} enregistrée`);
          go(`#/demandes/${r.id}`);
        } catch (e) { showErrors(form, e.fields); fail(e); } finally { btn.disabled = false; }
      });
    });
    return html`
      <div class="pagehead"><div><div class="eyebrow">Atelier</div><h1>Nouvelle demande d'intervention</h1></div></div>
      <div class="card" style="max-width:980px">
        <form id="reqform" class="form" novalidate>
          ${formRows(REQ_FIELDS(), {})}
          ${peopleDatalist(all)}
          <div style="display:flex;gap:.5rem;justify-content:flex-end"><a class="btn" href="#/demandes">Annuler</a><button type="submit" class="btn btn--primary">Enregistrer la demande</button></div>
        </form>
      </div>`;
  });

  function reqFilterBar(f) {
    return html`<div class="toolbar" id="reqfilters">
      <input type="search" name="q" placeholder="Rechercher (titre, réf., personne)…" value="${f.q || ""}">
      <select name="status"><option value="">Tous statuts</option><option value="__open" ${raw(f.open === "1" ? "selected" : "")}>Ouvertes</option>
        ${enumList("request_statuses").map((s) => html`<option value="${s.code}" ${raw(f.status === s.code ? "selected" : "")}>${s.label}</option>`)}</select>
      <select name="team"><option value="">Toutes équipes</option>${refs("team").map((t) => html`<option value="${t.code}" ${raw(f.team === t.code ? "selected" : "")}>${t.label}</option>`)}</select>
      <select name="service"><option value="">Tous services</option>${refs("service").map((t) => html`<option value="${t.code}" ${raw(f.service === t.code ? "selected" : "")}>${t.label}</option>`)}</select>
      <select name="sort">
        ${[["recent", "Plus récentes"], ["priority", "Priorité"], ["wanted", "Date souhaitée"], ["ref", "Référence"]].map(([c, l]) => html`<option value="${c}" ${raw((f.sort || "recent") === c ? "selected" : "")}>${l}</option>`)}
      </select>
      <span class="spacer"></span>
      <a class="btn" href="/api/export/requests.csv">⤓ Export CSV</a>
    </div>`;
  }
  function bindFilters(container, key, base) {
    const el = $(container);
    if (!el) return;
    const apply = () => {
      const f = {};
      $$("input,select", el).forEach((i) => { if (i.value) f[i.name] = i.value; });
      if (f.status === "__open") { delete f.status; f.open = "1"; }
      S.filters[key] = f;
      const h = base + qs(f);
      if (location.hash !== h) history.replaceState(null, "", h);
      render();
    };
    let t;
    $$("select", el).forEach((s) => s.addEventListener("change", apply));
    $$("input[type=search]", el).forEach((s) => s.addEventListener("input", () => { clearTimeout(t); t = setTimeout(apply, 300); }));
  }

  route(/^\/demandes$/, "requests", async (_, params) => {
    const f = Object.keys(params).length ? params : S.filters.requests;
    S.filters.requests = f;
    const list = await GET("/api/requests" + qs(f));
    const tot = list.reduce((a, r) => ({ est: a.est + r.est_hours, spent: a.spent + r.spent_hours, cost: a.cost + r.cost }), { est: 0, spent: 0, cost: 0 });
    after(() => {
      bindFilters("#reqfilters", "requests", "#/demandes");
      const q = $("#reqfilters input[type=search]");
      if (f.q && q) { q.focus(); q.setSelectionRange(q.value.length, q.value.length); }
    });
    return html`
      <div class="pagehead"><div><div class="eyebrow">Atelier</div><h1>Demandes d'intervention</h1></div>
        <div class="pagehead__actions"><a class="btn btn--primary" href="#/demandes/nouvelle">＋ Nouvelle demande</a></div></div>
      ${reqFilterBar(f)}
      <div class="card card--flush">
        ${list.length ? html`<div class="tablewrap"><table class="data">
          <thead><tr><th>Réf.</th><th>Intitulé</th><th>Équipe</th><th>Service</th><th>Priorité</th><th>Statut</th><th>Souhaitée</th><th class="num">Heures</th><th class="num">Coût</th></tr></thead>
          <tbody>${list.map((r) => html`<tr data-href="#/demandes/${r.id}">
            <td class="mono small nowrap">${r.ref}</td>
            <td><div class="title">${r.title}</div><div class="small muted">${r.requester}${r.assignee ? " → " + r.assignee : ""}</div></td>
            <td>${chip("team", r.team_code, true)}</td>
            <td class="small">${refLabel("service", r.service_code)}</td>
            <td>${prio(r.priority)}</td><td>${reqStatus(r.status)}</td>
            <td class="nowrap ${r.is_late ? "late" : ""}">${fdate(r.date_wanted)}</td>
            <td class="num">${nf1.format(r.spent_hours)} / ${nf1.format(r.est_hours)}</td>
            <td class="num">${money(r.cost)}</td></tr>`)}</tbody>
          <tfoot><tr><td colspan="7">${list.length} demande(s)</td><td class="num">${nf1.format(tot.spent)} / ${nf1.format(tot.est)}</td><td class="num">${money(tot.cost)}</td></tr></tfoot>
        </table></div>` : html`<div class="empty"><strong>Aucune demande</strong>Modifiez les filtres ou <a href="#/demandes/nouvelle">créez une demande</a>.</div>`}
      </div>`;
  });

  async function changeReqStatus(r, to) {
    let comment = "";
    if (to === "refusee" || to === "annulee") {
      comment = await promptBox(to === "refusee" ? "Refuser la demande" : "Annuler la demande", "Motif", { required: true });
      if (comment === null) return null;
    }
    const out = await api("POST", `/api/requests/${r.id}/status`, { status: to, comment });
    toast(`${out.ref} : ${enumLabel("request_statuses", to)}`);
    return out;
  }

  route(/^\/demandes\/(\d+)$/, "requests", async ([id]) => {
    const r = await GET(`/api/requests/${id}`);
    const trans = S.meta.enums.request_transitions[r.status] || [];
    const pctH = r.est_hours ? Math.min(100, (r.spent_hours / r.est_hours) * 100) : 0;
    const over = r.est_hours && r.spent_hours > r.est_hours;
    after((m) => {
      $$("[data-status]", m).forEach((b) => b.addEventListener("click", async () => {
        try { if (await changeReqStatus(r, b.dataset.status)) render(); } catch (e) { fail(e); }
      }));
      $("#evform", m).addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const f = ev.target;
        const type = f.hours.value && Number(f.hours.value.replace(",", ".")) !== 0 ? "time" : "comment";
        try {
          await api("POST", `/api/requests/${r.id}/events`, { type, text: f.text.value, hours: f.hours.value || 0 });
          toast(type === "time" ? "Temps enregistré" : "Commentaire ajouté");
          render();
        } catch (e) { showErrors(f, e.fields); fail(e); }
      });
      $("#btn-edit", m).addEventListener("click", () => editRequest(r));
      $("#btn-del", m).addEventListener("click", async () => {
        if (await confirmBox("Supprimer la demande", `Supprimer définitivement ${r.ref} et son historique ?`, "Supprimer")) {
          try { await api("DELETE", `/api/requests/${r.id}`); toast("Demande supprimée"); go("#/demandes"); } catch (e) { fail(e); }
        }
      });
      $("#btn-inv", m).addEventListener("click", () => requestToInvestment(r));
    });
    return html`
      <div class="pagehead"><div><div class="eyebrow"><a href="#/demandes">Demandes</a> · <span class="mono">${r.ref}</span></div>
        <h1>${r.title}</h1>
        <div style="display:flex;gap:.5rem;align-items:center;flex-wrap:wrap">${reqStatus(r.status)} ${prio(r.priority)} ${chip("team", r.team_code)} ${r.is_late ? html`<span class="late small">⚠ en retard</span>` : ""}</div></div>
        <div class="pagehead__actions"><button class="btn" id="btn-edit">✎ Modifier</button><button class="btn btn--danger" id="btn-del">Supprimer</button></div></div>
      <div class="detail">
        <div class="grid">
          <div class="card"><div class="card__head"><h2>Avancement</h2></div>
            <div class="statusbar">
              ${trans.length ? trans.map((t) => html`<button class="btn btn--sm ${["terminee", "validee", "en_cours"].includes(t) ? "btn--primary" : ""} ${["refusee", "annulee"].includes(t) ? "btn--danger" : ""}" data-status="${t}">→ ${enumLabel("request_statuses", t)}</button>`) : html`<span class="muted">Aucune transition possible.</span>`}
            </div>
            <div style="margin-top:1rem">
              <div class="small muted" style="display:flex;justify-content:space-between"><span>Temps passé ${hours(r.spent_hours)} / estimé ${hours(r.est_hours)}</span><span>${r.est_hours ? Math.round((r.spent_hours / r.est_hours) * 100) + " %" : ""}</span></div>
              <div class="progress"><span class="${over ? "over" : ""}" style="width:${pctH}%"></span></div>
            </div>
          </div>
          <div class="card"><div class="card__head"><h2>Description</h2></div><div class="desc">${r.description || html`<span class="muted">Aucune description.</span>`}</div></div>
          <div class="card"><div class="card__head"><h2>Journal</h2></div>
            <form id="evform" class="form" novalidate style="margin-bottom:1.2rem">
              <div class="form__row" style="grid-template-columns:1fr 160px">
                <label class="field" data-field="text"><span>Commentaire / travail réalisé</span><input name="text" placeholder="Ex. : usinage de la bride, attente des plans…"><span class="err"></span></label>
                <label class="field" data-field="hours"><span>Heures (facultatif)</span><input name="hours" type="number" step="0.25" placeholder="0"><span class="err"></span></label>
              </div>
              <div style="display:flex;justify-content:flex-end"><button class="btn btn--primary btn--sm">Ajouter au journal</button></div>
            </form>
            <ul class="timeline">${[...r.events].reverse().map((e) => html`<li class="t-${e.type}"><div class="meta">${fdatetime(e.at)}${e.author ? " · " + e.author : ""}${e.type === "time" ? html` · <strong>${e.hours > 0 ? "+" : ""}${hours(e.hours)}</strong>` : ""}</div><div class="txt">${e.text}</div></li>`)}</ul>
          </div>
        </div>
        <div class="grid">
          <div class="card"><div class="card__head"><h2>Informations</h2></div>
            <dl class="props">
              <dt>Demandeur</dt><dd>${r.requester}${r.requester_email ? html`<br><a href="mailto:${r.requester_email}">${r.requester_email}</a>` : ""}</dd>
              <dt>Équipe</dt><dd>${refLabel("team", r.team_code)}</dd>
              <dt>Service</dt><dd>${refLabel("service", r.service_code)}</dd>
              <dt>Type</dt><dd>${enumLabel("request_kinds", r.kind)}</dd>
              <dt>Responsable</dt><dd>${r.assignee || "—"}</dd>
              <dt>Demandée le</dt><dd>${fdate(r.date_requested)}</dd>
              <dt>Souhaitée le</dt><dd class="${r.is_late ? "late" : ""}">${fdate(r.date_wanted)}</dd>
              ${r.date_done ? html`<dt>Terminée le</dt><dd>${fdate(r.date_done)}</dd>` : ""}
            </dl></div>
          <div class="card"><div class="card__head"><h2>Coût complet</h2></div>
            <dl class="props">
              <dt>Main d'œuvre</dt><dd>${hours(r.spent_hours)} × ${money2(S.meta.settings.hourly_rate)}</dd>
              <dt>Matière</dt><dd>${money2(r.material_cost)}</dd>
              <dt><strong>Total</strong></dt><dd><strong>${money2(r.cost)}</strong></dd>
            </dl></div>
          <div class="card"><div class="card__head"><h2>Plan d'investissement</h2></div>
            ${r.investments.length ? html`<ul class="linklist">${r.investments.map((i) => html`<li><a href="#/investissements/${i.id}">${i.ref}</a><span class="small">${i.title} · ${i.year}</span>${invStatus(i.status)}</li>`)}</ul>` : html`<p class="muted small">Cette demande révèle un besoin d'équipement ? Inscrivez-le au plan pluriannuel.</p>`}
            <button class="btn btn--accent btn--sm" id="btn-inv" style="margin-top:.75rem">＋ Inscrire au plan d'investissement</button>
          </div>
        </div>
      </div>`;
  });

  function editRequest(r) {
    const fields = REQ_FIELDS();
    // dans l'édition, les référentiels inactifs déjà utilisés restent sélectionnables
    fields[1][0].options = optionsOf("team", true, r.team_code);
    fields[1][1].options = optionsOf("service", true, r.service_code);
    fields.push([{ name: "spent_hours", label: "Heures passées (correction)", type: "number", step: "0.25", min: 0, help: "Normalement alimenté par le journal" }]);
    openModal({
      title: `Modifier ${r.ref}`, wide: true,
      body: html`<div class="form">${formRows(fields, r)}</div>`,
      actions: [{ label: "Enregistrer", run: async (f) => { await api("PUT", `/api/requests/${r.id}`, readForm(f, [...REQ_NAMES, "spent_hours"])); toast("Demande mise à jour"); render(); } }],
    });
  }

  // ---------------------------------------------------------------- kanban
  route(/^\/tableau$/, "board", async () => {
    const list = await GET("/api/requests?sort=priority");
    const cols = ["nouvelle", "validee", "en_cours", "en_attente", "terminee"];
    const cut = new Date(Date.now() - 30 * 864e5).toISOString().slice(0, 10);
    const byCol = Object.fromEntries(cols.map((c) => [c, list.filter((r) => r.status === c && (c !== "terminee" || (r.date_done || "") >= cut))]));
    after((m) => {
      let dragged = null;
      $$(".ticket", m).forEach((t) => {
        t.addEventListener("dragstart", (e) => { dragged = list.find((r) => r.id === Number(t.dataset.id)); e.dataTransfer.setData("text/plain", t.dataset.id); });
        t.addEventListener("click", () => go(`#/demandes/${t.dataset.id}`));
      });
      $$(".col", m).forEach((c) => {
        c.addEventListener("dragover", (e) => { e.preventDefault(); c.classList.add("dragover"); });
        c.addEventListener("dragleave", () => c.classList.remove("dragover"));
        c.addEventListener("drop", async (e) => {
          e.preventDefault(); c.classList.remove("dragover");
          if (!dragged || dragged.status === c.dataset.status) return;
          try { if (await changeReqStatus(dragged, c.dataset.status)) render(); } catch (err) { fail(err); }
        });
      });
    });
    return html`
      <div class="pagehead"><div><div class="eyebrow">Atelier</div><h1>Suivi par statut</h1><p class="muted small" style="margin:.2rem 0 0">Glissez une carte pour changer son statut. Terminées : 30 derniers jours.</p></div>
        <div class="pagehead__actions"><a class="btn btn--primary" href="#/demandes/nouvelle">＋ Nouvelle demande</a></div></div>
      <div class="board">${cols.map((c) => html`<section class="col" data-status="${c}">
        <div class="col__head">${reqStatus(c)}<span class="n">${byCol[c].length}</span></div>
        ${byCol[c].map((r) => html`<article class="ticket" draggable="true" data-id="${r.id}" style="--c:${refColor("team", r.team_code)}">
          <div class="ref">${r.ref}</div><div class="t">${r.title}</div>
          <div class="row">${chip("team", r.team_code, true)} ${prio(r.priority)} <span class="muted">${refLabel("service", r.service_code)}</span>
          ${r.date_wanted ? html`<span class="${r.is_late ? "late" : "muted"}">⏱ ${fdate(r.date_wanted)}</span>` : ""}</div></article>`)}
      </section>`)}</div>`;
  });

  // ---------------------------------------------------------- investissements
  const INV_FIELDS = (cur = {}) => {
    const y = S.meta.current_year;
    const years = [];
    for (let k = -2; k <= Math.max(8, S.meta.settings.plan_years_ahead + 3); k++) years.push({ code: y + k, label: String(y + k) });
    if (cur.year && !years.find((o) => o.code === cur.year)) years.push({ code: cur.year, label: String(cur.year) });
    return [
      { name: "title", label: "Intitulé de l'équipement", required: true, full: true },
      [
        { name: "year", label: "Année du plan", type: "select", required: true, noEmpty: true, options: years, default: y + 1 },
        { name: "category_code", label: "Catégorie", type: "select", required: true, options: optionsOf("category", true, cur.category_code) },
        { name: "funding_code", label: "Financement", type: "select", required: true, options: optionsOf("funding", true, cur.funding_code) },
        { name: "priority", label: "Priorité", type: "select", required: true, noEmpty: true, options: enumList("invest_priorities"), default: "P2" },
      ],
      [
        { name: "team_code", label: "Équipe bénéficiaire", type: "select", options: optionsOf("team", true, cur.team_code), emptyLabel: "— (mutualisé)" },
        { name: "service_code", label: "Service", type: "select", options: optionsOf("service", true, cur.service_code), emptyLabel: "—" },
        { name: "owner", label: "Porteur", list: "dl-people" },
      ],
      [
        { name: "quantity", label: "Quantité", type: "number", min: 1, step: 1, default: 1 },
        { name: "unit_price_ht", label: "Prix unitaire HT (€)", type: "number", min: 0, step: "0.01" },
        { name: "vat_rate", label: "TVA (%)", type: "number", min: 0, max: 100, step: "0.1", default: S.meta.settings.vat_rate },
        { name: "expected_date", label: "Date prévue", type: "date" },
      ],
      [
        { name: "supplier", label: "Fournisseur pressenti" },
        { name: "quote_ref", label: "Réf. devis" },
      ],
      { name: "justification", label: "Justification scientifique / technique", type: "textarea", full: true, rows: 5 },
    ];
  };
  const INV_NAMES = ["title", "year", "category_code", "funding_code", "priority", "team_code", "service_code", "owner", "quantity", "unit_price_ht", "vat_rate", "expected_date", "supplier", "quote_ref", "justification"];

  function amountPreview(form) {
    const el = $("#amountpreview", form);
    if (!el) return;
    const upd = () => {
      const q = Number(form.quantity.value || 1), pu = Number(String(form.unit_price_ht.value || 0).replace(",", ".")), v = Number(form.vat_rate.value || 0);
      const ht = q * pu;
      el.textContent = `Montant : ${money2(ht)} HT · ${money2(ht * (1 + v / 100))} TTC`;
    };
    ["quantity", "unit_price_ht", "vat_rate"].forEach((n) => form[n].addEventListener("input", upd));
    upd();
  }

  function investmentModal({ title, values = {}, submit, extra = "" }) {
    openModal({
      title, wide: true,
      body: html`<div class="form">${formRows(INV_FIELDS(values), values)}<div class="callout" id="amountpreview"></div>${raw(String(extra))}<datalist id="dl-people">${S.user ? html`<option value="${S.user}">` : ""}</datalist></div>`,
      onOpen: amountPreview,
      actions: [{ label: "Enregistrer", run: submit }],
    });
  }

  function requestToInvestment(r) {
    investmentModal({
      title: `Inscrire au plan — ${r.ref}`,
      values: { title: r.title, team_code: r.team_code, service_code: r.service_code, owner: r.requester, year: S.meta.current_year + 1,
        justification: `Besoin issu de la demande atelier ${r.ref} (${r.requester}).\n\n${r.description || ""}`.trim() },
      submit: async (f) => {
        const inv = await api("POST", `/api/requests/${r.id}/to-investment`, readForm(f, INV_NAMES));
        toast(`Ligne ${inv.ref} créée et liée`);
        render();
      },
    });
  }

  function invFilterBar(f) {
    const y = S.meta.current_year;
    const years = [];
    for (let k = -3; k <= S.meta.settings.plan_years_ahead + 2; k++) years.push(y + k);
    const sel = (name, label, items) => html`<select name="${name}"><option value="">${label}</option>${items.map((t) => html`<option value="${t.code}" ${raw(String(f[name]) === String(t.code) ? "selected" : "")}>${t.label}</option>`)}</select>`;
    return html`<div class="toolbar" id="invfilters">
      <input type="search" name="q" placeholder="Rechercher…" value="${f.q || ""}">
      ${sel("year", "Toutes années", years.map((v) => ({ code: v, label: String(v) })))}
      ${sel("status", "Tous statuts", enumList("invest_statuses"))}
      ${sel("team", "Toutes équipes", [{ code: "_none", label: "Mutualisé (sans équipe)" }, ...refs("team")])}
      ${sel("funding", "Tous financements", refs("funding"))}
      ${sel("category", "Toutes catégories", refs("category"))}
      <span class="spacer"></span>
      <a class="btn" href="/api/export/investments.csv">⤓ Export CSV</a>
    </div>`;
  }

  route(/^\/investissements$/, "investments", async (_, params) => {
    const f = Object.keys(params).length ? params : S.filters.investments;
    S.filters.investments = f;
    const list = await GET("/api/investments" + qs(f));
    const planned = list.filter((i) => i.is_planned);
    const sum = (arr, k) => arr.reduce((s, i) => s + i[k], 0);
    after((m) => {
      bindFilters("#invfilters", "investments", "#/investissements");
      $("#btn-newinv", m).addEventListener("click", () => investmentModal({
        title: "Nouvelle ligne d'investissement",
        values: { year: f.year ? Number(f.year) : S.meta.current_year + 1, owner: S.user },
        submit: async (form) => { const i = await api("POST", "/api/investments", readForm(form, INV_NAMES)); toast(`Ligne ${i.ref} créée`); render(); },
      }));
    });
    return html`
      <div class="pagehead"><div><div class="eyebrow">Investissements</div><h1>Lignes du plan</h1></div>
        <div class="pagehead__actions"><button class="btn btn--primary" id="btn-newinv">＋ Nouvelle ligne</button></div></div>
      ${invFilterBar(f)}
      <div class="card card--flush">
        ${list.length ? html`<div class="tablewrap"><table class="data">
          <thead><tr><th>Réf.</th><th>Année</th><th>Équipement</th><th>Équipe</th><th>Catégorie</th><th>Financement</th><th>Prio.</th><th>Statut</th><th class="num">Montant HT</th><th class="num">Montant TTC</th></tr></thead>
          <tbody>${list.map((i) => html`<tr data-href="#/investissements/${i.id}" style="${i.is_planned ? "" : "opacity:.6"}">
            <td class="mono small nowrap">${i.ref}</td><td>${i.year}</td>
            <td><div class="title">${i.title}</div><div class="small muted">${i.quantity > 1 ? i.quantity + " × " + money2(i.unit_price_ht) : ""} ${refLabel("service", i.service_code) !== "—" ? "· " + refLabel("service", i.service_code) : ""}</div></td>
            <td>${i.team_code ? chip("team", i.team_code, true) : html`<span class="muted small">mutualisé</span>`}</td>
            <td class="small">${refLabel("category", i.category_code)}</td>
            <td>${chip("funding", i.funding_code, true)}</td>
            <td>${iprio(i.priority)}</td><td>${invStatus(i.status)}</td>
            <td class="num">${money(i.amount_ht)}</td><td class="num">${money(i.amount_ttc)}</td></tr>`)}</tbody>
          <tfoot><tr><td colspan="8">${planned.length} ligne(s) au plan${list.length > planned.length ? ` · ${list.length - planned.length} reportée(s)/refusée(s) non comptées` : ""}</td>
            <td class="num">${money(sum(planned, "amount_ht"))}</td><td class="num">${money(sum(planned, "amount_ttc"))}</td></tr></tfoot>
        </table></div>` : html`<div class="empty"><strong>Aucune ligne</strong>Ajoutez une ligne, importez un tableur (Paramètres & données) ou inscrivez une demande d'atelier au plan.</div>`}
      </div>`;
  });

  route(/^\/investissements\/(\d+)$/, "investments", async ([id]) => {
    const [i, reqs] = await Promise.all([GET(`/api/investments/${id}`), GET("/api/requests")]);
    const linked = new Set(i.requests.map((r) => r.id));
    after((m) => {
      $("#btn-edit", m).addEventListener("click", () => investmentModal({
        title: `Modifier ${i.ref}`, values: i,
        submit: async (f) => { await api("PUT", `/api/investments/${i.id}`, readForm(f, INV_NAMES)); toast("Ligne mise à jour"); render(); },
      }));
      $("#btn-del", m).addEventListener("click", async () => {
        if (await confirmBox("Supprimer la ligne", `Supprimer définitivement ${i.ref} ? (préférez « Refusé » pour garder la trace)`, "Supprimer")) {
          try { await api("DELETE", `/api/investments/${i.id}`); toast("Ligne supprimée"); go("#/investissements"); } catch (e) { fail(e); }
        }
      });
      $("#btn-dup", m).addEventListener("click", async () => {
        try { const d = await api("POST", `/api/investments/${i.id}/duplicate`, {}); toast(`Copie ${d.ref} créée`); go(`#/investissements/${d.id}`); } catch (e) { fail(e); }
      });
      const pp = $("#btn-postpone", m);
      if (pp) pp.addEventListener("click", async () => {
        const c = await promptBox(`Reporter ${i.ref} à ${i.year + 1}`, "Motif du report (facultatif)");
        if (c === null) return;
        try { await api("POST", `/api/investments/${i.id}/postpone`, { years: 1, comment: c }); toast(`Reporté à ${i.year + 1}`); render(); } catch (e) { fail(e); }
      });
      $("#statusform", m).addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const to = ev.target.status.value;
        let comment = "";
        if (to === "refuse" || to === "reporte") {
          comment = await promptBox("Motif", "Motif (obligatoire)", { required: true });
          if (comment === null) return;
        }
        try { await api("POST", `/api/investments/${i.id}/status`, { status: to, comment }); toast("Statut mis à jour"); render(); } catch (e) { fail(e); }
      });
      $("#linkform", m).addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const v = Number(ev.target.request_id.value);
        if (!v) return;
        try { await api("POST", `/api/investments/${i.id}/links`, { request_id: v }); toast("Demande liée"); render(); } catch (e) { fail(e); }
      });
      $$("[data-unlink]", m).forEach((b) => b.addEventListener("click", async () => {
        try { await api("DELETE", `/api/investments/${i.id}/links/${b.dataset.unlink}`); toast("Lien retiré"); render(); } catch (e) { fail(e); }
      }));
    });
    return html`
      <div class="pagehead"><div><div class="eyebrow"><a href="#/investissements">Lignes du plan</a> · <span class="mono">${i.ref}</span></div>
        <h1>${i.title}</h1>
        <div style="display:flex;gap:.5rem;align-items:center;flex-wrap:wrap">${invStatus(i.status)} ${iprio(i.priority)} <span class="badge">${i.year}</span> ${i.team_code ? chip("team", i.team_code) : html`<span class="chip chip--plain">Mutualisé</span>`}</div></div>
        <div class="pagehead__actions">
          <button class="btn" id="btn-edit">✎ Modifier</button>
          ${["commande", "livre"].includes(i.status) ? "" : html`<button class="btn" id="btn-postpone">⇥ Reporter à ${i.year + 1}</button>`}
          <button class="btn" id="btn-dup">⧉ Dupliquer</button>
          <button class="btn btn--danger" id="btn-del">Supprimer</button></div></div>
      <div class="detail">
        <div class="grid">
          <div class="card"><div class="card__head"><h2>Décision</h2></div>
            <form id="statusform" class="toolbar" style="margin:0">
              <select name="status" style="max-width:260px">${enumList("invest_statuses").map((s) => html`<option value="${s.code}" ${raw(s.code === i.status ? "selected" : "")}>${s.label}</option>`)}</select>
              <button class="btn btn--primary">Mettre à jour le statut</button>
            </form></div>
          <div class="card"><div class="card__head"><h2>Justification</h2></div><div class="desc">${i.justification || html`<span class="muted">Non renseignée — à compléter avant l'arbitrage.</span>`}</div></div>
          <div class="card"><div class="card__head"><h2>Demandes d'atelier liées</h2></div>
            ${i.requests.length ? html`<ul class="linklist">${i.requests.map((r) => html`<li><a href="#/demandes/${r.id}">${r.ref}</a><span class="small">${r.title}</span>${reqStatus(r.status)}<button class="btn btn--ghost btn--sm x" data-unlink="${r.id}" title="Retirer le lien">✕</button></li>`)}</ul>` : html`<p class="muted small">Aucune. Lier les demandes qui motivent cet achat renforce la justification (charge, récurrence du besoin).</p>`}
            <form id="linkform" class="toolbar" style="margin:.8rem 0 0">
              <select name="request_id" style="max-width:420px"><option value="">Lier une demande…</option>${reqs.filter((r) => !linked.has(r.id)).map((r) => html`<option value="${r.id}">${r.ref} — ${r.title}</option>`)}</select>
              <button class="btn btn--sm">Lier</button></form></div>
          <div class="card"><div class="card__head"><h2>Historique</h2></div>
            <ul class="timeline">${[...i.events].reverse().map((e) => html`<li class="t-${e.type}"><div class="meta">${fdatetime(e.at)}${e.author ? " · " + e.author : ""}</div><div class="txt">${e.text}</div></li>`)}</ul></div>
        </div>
        <div class="grid">
          <div class="card"><div class="card__head"><h2>Montants</h2></div>
            <dl class="props">
              <dt>Quantité</dt><dd>${i.quantity}</dd>
              <dt>Prix unitaire</dt><dd>${money2(i.unit_price_ht)} HT</dd>
              <dt>Total HT</dt><dd>${money2(i.amount_ht)}</dd>
              <dt>TVA</dt><dd>${nf1.format(i.vat_rate)} %</dd>
              <dt><strong>Total TTC</strong></dt><dd><strong>${money2(i.amount_ttc)}</strong></dd>
            </dl><p class="small muted" style="margin:.6rem 0 0">Le plan est calculé en ${basis()} (modifiable dans Paramètres).</p></div>
          <div class="card"><div class="card__head"><h2>Informations</h2></div>
            <dl class="props">
              <dt>Catégorie</dt><dd>${refLabel("category", i.category_code)}</dd>
              <dt>Financement</dt><dd>${chip("funding", i.funding_code)}</dd>
              <dt>Équipe</dt><dd>${i.team_code ? refLabel("team", i.team_code) : "Mutualisé"}</dd>
              <dt>Service</dt><dd>${refLabel("service", i.service_code)}</dd>
              <dt>Porteur</dt><dd>${i.owner || "—"}</dd>
              <dt>Fournisseur</dt><dd>${i.supplier || "—"}</dd>
              <dt>Devis</dt><dd>${i.quote_ref || "—"}</dd>
              <dt>Date prévue</dt><dd>${fdate(i.expected_date)}</dd>
            </dl></div>
        </div>
      </div>`;
  });

  // -------------------------------------------------------- plan pluriannuel
  route(/^\/plan$/, "plan", async (_, params) => {
    const y = S.meta.current_year;
    const f = { from: y, to: y + S.meta.settings.plan_years_ahead, group: "category", ...S.filters.plan, ...params };
    S.filters.plan = f;
    const p = await GET("/api/plan" + qs(f));
    const groups = [["category", "Catégorie"], ["team", "Équipe"], ["funding", "Financement"], ["service", "Service"], ["priority", "Priorité"]];
    const filterKey = { category: "category", team: "team", funding: "funding", service: "service", priority: "priority" }[p.group];
    const chart = Charts.stackedBars({
      title: "Plan par année",
      labels: p.years.map(String),
      series: p.rows.map((r) => ({ label: r.label, color: r.color, values: p.years.map((yy) => r.values[yy].planned) })),
      line: { label: "Enveloppes", color: "var(--text)", values: p.years.map((yy) => p.envelopes[yy]) },
      height: 300,
    });
    const grand = p.years.reduce((s, yy) => s + p.totals[yy].planned, 0);
    after(() => {
      const el = $("#planfilters");
      el.addEventListener("change", () => {
        const nf = { from: el.from.value, to: el.to.value, group: el.group.value };
        S.filters.plan = nf;
        history.replaceState(null, "", "#/plan" + qs(nf));
        render();
      });
    });
    return html`
      <div class="pagehead"><div><div class="eyebrow">Investissements</div><h1>Plan pluriannuel d'investissement</h1>
        <p class="muted small" style="margin:.2rem 0 0">Montants ${p.basis} des lignes proposées, en arbitrage, validées, commandées et livrées. En vert : part engagée (validé → livré).</p></div>
        <div class="pagehead__actions"><button class="btn" data-print>⎙ Imprimer</button><a class="btn" href="/api/export/investments.csv${qs({ from: f.from, to: f.to })}">⤓ Export CSV</a></div></div>
      <form class="toolbar" id="planfilters">
        <label class="small muted">De</label><input type="number" name="from" value="${f.from}" min="2000" max="2100" style="width:100px">
        <label class="small muted">à</label><input type="number" name="to" value="${f.to}" min="2000" max="2100" style="width:100px">
        <label class="small muted" style="margin-left:.75rem">Regrouper par</label>
        <select name="group">${groups.map(([c, l]) => html`<option value="${c}" ${raw(c === p.group ? "selected" : "")}>${l}</option>`)}</select>
      </form>
      <div class="card">${raw(chart)}</div>
      <div class="card card--flush" style="margin-top:1rem">
        <div class="tablewrap"><table class="data plan">
          <thead><tr><th>${groups.find((g) => g[0] === p.group)[1]}</th>${p.years.map((yy) => html`<th class="num">${yy}</th>`)}<th class="num">Total</th></tr></thead>
          <tbody>
            ${p.rows.length ? p.rows.map((r) => html`<tr><td><span class="teamdot" style="background:${r.color}"></span>${r.label}</td>
              ${p.years.map((yy) => { const c = r.values[yy]; return html`<td class="cell">${c.planned ? html`<a href="#/investissements${qs({ year: yy, [filterKey]: r.code })}">${money(c.planned)}</a>${c.committed ? html`<span class="c">${money(c.committed)} engagé</span>` : ""}` : html`<span class="muted">—</span>`}</td>`; })}
              <td class="num"><strong>${money(r.total)}</strong></td></tr>`) : html`<tr><td colspan="${p.years.length + 2}" class="empty">Aucune ligne sur cette période.</td></tr>`}
          </tbody>
          <tfoot>
            <tr><td>Total prévu</td>${p.years.map((yy) => html`<td class="num">${money(p.totals[yy].planned)}</td>`)}<td class="num">${money(grand)}</td></tr>
            <tr><td>dont engagé</td>${p.years.map((yy) => html`<td class="num">${money(p.totals[yy].committed)}</td>`)}<td class="num">${money(p.years.reduce((s, yy) => s + p.totals[yy].committed, 0))}</td></tr>
            <tr><td>Enveloppes</td>${p.years.map((yy) => html`<td class="num">${p.envelopes[yy] ? money(p.envelopes[yy]) : "—"}</td>`)}<td class="num">${money(p.years.reduce((s, yy) => s + p.envelopes[yy], 0))}</td></tr>
            <tr><td>Solde (enveloppe − prévu)</td>${p.years.map((yy) => { const d = p.envelopes[yy] - p.totals[yy].planned; return html`<td class="num ${d < 0 ? "over" : ""}">${p.envelopes[yy] ? money(d) : "—"}</td>`; })}<td></td></tr>
          </tfoot>
        </table></div>
      </div>`;
  });

  // -------------------------------------------------------------- enveloppes
  route(/^\/enveloppes$/, "budgets", async (_, params) => {
    const y = S.meta.current_year;
    const f = { from: params.from || y, to: params.to || y + S.meta.settings.plan_years_ahead };
    const b = await GET("/api/budgets" + qs(f));
    after((m) => {
      $("#budgetform", m).addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const items = $$("input[data-year]", ev.target).map((inp) => ({ year: Number(inp.dataset.year), funding_code: inp.dataset.funding, amount: inp.value || 0 }));
        try { await api("PUT", "/api/budgets", { items }); toast("Enveloppes enregistrées"); render(); } catch (e) { fail(e); }
      });
      $("#budgetrange", m).addEventListener("change", (ev) => {
        const fm = ev.currentTarget;
        go("#/enveloppes" + qs({ from: fm.from.value, to: fm.to.value }));
      });
    });
    return html`
      <div class="pagehead"><div><div class="eyebrow">Investissements</div><h1>Enveloppes budgétaires</h1>
        <p class="muted small" style="margin:.2rem 0 0">Saisissez le montant ${b.basis} attendu par financeur et par année ; l'application calcule le reste à programmer.</p></div></div>
      <form class="toolbar" id="budgetrange">
        <label class="small muted">De</label><input type="number" name="from" value="${f.from}" style="width:100px">
        <label class="small muted">à</label><input type="number" name="to" value="${f.to}" style="width:100px">
      </form>
      <form id="budgetform" class="card card--flush">
        <div class="tablewrap"><table class="data plan">
          <thead><tr><th>Financement</th>${b.years.map((yy) => html`<th class="num">${yy}</th>`)}</tr></thead>
          <tbody>${b.fundings.map((fu) => html`<tr>
            <td><span class="teamdot" style="background:${fu.color}"></span>${fu.label}${fu.active ? "" : html` <span class="muted small">(inactif)</span>`}</td>
            ${b.years.map((yy) => { const c = fu.years[yy]; return html`<td class="cell" style="min-width:150px">
              <input type="number" min="0" step="100" data-year="${yy}" data-funding="${fu.code}" value="${c.envelope || ""}" placeholder="0" style="text-align:right" ${raw(fu.active ? "" : "disabled")}>
              <span class="small muted" style="display:block;margin-top:.25rem">prévu ${money(c.planned)}</span>
              ${c.envelope || c.planned ? html`<span class="small ${c.remaining < 0 ? "over" : "muted"}" style="display:block">reste ${money(c.remaining)}</span>` : ""}
            </td>`; })}</tr>`)}</tbody>
        </table></div>
        <div class="modal__foot"><button class="btn btn--primary">Enregistrer les enveloppes</button></div>
      </form>`;
  });

  // -------------------------------------------------------------- paramètres
  route(/^\/parametres$/, "settings", async () => {
    S.meta = await GET("/api/meta");
    const s = S.meta.settings;
    const kinds = S.meta.enums.ref_kinds;
    after((m) => {
      $("#setform", m).addEventListener("submit", async (ev) => {
        ev.preventDefault();
        try {
          await api("PUT", "/api/settings", readForm(ev.target, ["hourly_rate", "vat_rate", "plan_years_ahead", "amount_basis"]));
          S.meta = null; toast("Paramètres enregistrés"); render();
        } catch (e) { showErrors(ev.target, e.fields); fail(e); }
      });
      $$("[data-refsave]", m).forEach((b) => b.addEventListener("click", async () => {
        const tr = b.closest("tr");
        try {
          await api("PUT", `/api/refs/${b.dataset.refsave}`, { label: $("[name=label]", tr).value, color: $("[name=color]", tr).value, active: $("[name=active]", tr).checked });
          S.meta = null; toast("Enregistré"); render();
        } catch (e) { fail(e); }
      }));
      $$("[data-refdel]", m).forEach((b) => b.addEventListener("click", async () => {
        if (!(await confirmBox("Supprimer", "Supprimer cet élément du référentiel ?", "Supprimer"))) return;
        try { await api("DELETE", `/api/refs/${b.dataset.refdel}`); S.meta = null; toast("Supprimé"); render(); } catch (e) { fail(e); }
      }));
      $$("form[data-refadd]", m).forEach((fm) => fm.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        try {
          await api("POST", "/api/refs", { kind: fm.dataset.refadd, code: fm.code.value, label: fm.label.value, color: fm.color.value });
          S.meta = null; toast("Ajouté"); render();
        } catch (e) { showErrors(fm, e.fields); fail(e); }
      }));
      // import CSV du plan : prévisualisation puis import
      const imp = $("#importform", m);
      imp.addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const file = imp.file.files[0];
        if (!file) { toast("Choisissez un fichier CSV", true); return; }
        const fd = () => { const d = new FormData(); d.append("file", file); return d; };
        const out = $("#importresult", m);
        try {
          const dry = await api("POST", "/api/import/investments?dry_run=1", fd());
          if (dry.errors.length) {
            out.innerHTML = String(html`<div class="callout danger"><strong>${dry.errors.length} ligne(s) en erreur — rien n'a été importé.</strong><ul>${dry.errors.map((e) => html`<li>Ligne ${e.line} : ${Object.entries(e.fields).map(([k, v]) => `${k} → ${v}`).join(" ; ")}</li>`)}</ul></div>`);
            return;
          }
          if (!(await confirmBox("Importer", `${dry.valid} ligne(s) valides. Les ajouter au plan ?`, "Importer", "btn--primary"))) return;
          const res = await api("POST", "/api/import/investments", fd());
          out.innerHTML = String(html`<div class="callout"><strong>${res.count} ligne(s) importée(s).</strong> <a href="#/investissements">Voir les lignes</a></div>`);
          imp.reset();
        } catch (e) {
          if (e.data && e.data.errors) out.innerHTML = String(html`<div class="callout danger">${e.message}</div>`);
          fail(e);
        }
      });
      $("#restoreform", m).addEventListener("submit", async (ev) => {
        ev.preventDefault();
        const file = ev.target.file.files[0];
        if (!file) { toast("Choisissez un fichier de sauvegarde", true); return; }
        if (!(await confirmBox("Restaurer une sauvegarde", "Toutes les données actuelles seront REMPLACÉES par celles de la sauvegarde. Continuer ?", "Restaurer"))) return;
        const d = new FormData(); d.append("file", file);
        try { await api("POST", "/api/import/backup", d); S.meta = null; toast("Sauvegarde restaurée"); go("#/"); } catch (e) { fail(e); }
      });
    });
    return html`
      <div class="pagehead"><div><div class="eyebrow">Administration</div><h1>Paramètres & données</h1></div></div>
      <div class="grid grid--2">
        <div class="card"><div class="card__head"><h2>Paramètres de calcul</h2></div>
          <form id="setform" class="form" novalidate>
            <div class="form__row">
              ${fieldHTML({ name: "hourly_rate", label: "Taux horaire atelier (€/h)", type: "number", step: "0.01", min: 0, help: "Sert au coût complet des demandes" }, s)}
              ${fieldHTML({ name: "vat_rate", label: "TVA par défaut (%)", type: "number", step: "0.1", min: 0 }, s)}
            </div>
            <div class="form__row">
              ${fieldHTML({ name: "plan_years_ahead", label: "Horizon du plan (années)", type: "number", min: 1, max: 15, step: 1 }, s)}
              ${fieldHTML({ name: "amount_basis", label: "Montants du plan en", type: "select", required: true, noEmpty: true, options: [{ code: "TTC", label: "TTC" }, { code: "HT", label: "HT" }] }, s)}
            </div>
            <div><button class="btn btn--primary">Enregistrer</button></div>
          </form></div>
        <div class="card"><div class="card__head"><h2>Exports & sauvegarde</h2></div>
          <p class="small muted">CSV au format tableur français (séparateur « ; », UTF-8), ouvrable directement dans Excel ou LibreOffice.</p>
          <div class="toolbar">
            <a class="btn" href="/api/export/requests.csv">⤓ Demandes (CSV)</a>
            <a class="btn" href="/api/export/investments.csv">⤓ Plan d'investissement (CSV)</a>
            <a class="btn btn--primary" href="/api/export/backup.json">⤓ Sauvegarde complète (JSON)</a>
          </div>
          <form id="restoreform" class="toolbar" style="margin-top:.5rem">
            <input type="file" name="file" accept=".json,application/json" style="max-width:320px">
            <button class="btn btn--danger">Restaurer…</button>
          </form>
        </div>
      </div>
      <div class="card" style="margin-top:1rem"><div class="card__head"><h2>Importer un plan d'investissement (CSV)</h2></div>
        <p class="small muted">Accepte l'export de l'application ou un tableur simple. Colonnes obligatoires : <strong>Année</strong>, <strong>Intitulé</strong>, <strong>Catégorie</strong>, <strong>Financement</strong>. Facultatives : Équipe, Service, Quantité, Prix unitaire HT <em>ou</em> Montant HT <em>ou</em> Montant TTC, TVA %, Priorité (P1/P2/P3), Statut, Porteur, Fournisseur, Devis, Date prévue, Justification. Équipes, catégories et financements sont reconnus par code ou par libellé. Le fichier est d'abord vérifié : rien n'est importé s'il reste une erreur.</p>
        <form id="importform" class="toolbar"><input type="file" name="file" accept=".csv,text/csv" style="max-width:320px"><button class="btn btn--primary">Vérifier puis importer</button></form>
        <div id="importresult"></div>
      </div>
      <h2 style="margin:1.6rem 0 .8rem">Référentiels</h2>
      <p class="muted small" style="margin-top:-.4rem">Initialisés depuis le fichier de configuration de l'instance. Un élément utilisé ne peut pas être supprimé : désactivez-le (il reste visible dans l'historique mais n'est plus proposé).</p>
      <div class="grid grid--refs">
        ${Object.entries(kinds).map(([k, label]) => html`<div class="card card--flush"><div class="card__head"><h2>${label}</h2></div>
          <div class="tablewrap"><table class="data plan reftable"><thead><tr><th>Code</th><th>Libellé</th><th>Couleur</th><th>Actif</th><th></th></tr></thead><tbody>
          ${refs(k).map((r) => html`<tr><td class="mono small">${r.code}</td><td><input name="label" value="${r.label}"></td>
            <td><input type="color" name="color" value="${r.color}"></td><td><input type="checkbox" name="active" ${raw(r.active ? "checked" : "")}></td>
            <td class="nowrap"><button class="btn btn--sm" data-refsave="${r.id}">✓</button> <button class="btn btn--sm btn--ghost" data-refdel="${r.id}" title="Supprimer">✕</button></td></tr>`)}
          </tbody></table></div>
          <form class="toolbar" data-refadd="${k}" style="padding:.8rem 1rem;margin:0" novalidate>
            <label class="field" data-field="code" style="width:110px"><input name="code" placeholder="CODE" maxlength="20"><span class="err"></span></label>
            <label class="field" data-field="label" style="flex:1;min-width:160px"><input name="label" placeholder="Libellé"><span class="err"></span></label>
            <input type="color" name="color" value="#5c6b80">
            <button class="btn btn--sm">＋ Ajouter</button>
          </form></div>`)}
      </div>`;
  });

  // ------------------------------------------------------------------- aide
  route(/^\/aide$/, "help", async () => html`
    <div class="pagehead"><div><div class="eyebrow">Aide</div><h1>Mode d'emploi</h1></div></div>
    <div class="grid grid--2">
      <div class="card"><h2>Demandes d'atelier</h2>
        <ol>
          <li><strong>Créer</strong> une demande : équipe, service, type, description du besoin, date souhaitée.</li>
          <li>Le service la <strong>valide</strong> (ou la refuse avec motif), l'assigne, estime les heures.</li>
          <li>En cours de réalisation, on alimente le <strong>journal</strong> (commentaires + heures passées).</li>
          <li>À la clôture, le <strong>coût complet</strong> = heures × taux horaire + matière est calculé.</li>
        </ol>
        <p class="small muted">Le « Suivi par statut » permet de faire glisser les cartes d'une colonne à l'autre. Les transitions incohérentes (ex. nouvelle → terminée) sont bloquées.</p></div>
      <div class="card"><h2>Plan pluriannuel d'investissement</h2>
        <ul>
          <li>Chaque <strong>ligne</strong> = un équipement, une année, une catégorie, un financement, un montant.</li>
          <li>Cycle : proposé → en arbitrage → validé → commandé → livré (ou reporté / refusé, avec motif).</li>
          <li><strong>Reporter</strong> décale la ligne à l'année suivante en gardant la trace.</li>
          <li>Les <strong>enveloppes</strong> par financeur donnent le reste à programmer par année.</li>
          <li>Une demande d'atelier peut être <strong>inscrite au plan</strong> : la ligne créée y reste liée (justification du besoin).</li>
        </ul></div>
      <div class="card"><h2>Votre nom</h2><p>Cliquez sur l'icône utilisateur en haut à droite pour indiquer votre nom : il est enregistré dans l'historique de chaque action. Il est stocké uniquement dans votre navigateur.</p></div>
      <div class="card"><h2>Données</h2><p>Base SQLite locale (un seul fichier). Pensez à télécharger régulièrement une <a href="#/parametres">sauvegarde complète</a>. Les exports CSV s'ouvrent dans Excel / LibreOffice.</p></div>
    </div>`);

  // --------------------------------------------------------------- global UI
  document.addEventListener("submit", (e) => {
    if (e.target.id === "planfilters" || e.target.id === "budgetrange") e.preventDefault();
  });
  document.addEventListener("click", (e) => {
    if (e.target.closest("[data-print]")) window.print();
    if (e.target.closest("[data-reload]")) { e.preventDefault(); location.reload(); }
    const tr = e.target.closest("tr[data-href]");
    if (tr && !e.target.closest("a,button,input,select")) go(tr.dataset.href);
  });
  $("#navtoggle").addEventListener("click", () => {
    const n = $("#sidenav");
    n.classList.toggle("open");
    $("#navtoggle").setAttribute("aria-expanded", n.classList.contains("open"));
  });
  $("#themebtn").addEventListener("click", () => {
    const cur = document.documentElement.dataset.theme || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
    const next = cur === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    localStorage.setItem("atelier.theme", next);
  });
  const setUserLabel = () => { $("#username").textContent = S.user || "Votre nom ?"; };
  $("#userbtn").addEventListener("click", async () => {
    const v = await promptBox("Votre nom", "Nom affiché dans l'historique des actions (ex. : C. Martin)", { value: S.user });
    if (v === null) return;
    S.user = v.slice(0, 100);
    localStorage.setItem("atelier.user", S.user);
    setUserLabel();
    toast("Nom enregistré");
  });
  setUserLabel();
  window.addEventListener("hashchange", render);
  render();
})();
