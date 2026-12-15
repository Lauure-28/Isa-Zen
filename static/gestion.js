/* ===== Isa-Zen : la gestion des vidéos (chargée seulement après le code secret) =====
   Même fonctionnement que Grand Écart :
   - coller un lien YouTube (vidéo, playlist ou chaîne) pour ajouter des vidéos ;
   - suivre une playlist : ses nouvelles vidéos sont proposées toutes seules ;
   - « Autres vidéos » : les vidéos de la chaîne du créateur pas encore sur le site ;
   - ranger : renommer, déplacer, supprimer.
*/
(() => {
  "use strict";

  // ---------- Petits outils ----------
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const pluriel = (n, mot) => `${n} ${mot}${n > 1 ? "s" : ""}`;
  const duree = (s) => {
    if (!s) return "";
    const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = String(s % 60).padStart(2, "0");
    return h ? `${h}:${String(m).padStart(2, "0")}:${sec}` : `${m}:${sec}`;
  };
  const image = (id) => `https://i.ytimg.com/vi/${encodeURIComponent(id)}/mqdefault.jpg`;
  const lireSession = (cle) => { try { return sessionStorage.getItem(cle); } catch { return null; } };
  const ecrireSession = (cle, val) => { try { val == null ? sessionStorage.removeItem(cle) : sessionStorage.setItem(cle, val); } catch { /* rien */ } };

  async function api(chemin, donnees) {
    const options = donnees === undefined ? {} : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(donnees),
    };
    let r;
    try { r = await fetch(chemin, options); } catch { throw new Error("Pas de connexion internet ?"); }
    let json = {};
    try { json = await r.json(); } catch { /* page d'erreur */ }
    if (!r.ok) throw new Error(json.erreur || "Oups, quelque chose n'a pas marché. Réessaie.");
    return json;
  }

  let minuterieToast;
  function toast(texte) {
    let t = $("#toast-g");
    if (!t) { t = document.createElement("div"); t.id = "toast-g"; t.className = "toast-g"; document.body.appendChild(t); }
    t.textContent = texte; t.hidden = false;
    clearTimeout(minuterieToast);
    minuterieToast = setTimeout(() => (t.hidden = true), 4000);
  }

  // Recharge la page en revenant au même endroit, avec un petit message
  function recharger(message, lieu, rouvrirAutres) {
    if (message) ecrireSession("iz-toast", message);
    if (rouvrirAutres) ecrireSession("iz-autres", String(rouvrirAutres));
    if (lieu !== undefined) history.replaceState(null, "", location.pathname + lieu);
    location.reload();
  }

  const Z = () => window.IsaZen;
  const etat = () => (Z() ? Z().etat() : { vue: "accueil" });
  const personnes = () => Z().personnes();
  const trouver = (pid) => Z().trouver(pid);

  // ---------- Les données de gestion ----------
  let modeRanger = false;
  const autres = {};          // pid -> {videos, fin, pages, chaine_connue, probleme, nb_ignorees}
  const enCours = new Set();  // pid en train d'être vérifiés

  async function chargerAutres(pid, options = {}) {
    const pages = options.pages || (autres[pid] && autres[pid].pages) || 1;
    if (autres[pid] && !options.forcer && !options.pages) return autres[pid];
    enCours.add(pid);
    try {
      const r = await api(`/api/autres/${pid}?pages=${pages}${options.forcer ? "&forcer=1" : ""}`);
      autres[pid] = { ...r, pages };
      const p = trouver(pid);
      if (p && r.personne) Object.assign(p, { chaine_id: r.personne.chaine_id, chaine_url: r.personne.chaine_url });
    } finally {
      enCours.delete(pid);
    }
    majBadge(pid);
    return autres[pid];
  }

  function majBadge(pid) {
    const n = autres[pid] ? autres[pid].videos.length : 0;
    const b = $(`.menu-auteur[data-pid="${pid}"] .nouveaux`);
    if (b) { b.textContent = n; b.hidden = !n; }
    if (etat().vue === "auteur" && etat().pid === pid) rendreBarre();
  }

  // Vérifie tous les créateurs, l'un après l'autre, sans gêner
  async function verifierTout() {
    for (const p of personnes()) {
      if (autres[p.id]) continue;
      try { await chargerAutres(p.id); } catch { /* on passe au suivant */ }
    }
  }

  // ---------- La barre de gestion, sur la page d'un créateur ----------
  function rendreBarre() {
    const zone = $("#zone-gestion");
    if (!zone) return;
    const e = etat();
    if (e.vue !== "auteur") { zone.innerHTML = ""; return; }
    const p = trouver(e.pid);
    if (!p) { zone.innerHTML = ""; return; }
    const c = e.cid ? p.categories.find((x) => x.id === e.cid) : null;
    const a = autres[p.id];
    const nbAutres = a ? a.videos.length : null;
    const autresOuvert = !$("#zone-autres").hidden;
    zone.innerHTML = `<span class="etiquette-gestion">Gestion</span>
      <button type="button" class="bouton-g plein" data-g="ajouter">➕ Ajouter</button>
      <button type="button" class="bouton-g${autresOuvert ? " actif" : ""}" data-g="autres">🔔 Autres vidéos
        ${nbAutres === null ? (enCours.has(p.id) ? `<span class="menu-nb">…</span>` : "") : `<span class="menu-nb">${nbAutres}</span>`}</button>
      <button type="button" class="bouton-g${modeRanger ? " actif" : ""}" data-g="ranger">🗑 ${modeRanger ? "Fini de ranger" : "Ranger / supprimer"}</button>
      <details class="menu-g"><summary class="bouton-g">⚙️ ${esc(p.nom)}</summary><div>
        <p class="info">${p.chaine_url ? `Chaîne : ${esc(p.chaine_url)}` : "Chaîne YouTube pas encore connue"}</p>
        <button type="button" data-personne="renommer">✏️ Renommer</button>
        <button type="button" data-personne="chaine">📺 Indiquer sa chaîne YouTube</button>
        <button type="button" data-personne="supprimer" class="danger">🗑 Retirer ce créateur du site</button>
      </div></details>
      ${c ? `<details class="menu-g"><summary class="bouton-g">⚙️ Catégorie</summary><div>
        <p class="info">${c.suivie ? "🔁 Playlist suivie : ses nouvelles vidéos sont proposées" : (c.playlist_id ? "Playlist plus suivie" : "Catégorie faite à la main")}</p>
        <button type="button" data-categorie="renommer">✏️ Renommer « ${esc(c.nom)} »</button>
        ${c.suivie ? `<button type="button" data-categorie="arreter">⏹ Ne plus suivre la playlist</button>` : ""}
        <button type="button" data-categorie="supprimer" class="danger">🗑 Supprimer la catégorie</button>
      </div></details>` : ""}`;
  }

  // ---------- « Ranger » : sous chaque vignette ----------
  function decorer(div, v) {
    const e = etat();
    if (!modeRanger || e.vue !== "auteur") return;
    const p = trouver(e.pid);
    const barre = document.createElement("div");
    barre.className = "ranger-video";
    div.classList.add("en-rangement");
    if (e.cid && v.n) {
      const options = p.categories.filter((c) => c.id !== e.cid)
        .map((c) => `<option value="${c.id}">${esc(c.nom)}</option>`).join("");
      barre.innerHTML = (options ? `<select data-deplacer="${v.n}" aria-label="Déplacer"><option value="">↔️ Déplacer vers…</option>${options}</select>` : "") +
        `<button type="button" data-supprimer-video="${v.n}" title="Retirer de cette catégorie">🗑</button>`;
    } else {
      barre.innerHTML = `<span style="flex:1;font-size:.75rem;color:var(--sage-deep)">Retirer du site</span>
        <button type="button" data-retirer="${esc(v.id)}" title="Retirer du site">🗑</button>`;
    }
    div.appendChild(barre);
  }

  // ---------- « Autres vidéos » ----------
  const grille = () => $("#grille-videos");
  function montrerAutres(oui) {
    $("#zone-autres").hidden = !oui;
    grille().style.display = oui ? "none" : "";
    const rech = $(".recherche"); if (rech) rech.style.display = oui ? "none" : "";
    if (oui) { $("#voir-plus").hidden = true; $("#vue-vide").hidden = true; }
  }

  async function ouvrirAutres(pid) {
    montrerAutres(true);
    rendreBarre();
    const zone = $("#zone-autres");
    if (!autres[pid]) zone.innerHTML = `<p class="message-g">🔎 Je regarde sa chaîne YouTube… (quelques secondes)</p>`;
    try {
      await chargerAutres(pid);
      rendreAutres(pid);
    } catch (e) {
      zone.innerHTML = `<p class="message-g erreur">❌ ${esc(e.message)}</p>`;
    }
  }

  function choixCategories(p) {
    return `<option value="">Ranger dans : choisir…</option>
      ${p.categories.map((c) => `<option value="${c.id}">${esc(c.nom)}</option>`).join("")}
      <option value="nouvelle">➕ Nouvelle catégorie…</option>`;
  }

  // Où ranger une vidéo : sa catégorie (id), une nouvelle catégorie pour sa playlist ("pl:ID"), ou "" (à choisir)
  function cleDe(v) {
    if (v.categorie_id) return String(v.categorie_id);
    if (v.proposee && v.proposee.categorie_id) return String(v.proposee.categorie_id);
    if (v.proposee && v.proposee.playlist_id) return "pl:" + v.proposee.playlist_id;
    return "";
  }

  function nouvellesPlaylists(a) {
    const m = new Map();
    a.videos.forEach((v) => { if (v.proposee && v.proposee.playlist_id) m.set(v.proposee.playlist_id, v.proposee.nouvelle); });
    return m;
  }

  function optionsDestination(p, a, cle) {
    const nouv = nouvellesPlaylists(a);
    return `<option value=""${cle ? "" : " selected"}>❔ Catégorie à choisir</option>` +
      p.categories.map((c) => `<option value="${c.id}"${cle === String(c.id) ? " selected" : ""}>${esc(c.nom)}</option>`).join("") +
      [...nouv].map(([id, titre]) => `<option value="pl:${esc(id)}"${cle === "pl:" + id ? " selected" : ""}>➕ Nouvelle : ${esc(titre)}</option>`).join("");
  }

  function groupesAutres(p, a) {
    const nouv = nouvellesPlaylists(a);
    const groupes = new Map();
    for (const v of a.videos) {
      const cle = cleDe(v);
      if (!groupes.has(cle)) groupes.set(cle, []);
      groupes.get(cle).push(v);
    }
    const ordre = [...p.categories.map((c) => String(c.id)), ...[...nouv.keys()].map((id) => "pl:" + id), ""];
    return ordre.filter((cle) => groupes.has(cle)).map((cle) => {
      const c = p.categories.find((x) => String(x.id) === cle);
      return {
        cle,
        videos: groupes.get(cle),
        titre: c ? c.nom : cle ? `➕ Nouvelle catégorie : ${nouv.get(cle.slice(3))}` : "❔ Pas de playlist sur YouTube",
        aide: c ? "" : cle ? "sera créée d'après sa playlist YouTube" : "choisis leur catégorie sous chaque vidéo",
      };
    });
  }

  function rendreAutres(pid) {
    const zone = $("#zone-autres");
    if (zone.hidden || etat().pid !== pid) return;
    const p = trouver(pid);
    const a = autres[pid];
    let html = "";
    if (!a.chaine_connue) {
      html += `<div class="encart-g">
        Je ne connais pas encore la chaîne YouTube de <b>${esc(p.nom)}</b>. Colle le lien de sa chaîne (ou d'une de ses vidéos) :
        <form data-form-chaine><input type="url" placeholder="https://www.youtube.com/@…" required><button class="bouton-g plein">C'est sa chaîne</button></form>
      </div>`;
    }
    if (a.probleme) html += `<p class="message-g erreur">${esc(a.probleme)}</p>`;
    if (a.videos.length) {
      html += `<div class="barre-choix">
        <label><input type="checkbox" id="tout-cocher"> Tout cocher</label>
        <span id="nb-cochees" style="font-size:.82rem">0 cochée</span>
        <select id="cat-cible" aria-label="Catégorie">
          <option value="" selected>📂 Chacune dans sa catégorie</option>
          <optgroup label="Tout mettre dans…">${p.categories.map((c) => `<option value="${c.id}">${esc(c.nom)}</option>`).join("")}
          <option value="nouvelle">➕ Nouvelle catégorie…</option></optgroup>
        </select>
        <input type="text" id="cat-nouvelle" placeholder="Nom de la nouvelle catégorie" hidden>
        <button type="button" class="bouton-g plein" id="ajouter-cochees" disabled>➕ Ajouter</button>
        <button type="button" class="bouton-g" id="masquer-cochees" disabled title="Elles ne seront plus proposées">🙈 Pas intéressée</button>
      </div>
      <p class="aide-g">${pluriel(a.videos.length, "vidéo")} de ${esc(p.nom)} ${a.videos.length > 1 ? "ne sont" : "n'est"} pas encore sur le site.
        Coche celles à garder : elles sont déjà regroupées dans la catégorie qui correspond à leur playlist sur YouTube.
        Tu peux changer la catégorie sous chaque vidéo.</p>
      ${groupesAutres(p, a).map((g) => `<section class="groupe-autres">
        <h3 class="titre-groupe"><label><input type="checkbox" data-coche-groupe> ${esc(g.titre)}</label>
          <span>${pluriel(g.videos.length, "vidéo")}${g.aide ? ` · ${g.aide}` : ""}</span></h3>
        <div class="grille-videos">${g.videos.map((v) => `<div class="vignette-video carte-autre">
          <label class="carte-coche">
            <input type="checkbox" data-coche="${esc(v.id)}"${v.categorie_id ? " checked" : ""}>
            <span class="vignette-image"><img src="${image(v.id)}" alt="" loading="lazy"></span>
            <span class="vignette-titre" style="padding-right:14px">${esc(v.titre)}</span>
            <span class="source">${v.categorie_id ? `🔁 ${esc(v.source)}` : ""}${v.duree ? `${v.categorie_id ? " · " : ""}${duree(v.duree)}` : ""}</span>
          </label>
          <select class="dest-video" data-dest="${esc(v.id)}" aria-label="Catégorie de cette vidéo">${optionsDestination(p, a, cleDe(v))}</select>
        </div>`).join("")}</div>
      </section>`).join("")}`;
    } else if (a.chaine_connue) {
      html += `<p class="message-g">🎉 Toutes les vidéos récentes de ${esc(p.nom)} sont déjà sur le site.</p>`;
    }
    html += `<div class="actions-g">
      <button type="button" class="bouton-g" data-g="fermer-autres">‹ Retour aux vidéos</button>
      ${a.chaine_connue && !a.fin ? `<button type="button" class="bouton-g" data-g="plus-anciennes">⏬ Chercher des vidéos plus anciennes</button>` : ""}
      <button type="button" class="bouton-g" data-g="reverifier">🔄 Revérifier maintenant</button>
      ${a.nb_ignorees ? `<button type="button" class="bouton-g" data-g="reafficher">👀 Réafficher les ${a.nb_ignorees} masquées</button>` : ""}
    </div>`;
    zone.innerHTML = html;
    majChoix();
  }

  const cochees = () => $$("#zone-autres [data-coche]:checked").map((c) => c.dataset.coche);

  function majChoix() {
    const lab = $("#nb-cochees");
    $$("#zone-autres [data-coche]").forEach((c) => c.closest(".carte-autre").classList.toggle("cochee", c.checked));
    if (!lab) return;
    const n = cochees().length;
    lab.textContent = n > 1 ? `${n} cochées` : `${n} cochée`;
    $("#masquer-cochees").disabled = !n;
    const sel = $("#cat-cible");
    $("#cat-nouvelle").hidden = sel.value !== "nouvelle";
    $$("#zone-autres .dest-video").forEach((d) => { d.disabled = !!sel.value; });
    $$("#zone-autres .groupe-autres").forEach((g) => {
      const cases = $$("[data-coche]", g);
      const c = $("[data-coche-groupe]", g);
      c.checked = cases.every((x) => x.checked);
      c.indeterminate = !c.checked && cases.some((x) => x.checked);
    });
    const sansCategorie = cochees().filter((id) => !$(`#zone-autres [data-dest="${CSS.escape(id)}"]`).value).length;
    const pret = n && (sel.value ? (sel.value !== "nouvelle" || $("#cat-nouvelle").value.trim()) : !sansCategorie);
    $("#ajouter-cochees").disabled = !pret;
    $("#ajouter-cochees").textContent = n ? `➕ Ajouter ${n}` : "➕ Ajouter";
    $("#ajouter-cochees").title = !sel.value && sansCategorie ? `${pluriel(sansCategorie, "vidéo cochée")} sans catégorie : choisis-la sous la vidéo` : "";
  }

  async function ajouterCochees() {
    const pid = etat().pid;
    const a = autres[pid];
    const ids = cochees();
    const sel = $("#cat-cible").value;
    const bouton = $("#ajouter-cochees");
    bouton.disabled = true; bouton.textContent = "Ajout…";
    // on regroupe par catégorie : celle choisie en haut, sinon celle choisie sous chaque vidéo
    const groupes = new Map();
    for (const id of ids) {
      const v = a.videos.find((x) => x.id === id);
      const cible = sel || $(`#zone-autres [data-dest="${CSS.escape(id)}"]`).value;
      if (!groupes.has(cible)) groupes.set(cible, []);
      groupes.get(cible).push(v);
    }
    try {
      let total = 0, derniere = null;
      for (const [cible, videos] of groupes) {
        const corps = { personne_id: pid, videos };
        if (cible === "nouvelle") corps.nouvelle_categorie = $("#cat-nouvelle").value.trim();
        else if (cible.startsWith("pl:")) {
          Object.assign(corps, { nouvelle_categorie: nouvellesPlaylists(a).get(cible.slice(3)), playlist_id: cible.slice(3), suivre: true });
        } else corps.categorie_id = Number(cible);
        const r = await api("/api/ajouter", corps);
        total += r.ajoutees; derniere = r.categorie_id;
      }
      recharger(`✅ ${pluriel(total, "vidéo")} ajoutée${total > 1 ? "s" : ""}`,
        `#p=${pid}${groupes.size === 1 && derniere ? `&c=${derniere}` : ""}`, pid);
    } catch (e) {
      toast("❌ " + e.message);
      majChoix();
    }
  }

  async function masquerCochees() {
    const pid = etat().pid;
    const ids = cochees();
    try {
      await api("/api/ignorer", { personne_id: pid, videos: ids });
      autres[pid].videos = autres[pid].videos.filter((v) => !ids.includes(v.id));
      autres[pid].nb_ignorees = (autres[pid].nb_ignorees || 0) + ids.length;
      toast(`🙈 ${pluriel(ids.length, "vidéo")} masquée${ids.length > 1 ? "s" : ""}`);
      majBadge(pid);
      rendreAutres(pid);
    } catch (e) { toast("❌ " + e.message); }
  }

  // ---------- Fenêtre « Ajouter » ----------
  const fen = document.createElement("div");
  fen.className = "fen-ajout";
  fen.hidden = true;
  fen.innerHTML = `<div class="boite" role="dialog" aria-modal="true" aria-labelledby="ajout-titre">
      <button type="button" class="fermer" aria-label="Fermer">&times;</button>
      <h2 id="ajout-titre">Ajouter des vidéos</h2>
      <form id="ajout-lien">
        <p class="aide-g">Sur YouTube : « Partager » puis « Copier le lien ». Ça marche avec une <b>vidéo</b>, une <b>playlist</b> ou une <b>chaîne</b> entière.
          Astuce : sur l'ordinateur, Ctrl+V n'importe où sur la page.</p>
        <div class="ligne-lien">
          <input type="text" id="lien" placeholder="https://www.youtube.com/…" autocomplete="off" required>
          <button type="submit" class="bouton-g plein">Lire le lien</button>
        </div>
      </form>
      <p class="message-g" id="ajout-message" hidden></p>
      <form id="ajout-choix" hidden></form>
    </div>`;
  document.body.appendChild(fen);

  let analyse = null, pidPrevu = null, cidPrevu = null;

  function ouvrirAjout(lien = "") {
    const e = etat();
    pidPrevu = e.vue === "auteur" ? e.pid : null;
    cidPrevu = e.vue === "auteur" ? e.cid : null;
    analyse = null;
    $("#ajout-choix").hidden = true;
    $("#ajout-message").hidden = true;
    $("#ajout-lien").hidden = false;
    $("#lien").value = lien;
    fen.hidden = false;
    document.body.style.overflow = "hidden";
    if (lien) lireLien(lien); else setTimeout(() => $("#lien").focus(), 50);
  }
  function fermerAjout() { fen.hidden = true; document.body.style.overflow = ""; }

  function messageAjout(texte, erreur = false) {
    const m = $("#ajout-message");
    m.innerHTML = texte; m.hidden = !texte;
    m.classList.toggle("erreur", erreur);
  }

  async function lireLien(lien) {
    messageAjout("🔎 Je lis le lien… (une grande playlist peut prendre quelques secondes)");
    $("#ajout-choix").hidden = true;
    try {
      analyse = await api("/api/analyser", { lien });
    } catch (e) {
      messageAjout("❌ " + esc(e.message), true);
      return;
    }
    messageAjout("");
    rendreChoix();
  }

  function rendreChoix() {
    const a = analyse;
    const f = $("#ajout-choix");
    // le créateur reconnu par sa chaîne d'abord, sinon celui de la page ouverte
    const pid = a.personne_id || pidPrevu;
    const nomChaine = a.chaine.nom || "";
    const sortes = { playlist: "📃 Playlist", video: "🎬 Vidéo", chaine: "📺 Chaîne" };
    const nouvelles = a.videos.filter((v) => !v.deja).length;
    const nomCatPropose = a.sorte === "playlist" ? a.titre : (a.sorte === "chaine" ? "Vidéos" : "");
    const parPlaylists = a.sorte === "chaine" && (a.playlists || []).length > 0;
    const modePlaylists = () => parPlaylists && $('[name="mode-ajout"]:checked', f).value === "playlists";

    f.innerHTML = `<div class="resume-g">
        <span class="etiquette">${sortes[a.sorte]}</span>
        <h3>${esc(a.titre)}</h3>
        <p>${nomChaine ? `de <b>${esc(nomChaine)}</b> · ` : ""}${pluriel(a.videos.length, "vidéo")}${a.videos.length - nouvelles ? ` dont ${a.videos.length - nouvelles} déjà sur le site` : ""}</p>
      </div>
      ${parPlaylists ? `<div class="modes-g">
        <label><input type="radio" name="mode-ajout" value="playlists" checked> 📂 <b>Une catégorie par playlist</b> (${pluriel(a.playlists.length, "playlist")})</label>
        <label><input type="radio" name="mode-ajout" value="videos"> 🎬 ${a.videos.length > 1 ? `Ses ${a.videos.length} dernières vidéos` : "Sa dernière vidéo"} dans une seule catégorie</label>
      </div>` : ""}
      <div class="champs-g">
        <label>Chez quel créateur ?
          <select id="choix-personne">
            ${personnes().map((x) => `<option value="${x.id}"${x.id === pid ? " selected" : ""}>${esc(x.nom)}</option>`).join("")}
            <option value=""${pid ? "" : " selected"}>➕ Nouveau créateur…</option>
          </select>
        </label>
        <label id="label-nouvelle-personne"${pid ? " hidden" : ""}>Nom du nouveau créateur
          <input type="text" id="nouvelle-personne" value="${esc(nomChaine)}" maxlength="120">
        </label>
        <label id="label-choix-categorie">Dans quelle catégorie ?
          <select id="choix-categorie"></select>
        </label>
        <label id="label-nouvelle-categorie">Nom de la nouvelle catégorie
          <input type="text" id="nouvelle-categorie" value="${esc(nomCatPropose)}" maxlength="120" placeholder="Ex. : 🎙️ Podcast, 🧘 Méditations…">
        </label>
        ${a.sorte === "playlist" || parPlaylists ? `<label class="case" id="label-suivre"><input type="checkbox" id="suivre" checked> 🔁 Suivre ${parPlaylists ? "ces playlists : leurs" : "cette playlist : ses"} futures vidéos seront proposées toutes seules</label>` : ""}
      </div>
      ${parPlaylists ? `<div id="bloc-playlists">
        <div class="liste-ajout-tete">
          <label><input type="checkbox" id="pl-tout" checked> Toutes les playlists</label>
          <span id="pl-compte"></span>
        </div>
        <ul class="liste-ajout">
          ${a.playlists.map((pl, i) => `<li><label>
            <input type="checkbox" data-playlist="${i}" checked>
            <span class="la-titre">📂 ${esc(pl.titre)} <em class="pl-deja" data-pl-deja="${esc(pl.id)}"></em></span>
          </label></li>`).join("")}
        </ul>
      </div>` : ""}
      <div id="bloc-videos"${parPlaylists ? " hidden" : ""}>
      <div class="liste-ajout-tete">
        <label><input type="checkbox" id="ajout-tout" checked> Tout cocher</label>
        <span id="ajout-compte"></span>
      </div>
      <ul class="liste-ajout">
        ${a.videos.map((v, i) => `<li class="${v.deja ? "deja" : ""}">
          <label>
            <input type="checkbox" data-ajout="${i}"${v.deja ? " disabled" : " checked"}>
            <img src="${image(v.id)}" alt="" loading="lazy">
            <span class="la-titre">${esc(v.titre)}${v.deja ? ` <em>(déjà sur le site)</em>` : ""}</span>
            ${v.duree ? `<span class="la-duree">${duree(v.duree)}</span>` : ""}
          </label>
        </li>`).join("")}
      </ul>
      </div>
      <div class="ajout-bas">
        <button type="button" class="bouton-g" id="autre-lien">‹ Autre lien</button>
        <button type="submit" class="bouton-g plein" id="ajout-valider">Ajouter</button>
      </div>`;
    f.hidden = false;
    $("#ajout-lien").hidden = true;

    const majCategories = () => {
      const pidChoisi = Number($("#choix-personne").value) || null;
      $("#label-nouvelle-personne").hidden = !!pidChoisi;
      const pc = pidChoisi ? trouver(pidChoisi) : null;
      const cats = pc ? pc.categories : [];
      // la catégorie qui suit déjà cette playlist, sinon celle ouverte sur la page
      const preferee = (a.playlist_id && cats.find((c) => c.playlist_id === a.playlist_id)) ||
        (pidChoisi === pidPrevu && cidPrevu && cats.find((c) => c.id === cidPrevu)) || null;
      $("#choix-categorie").innerHTML = cats.map((c) => `<option value="${c.id}"${preferee && preferee.id === c.id ? " selected" : ""}>${esc(c.nom)}</option>`).join("") +
        `<option value=""${preferee ? "" : " selected"}>➕ Nouvelle catégorie…</option>`;
      // les playlists qui ont déjà leur catégorie chez ce créateur : décochées
      $$("[data-pl-deja]", f).forEach((em) => {
        const c = cats.find((x) => x.playlist_id === em.dataset.plDeja);
        em.textContent = c ? `(déjà là : « ${c.nom} », seules ses nouvelles vidéos seront ajoutées)` : "";
        em.closest("label").querySelector("input").checked = !c;
      });
      majNouvelleCat();
    };
    const majNouvelleCat = () => {
      const pl = modePlaylists();
      $("#label-choix-categorie").hidden = pl;
      $("#label-nouvelle-categorie").hidden = pl || !!$("#choix-categorie").value;
      if (parPlaylists) { $("#bloc-playlists").hidden = !pl; $("#bloc-videos").hidden = pl; $("#label-suivre").hidden = !pl; }
      majCompte();
    };
    const majCompte = () => {
      if (modePlaylists()) {
        const n = $$("[data-playlist]:checked", f).length;
        $("#pl-compte").textContent = `${n} cochée${n > 1 ? "s" : ""}`;
        $("#ajout-valider").textContent = n ? `➕ Ajouter ${pluriel(n, "playlist")}` : "Rien de coché";
        $("#ajout-valider").disabled = !n;
        return;
      }
      const n = $$("[data-ajout]:checked", f).length;
      $("#ajout-compte").textContent = `${n} cochée${n > 1 ? "s" : ""}`;
      $("#ajout-valider").textContent = n ? `➕ Ajouter ${pluriel(n, "vidéo")}` : "Rien de coché";
      $("#ajout-valider").disabled = !n;
    };
    $("#choix-personne").addEventListener("change", majCategories);
    $("#choix-categorie").addEventListener("change", majNouvelleCat);
    $("#ajout-tout").addEventListener("change", (e) => { $$("[data-ajout]:not(:disabled)", f).forEach((c) => (c.checked = e.target.checked)); majCompte(); });
    f.addEventListener("change", (e) => {
      if (e.target.matches("[data-ajout], [data-playlist]")) majCompte();
      if (e.target.name === "mode-ajout") majNouvelleCat();
      if (e.target.id === "pl-tout") { $$("[data-playlist]", f).forEach((c) => (c.checked = e.target.checked)); majCompte(); }
    });
    $("#autre-lien").addEventListener("click", () => { f.hidden = true; $("#ajout-lien").hidden = false; $("#lien").select(); });
    majCategories();
  }

  $("#ajout-lien").addEventListener("submit", (e) => { e.preventDefault(); lireLien($("#lien").value.trim()); });

  // Une catégorie par playlist : on les envoie une par une (une grande chaîne peut en avoir beaucoup)
  async function ajouterPlaylists() {
    const a = analyse;
    const f = $("#ajout-choix");
    const choisies = $$("[data-playlist]:checked", f).map((c) => a.playlists[Number(c.dataset.playlist)]);
    let pid = Number($("#choix-personne").value) || null;
    const nouveau = $("#nouvelle-personne").value.trim();
    const p = pid ? trouver(pid) : null;
    const chaine = p && (p.chaine_id || p.chaine_url || a.personne_id !== pid) ? {} : a.chaine;
    const suivre = $("#suivre").checked;
    const bouton = $("#ajout-valider");
    bouton.disabled = true;
    let total = 0, faites = 0;
    const ratees = [];
    for (const pl of choisies) {
      bouton.textContent = `📂 ${faites + 1}/${choisies.length} : ${pl.titre.slice(0, 30)}…`;
      try {
        const corps = { playlist_id: pl.id, titre: pl.titre, suivre, chaine };
        if (pid) corps.personne_id = pid; else corps.nouvelle_personne = nouveau;
        const r = await api("/api/ajouter-playlist", corps);
        pid = r.personne_id;
        total += r.ajoutees;
      } catch (err) {
        ratees.push(`${pl.titre} (${err.message})`);
      }
      faites++;
    }
    if (!pid) { toast("❌ " + (ratees[0] || "Rien n'a été ajouté.")); bouton.disabled = false; bouton.textContent = "Réessayer"; return; }
    recharger(`✅ ${pluriel(choisies.length - ratees.length, "playlist")}, ${pluriel(total, "vidéo")} ajoutée${total > 1 ? "s" : ""}` +
      (ratees.length ? ` · ⚠️ pas réussi : ${ratees.join(", ")}` : ""), `#p=${pid}`);
  }

  $("#ajout-choix").addEventListener("submit", async (e) => {
    e.preventDefault();
    const a = analyse;
    if (a.sorte === "chaine" && (a.playlists || []).length && $('[name="mode-ajout"]:checked').value === "playlists") {
      ajouterPlaylists();
      return;
    }
    const corps = {
      videos: $$("[data-ajout]:checked").map((c) => a.videos[Number(c.dataset.ajout)]),
      chaine: a.chaine,
      playlist_id: a.playlist_id || "",
      suivre: !!($("#suivre") && $("#suivre").checked),
    };
    const pid = Number($("#choix-personne").value) || null;
    if (pid) corps.personne_id = pid; else corps.nouvelle_personne = $("#nouvelle-personne").value.trim();
    const cid = Number($("#choix-categorie").value) || null;
    if (cid) corps.categorie_id = cid; else corps.nouvelle_categorie = $("#nouvelle-categorie").value.trim();
    // un créateur existant n'hérite pas de la chaîne d'un autre (ex. une vidéo où il est invité)
    if (pid) {
      const p = trouver(pid);
      if (p.chaine_id || p.chaine_url || a.personne_id !== pid) corps.chaine = {};
    }
    const bouton = $("#ajout-valider");
    bouton.disabled = true; bouton.textContent = "Ajout en cours…";
    try {
      const r = await api("/api/ajouter", corps);
      recharger(`✅ ${pluriel(r.ajoutees, "vidéo")} ajoutée${r.ajoutees > 1 ? "s" : ""} !`, `#p=${r.personne_id}&c=${r.categorie_id}`);
    } catch (err) {
      toast("❌ " + err.message);
      bouton.disabled = false; bouton.textContent = "Réessayer";
    }
  });

  fen.addEventListener("click", (e) => { if (e.target === fen || e.target.closest(".fermer")) fermerAjout(); });

  // ---------- Clics ----------
  document.addEventListener("click", async (e) => {
    const t = e.target.closest("button, [data-ouvrir-ajout]");
    if (!t) return;
    const pid = etat().pid;
    const p = pid && trouver(pid);

    if (t.dataset.ouvrirAjout !== undefined) { ouvrirAjout(); return; }

    const g = t.dataset.g;
    if (g === "ajouter") { ouvrirAjout(); return; }
    if (g === "autres") { $("#zone-autres").hidden ? ouvrirAutres(pid) : Z().rafraichir(); return; }
    if (g === "fermer-autres") { Z().rafraichir(); return; }
    if (g === "ranger") { modeRanger = !modeRanger; Z().rafraichir(); return; }
    if (g === "plus-anciennes" || g === "reverifier") {
      t.disabled = true; t.textContent = "🔎 Je cherche…";
      try {
        await chargerAutres(pid, g === "plus-anciennes" ? { pages: (autres[pid].pages || 1) + 1 } : { forcer: true });
        rendreAutres(pid);
      } catch (err) { toast("❌ " + err.message); t.disabled = false; }
      return;
    }
    if (g === "reafficher") {
      try {
        await api("/api/ne-plus-ignorer", { personne_id: pid });
        await chargerAutres(pid, { forcer: true });
        rendreAutres(pid);
      } catch (err) { toast("❌ " + err.message); }
      return;
    }
    if (t.id === "ajouter-cochees") { ajouterCochees(); return; }
    if (t.id === "masquer-cochees") { masquerCochees(); return; }

    if (t.dataset.personne && p) {
      t.closest("details")?.removeAttribute("open");
      try {
        if (t.dataset.personne === "renommer") {
          const nom = prompt("Nouveau nom :", p.nom);
          if (!nom || !nom.trim()) return;
          await api(`/api/personne/${pid}`, { action: "renommer", nom });
          recharger("✏️ Renommé");
        } else if (t.dataset.personne === "chaine") {
          const lien = prompt(`Colle le lien de la chaîne YouTube de ${p.nom} (ou d'une de ses vidéos) :`, p.chaine_url || "");
          if (!lien || !lien.trim()) return;
          toast("🔎 Je regarde la chaîne…");
          await api(`/api/personne/${pid}`, { action: "chaine", lien });
          recharger("📺 Chaîne enregistrée");
        } else if (t.dataset.personne === "supprimer") {
          const nb = Z().personnes().find((x) => x.id === pid).categories.reduce((s, c) => s + c.videos.length, 0);
          if (!confirm(`Retirer ${p.nom} et ses ${pluriel(nb, "vidéo")} du site ?\n(Rien n'est supprimé sur YouTube.)`)) return;
          await api(`/api/personne/${pid}`, { action: "supprimer" });
          recharger(`🗑 ${p.nom} retiré du site`, "");
        }
      } catch (err) { toast("❌ " + err.message); }
      return;
    }

    if (t.dataset.categorie && p) {
      t.closest("details")?.removeAttribute("open");
      const cid = etat().cid;
      const c = p.categories.find((x) => x.id === cid);
      if (!c) return;
      try {
        if (t.dataset.categorie === "renommer") {
          const nom = prompt("Nouveau nom de la catégorie :", c.nom);
          if (!nom || !nom.trim()) return;
          await api(`/api/categorie/${cid}`, { action: "renommer", nom });
          recharger("✏️ Catégorie renommée");
        } else if (t.dataset.categorie === "arreter") {
          await api(`/api/categorie/${cid}`, { action: "arreter" });
          recharger("⏹ Cette playlist n'est plus suivie");
        } else if (t.dataset.categorie === "supprimer") {
          if (!confirm(`Supprimer la catégorie « ${c.nom} » et ses ${pluriel(c.videos.length, "vidéo")} ?\n(Rien n'est supprimé sur YouTube.)`)) return;
          await api(`/api/categorie/${cid}`, { action: "supprimer" });
          recharger("🗑 Catégorie supprimée", `#p=${pid}`);
        }
      } catch (err) { toast("❌ " + err.message); }
      return;
    }

    if (t.dataset.supprimerVideo) {
      e.stopPropagation();
      const titre = t.closest(".vignette-video")?.dataset.titre || "cette vidéo";
      if (!confirm(`Retirer « ${titre} » de cette catégorie ?\n(Rien n'est supprimé sur YouTube.)`)) return;
      try {
        await api(`/api/video/${t.dataset.supprimerVideo}`, { action: "supprimer" });
        recharger("🗑 Vidéo retirée");
      } catch (err) { toast("❌ " + err.message); }
      return;
    }
    if (t.dataset.retirer) {
      e.stopPropagation();
      const titre = t.closest(".vignette-video")?.dataset.titre || "cette vidéo";
      if (!confirm(`Retirer « ${titre} » de tout le site ?\n(Elle ne sera plus proposée. Rien n'est supprimé sur YouTube.)`)) return;
      try {
        await api("/api/retirer", { id: t.dataset.retirer });
        recharger("🗑 Vidéo retirée du site");
      } catch (err) { toast("❌ " + err.message); }
    }
  }, true);

  document.addEventListener("change", async (e) => {
    const t = e.target;
    if (t.matches("#zone-autres [data-coche]")) { majChoix(); return; }
    if (t.matches("#zone-autres [data-coche-groupe]")) {
      $$("[data-coche]", t.closest(".groupe-autres")).forEach((c) => (c.checked = t.checked)); majChoix(); return;
    }
    if (t.matches("#zone-autres .dest-video")) {
      const c = $(`#zone-autres [data-coche="${CSS.escape(t.dataset.dest)}"]`);
      if (t.value) c.checked = true;
      majChoix(); return;
    }
    if (t.id === "tout-cocher") { $$("#zone-autres [data-coche]").forEach((c) => (c.checked = t.checked)); majChoix(); return; }
    if (t.id === "cat-cible") { majChoix(); if (t.value === "nouvelle") $("#cat-nouvelle").focus(); return; }
    if (t.dataset.deplacer && t.value) {
      try {
        await api(`/api/video/${t.dataset.deplacer}`, { action: "deplacer", categorie_id: Number(t.value) });
        recharger("↔️ Vidéo déplacée");
      } catch (err) { toast("❌ " + err.message); }
    }
  });
  document.addEventListener("input", (e) => { if (e.target.id === "cat-nouvelle") majChoix(); });

  document.addEventListener("submit", async (e) => {
    const f = e.target;
    if (!f.matches("[data-form-chaine]")) return;
    e.preventDefault();
    const pid = etat().pid;
    const b = $("button", f);
    b.disabled = true; b.textContent = "🔎 Je regarde…";
    try {
      await api(`/api/personne/${pid}`, { action: "chaine", lien: $("input", f).value.trim() });
      recharger("📺 Chaîne enregistrée", undefined, pid);
    } catch (err) { toast("❌ " + err.message); b.disabled = false; b.textContent = "C'est sa chaîne"; }
  });

  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !fen.hidden) fermerAjout(); });

  // Coller un lien YouTube n'importe où sur la page l'ouvre directement dans « Ajouter »
  document.addEventListener("paste", (e) => {
    if (e.target.closest && e.target.closest("input, textarea, [contenteditable]")) return;
    const texte = (e.clipboardData || window.clipboardData).getData("text").trim();
    if (/youtu\.?be/.test(texte)) ouvrirAjout(texte);
  });

  // ---------- Ce que la page appelle ----------
  window.IsaZenGestion = {
    decorer,
    apresVue() {
      if ($("#zone-autres")) montrerAutres(false);
      rendreBarre();
    },
  };

  // ---------- C'est parti ----------
  document.addEventListener("DOMContentLoaded", () => {
    const alertes = JSON.parse(($("#alertes-gestion") || {}).textContent || "[]");
    const pile = $(".content-stack");
    alertes.forEach((a) => {
      const d = document.createElement("p");
      d.className = "alerte-gestion";
      d.textContent = "⚠️ " + a;
      pile.prepend(d);
    });
    const message = lireSession("iz-toast");
    if (message) { ecrireSession("iz-toast", null); toast(message); }
    const rouvrir = Number(lireSession("iz-autres"));
    ecrireSession("iz-autres", null);
    if (rouvrir && etat().pid === rouvrir) ouvrirAutres(rouvrir).finally(verifierTout);
    else verifierTout();
  });
})();
