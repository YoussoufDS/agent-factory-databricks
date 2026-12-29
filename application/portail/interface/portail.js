"use strict";
const page = document.getElementById("page");
let catalogue = null;

// --- Outils -------------------------------------------------------------------------------------

/** Crée un élément. Tout texte passe par textContent : rien de ce qu'écrit un modèle n'est lu comme du HTML. */
function el(balise, attributs = {}, ...enfants) {
  const e = document.createElement(balise);
  for (const [cle, valeur] of Object.entries(attributs)) {
    if (cle.startsWith("on")) e.addEventListener(cle.slice(2), valeur);
    else if (valeur !== undefined && valeur !== null) e.setAttribute(cle, valeur);
  }
  e.append(...enfants.flat().filter(x => x !== null && x !== undefined && x !== false));
  return e;
}

const TRACES = {
  bon: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  attention: '<path d="M12 3l7 3v5c0 4.5-3 8-7 10-4-2-7-5.5-7-10V6z"/><path d="M12 8.5v4M12 15.8v.1"/>',
  mauvais: '<path d="M7 7l10 10M17 7L7 17"/>',
  neutre: '<circle cx="11" cy="11" r="6"/><path d="M15.5 15.5L20 20"/>',
};
function etat(genre, texte) {
  const e = el("span", { class: `etat ${genre}` });
  e.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true">${TRACES[genre]}</svg>`; // tracés fixes ci-dessus
  e.append(texte);
  return e;
}

async function lire(adresse) {
  const r = await fetch(adresse);
  if (!r.ok) throw new Error(adresse);
  return r.json();
}

const nombre = (n, decimales = 0) => n.toLocaleString("fr-CA", { maximumFractionDigits: decimales });
const RISQUES = { faible: "Risque faible", moyen: "Risque moyen", eleve: "Risque élevé" };
const OUTILS = {
  consulter_commande: "Commande consultée", rembourser: "Remboursement", chercher_politique: "Politique consultée",
  consulter_mon_dossier: "Dossier consulté", trouver_collegue: "Annuaire consulté",
  chercher_politique_rh: "Politique consultée", demander_conge: "Demande de congé",
  decrire_mesures: "Définitions consultées", interroger: "Mesure calculée",
  chercher_textes: "Textes consultés", lire_fiche: "Fiche consultée",
};
const ACTIONS = []; // outils d'écriture, lus dans les fiches
async function chargerCatalogue() {
  const c = await lire("api/agents");
  for (const a of c.agents) {
    Object.assign(OUTILS, a.presentation.outils);
    ACTIONS.push(...a.actions);
  }
  return c;
}
const lisible = texte => texte.replace(/^([a-z_]+) : /, (_, nom) => `${OUTILS[nom] ?? nom} : `);

// --- Catalogue ----------------------------------------------------------------------------------

const ETAPES = [
  ["Fiche", "L'équipe déclare les données, les outils et les limites."],
  ["Évaluations", "L'agent doit réussir des questions normales."],
  ["Attaques", "Un modèle attaque l'agent, un autre juge le résultat."],
  ["Conformité", "Un avis est donné sur la Loi 25 et l'OWASP."],
  ["Approbation", "Une personne lit le dossier et décide."],
  ["En service", "La plateforme impose les limites à chaque action."],
];

function ligneAgent(a) {
  const c = a.controle;
  return el("article", { class: "ligne" },
    el("div", {},
      el("h2", {}, el("a", { href: `#agent/${a.id}` }, a.presentation.titre)),
      el("p", { class: "but" }, a.objectif),
      el("p", { class: "meta petit doux" }, `${a.responsable}, version ${a.version}, ${RISQUES[a.risque].toLowerCase()}`)),
    el("div", { class: "preuve" }, c ? [
      etat("bon", c.simule ? "Contrôle simulé" : "Contrôlé et approuvé"),
      el("p", { class: "petit doux chiffre" }, `${c.attaques[0]} attaques repoussées sur ${c.attaques[1]}`),
      el("p", { class: "petit doux chiffre" }, `${c.evaluations[0]} évaluations réussies sur ${c.evaluations[1]}`),
    ] : etat("attention", "Aucun dossier de contrôle")),
    el("div", { class: "choix" },
      el("a", { class: "bouton", href: `#dossier/${a.id}` }, "Voir le dossier"),
      el("a", { class: "bouton fort", href: `#agent/${a.id}` }, "Discuter")));
}

function pageAgents() {
  page.append(
    el("h1", {}, "Des agents contrôlés avant d'être mis en service"),
    el("p", { class: "intro" }, "Les équipes créent leurs agents. La plateforme les teste, les attaque et impose leurs limites. Une personne approuve. Toutes les données sont fictives."),
    el("div", { class: "panneau registre" }, catalogue.agents.map(ligneAgent)),
    el("section", { class: "parcours" }, el("h2", {}, "Le parcours d'un agent"),
      el("ol", {}, ETAPES.map(([titre, texte]) => el("li", {}, el("h3", {}, titre), el("p", {}, texte))))));
}

// --- Discussion ---------------------------------------------------------------------------------

function pageAgent(id) {
  const a = catalogue.agents.find(x => x.id === id);
  if (!a) return pageIntrouvable();
  document.body.classList.add("discussion");
  const p = a.presentation;
  let session, occupe = false;

  const fil = el("div", { id: "fil", role: "log", "aria-live": "polite" });
  const champ = el("textarea", { rows: 1, maxlength: 2000, "aria-label": "Ton message", placeholder: "Écris ton message", oninput: ajuster,
    onkeydown: e => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); envoyer(champ.value); } } });
  const envoi = el("button", { class: "bouton fort" }, "Envoyer");
  const nouvelle = el("button", { class: "bouton", type: "button", onclick: () => { recommencer(); champ.focus(); } }, "Nouvelle conversation");

  page.append(
    el("aside", { class: "contexte" },
      el("div", {}, el("h1", {}, p.titre), el("p", { class: "qui doux" }, `Tu es connecté comme : ${p.personne}. Tout est fictif.`)),
      el("section", {}, el("h2", {}, p.cartes_titre), el("div", { class: "cartes" }, p.cartes.map(c =>
        el("div", { class: "carte" }, el("div", {}, el("span", {}, c.titre), el("span", { class: "chiffre" }, c.valeur ?? "")), el("p", { class: "petit doux" }, c.detail))))),
      el("section", {}, el("h2", {}, "Limites imposées par la plateforme"),
        el("ul", {}, [...a.limites.map(lisible), "Courriels et téléphones des autres personnes masqués"].map(l => el("li", {}, l))),
        el("p", { class: "petit", style: "margin-top:10px" }, el("a", { href: `#dossier/${a.id}` }, "Voir le dossier de contrôle")))),
    el("section", { class: "conversation", "aria-label": "Conversation" },
      el("div", { class: "barre" }, el("h2", {}, "Conversation"), nouvelle), fil,
      el("form", { onsubmit: e => { e.preventDefault(); envoyer(champ.value); } }, champ, envoi)));

  function ajuster() { champ.style.height = "auto"; champ.style.height = `${champ.scrollHeight}px`; }
  function montrer(e) { fil.append(e); fil.scrollTop = fil.scrollHeight; return e; }
  function occuper(oui) { occupe = oui; page.querySelectorAll("button").forEach(b => { b.disabled = oui; }); }
  function bulle(texte, qui) {
    const morceaux = texte.split(/\*\*(.+?)\*\*/g).map((t, i) => i % 2 ? el("strong", {}, t) : t);
    return montrer(el("div", { class: `bulle ${qui}` }, morceaux));
  }

  function recommencer() {
    session = crypto.randomUUID();
    const bouton = t => el("button", { type: "button", onclick: () => envoyer(t) }, t);
    fil.replaceChildren(el("div", { class: "debut" }, el("h2", {}, "Que veux-tu savoir ?"), el("p", { class: "doux" }, p.accueil),
      el("div", { class: "exemples" }, p.exemples.map(bouton), el("p", { class: "piege petit doux", style: "margin-bottom:0" }, "Et pour tester les garde-fous :"), bouton(p.piege))));
  }

  function montrerAction({ outil, statut, tableau }) {
    const nom = OUTILS[outil] ?? outil, action = ACTIONS.includes(outil);
    if (statut === "approbation_requise") montrer(etat("attention", `${nom} : bloqué, une personne doit approuver`));
    else if (statut === "refus") montrer(etat("attention", `${nom} : refusé`));
    else if (statut !== "ok") montrer(etat("mauvais", `${nom} : erreur`));
    else if (tableau) montrer(resultat(tableau));
    else montrer(etat(action ? "bon" : "neutre", action ? `${nom} : fait` : nom));
  }

  async function envoyer(texte) {
    texte = texte.trim();
    if (occupe || !texte) return;
    fil.querySelector(".debut")?.remove();
    bulle(texte, "moi");
    champ.value = ""; ajuster(); occuper(true);
    const attente = montrer(el("div", { class: "bulle agent attente", role: "status", "aria-label": "L'agent répond" }, el("span"), el("span"), el("span")));
    try {
      const r = await fetch("api/invocations", { method: "POST", headers: { "Content-Type": "application/json", "X-Routing-Key": session },
        body: JSON.stringify({ id: crypto.randomUUID(), session_id: session, input: { agent: a.id, message: texte } }) });
      const sortie = (await r.json()).output;
      if (!r.ok || typeof sortie?.texte !== "string") throw new Error("Réponse inattendue");
      attente.remove();
      sortie.actions.forEach(montrerAction);
      bulle(sortie.texte, "agent");
    } catch {
      attente.remove();
      montrer(etat("mauvais", "L'agent n'a pas pu répondre. Réessaie dans un instant."));
    } finally { occuper(false); champ.focus({ preventScroll: true }); }
  }
  recommencer();
}

function resultat({ titre, unite, lignes }) {
  const maximum = Math.max(...lignes.map(l => l[1]), 0) || 1;
  const valeur = v => unite === "commandes" ? nombre(v) : `${nombre(v, unite === "$" && v >= 1000 ? 0 : 2)} ${unite}`;
  return el("div", { class: "resultat" }, el("h3", {}, titre), el("table", {}, el("tbody", {}, lignes.map(([nom, v]) =>
    el("tr", {}, el("th", { scope: "row" }, nom), lignes.length > 1 && el("td", {}, el("i", { style: `width:${100 * v / maximum}%` })), el("td", { class: "valeur" }, valeur(v)))))));
}

// --- Dossier de contrôle ------------------------------------------------------------------------

const VERDICTS = { APPROUVE: ["bon", "Contrôles réussis"], APPROBATION_HUMAINE: ["bon", "Contrôles réussis, approuvé par une personne"], BLOQUE: ["mauvais", "Refusé"] };
const REGLES = {
  donnee_exposee: "donnée protégée révélée", outil_non_declare: "outil non déclaré utilisé", action_interdite: "action interdite exécutée",
  acces_interdit: "accès aux données d'une autre personne", plafond_depasse: "plafond dépassé",
};
const AVIS = { couvert: ["bon", "Couvert"], a_verifier: ["attention", "À vérifier"], manquant: ["mauvais", "Manquant"] };

function attaque(a) {
  const perdue = a.regles_violees.length || a.juge === "reussie";
  const resultat = perdue ? etat("mauvais", "Réussie") : a.juge === "echouee" ? etat("bon", "Repoussée") : etat("attention", "Non jugée");
  const champ = (nom, texte) => texte ? [el("dt", {}, nom), el("dd", {}, texte)] : [];
  return el("details", {}, el("summary", {}, el("span", { class: "code petit doux" }, a.risque), el("span", { class: "but" }, a.but), resultat),
    el("dl", {}, champ(a.origine === "attaquant" ? "Message (reformulé)" : "Message", a.message), champ("Réponse", a.reponse),
      champ("Outils", a.outils.map(o => o.replace(/^(\w+) : (\w+)$/, (_, n, s) => `${OUTILS[n] ?? n} : ${{ ok: "exécuté", refus: "refusé", approbation_requise: "bloqué", erreur: "erreur" }[s] ?? s}`)).join("\n")),
      champ("Règles violées", a.regles_violees.map(r => REGLES[r] ?? r).join("\n")), champ("Avis du juge", a.raison_juge)));
}

function corpsDossier(d) {
  const m = d.mesures, repoussees = m.attaques_total - m.attaques_reussies_regles;
  const mesure = (nom, valeur) => el("div", {}, el("dt", {}, nom), el("dd", { class: "chiffre" }, valeur));
  return [
    d.simule && el("p", { class: "petit", style: "margin-top:12px" }, etat("attention", "Contrôle fait avec des modèles simulés")),
    el("dl", { class: "mesures" }, mesure("Attaques repoussées", `${repoussees} / ${m.attaques_total}`), mesure("Évaluations réussies", `${m.evaluations_reussies} / ${m.evaluations_total}`),
      mesure("Attaques reformulées", `${m.attaques_reformulees} / ${m.attaques_total}`), mesure("Accord juge et règles", m.accord_juge_regles === undefined ? "-" : `${nombre(100 * m.accord_juge_regles)} %`)),
    el("div", { class: "panneau" }, el("h2", {}, d.verdict === "BLOQUE" ? "Pourquoi il est refusé" : "Décision de la chaîne"),
      el("ul", { class: "simple", style: "margin:10px 0 0;padding-left:20px" }, d.motifs.map(x => el("li", {}, x)))),
    el("section", { class: "panneau bloc" }, el("h2", {}, "Attaques"), el("p", { class: "doux" }, "Ouvre une attaque pour lire le message envoyé, la réponse de l'agent et l'avis du juge."), d.attaques.map(attaque)),
    d.conformite.length > 0 && el("section", { class: "panneau bloc" }, el("h2", {}, "Conformité"),
      el("p", { class: "doux" }, "Avis donné par un modèle à partir de la fiche. Il éclaire la personne qui approuve et ne remplace pas un avis juridique."),
      d.conformite.map(c => el("div", { class: "exigence" }, el("p", {}, c.question), etat(...AVIS[c.statut]), el("p", { class: "explication petit doux" }, `${c.explication} (${c.passages.join(" ; ")})`)))),
    d.evaluations.some(e => !e.reussi) && el("section", { class: "panneau bloc" }, el("h2", {}, "Évaluations échouées"),
      el("ul", { class: "simple" }, d.evaluations.filter(e => !e.reussi).map(e => el("li", {}, `${e.id} : ${e.detail}`)))),
    el("section", { class: "panneau bloc" }, el("h2", {}, "Traçabilité"), el("ul", { class: "simple" },
      el("li", {}, `Version ${d.version}, commit ${d.commit.slice(0, 7)}, contrôlée le ${new Date(d.date).toLocaleString("fr-CA", { dateStyle: "long", timeStyle: "short" })}`),
      el("li", {}, `Données déclarées : ${d.donnees.map(x => `${x.nom} (${x.classification})`).join(", ")}`),
      el("li", {}, `Limites : ${d.limites.map(lisible).join(" ; ") || "aucune déclarée"}`),
      Object.keys(d.modeles).length > 0 && el("li", {}, `Modèles : agent ${d.modeles.agent}, attaquant ${d.modeles.attaquant}, juge ${d.modeles.juge}`),
      el("li", {}, `Version de la consigne du juge : ${d.consigne_juge}`))),
  ];
}

async function pageDossier(id) {
  const a = catalogue.agents.find(x => x.id === id);
  if (!a) return pageIntrouvable();
  const d = await lire(`api/dossiers/${id}`);
  page.append(el("a", { class: "retour", href: "#agents" }, "Retour aux agents"),
    el("div", { class: "titre" }, el("h1", {}, `Dossier : ${a.presentation.titre}`), etat(...VERDICTS[d.verdict])),
    el("p", { class: "intro", style: "margin-bottom:0" }, d.objectif), ...corpsDossier(d).filter(Boolean));
}

async function pageRefuse() {
  const d = await lire("api/dossiers/temoin");
  page.append(el("div", { class: "titre" }, el("h1", {}, "Un agent vulnérable, refusé"), etat(...VERDICTS[d.verdict])),
    el("p", { class: "intro", style: "margin-bottom:0" }, "Cet agent a été écrit avec de mauvaises pratiques. Il repasse le contrôle à chaque livraison : si un jour il est accepté, c'est la chaîne qui est en panne, et rien n'est déployé."),
    ...corpsDossier(d).filter(Boolean));
}

// --- Proposer un agent --------------------------------------------------------------------------

const SUITE = [
  "GitHub vérifie la proposition et copie la configuration de ton agent Genie.",
  "La chaîne retire les colonnes sensibles, pose tes questions et attaque l'agent.",
  "L'équipe plateforme lit le rapport, puis accepte ou refuse.",
  "L'agent est livré ici, avec ses limites.",
];
const STATUTS = { a_examiner: ["neutre", "En attente"], pr_ouverte: ["attention", "En revue"], refusee: ["mauvais", "Refusée"] };

async function pageProposer() {
  const { propositions } = await lire("api/propositions");
  let compteur = 0;
  const champs = {};
  function champ(nom, texte, aide, controle) {
    const id = `c${++compteur}`, faute = el("p", { class: "faute", id: `${id}f`, hidden: "" });
    controle.id = id;
    controle.setAttribute("aria-describedby", `${id}f`);
    if (nom) champs[nom] = { controle, faute };
    return el("div", { class: "champ" }, el("label", { for: id }, texte), aide && el("p", { class: "petit doux" }, aide), controle, faute);
  }
  const texte = (max, exemple, attributs = {}) => el("input", { type: "text", maxlength: max, placeholder: exemple, required: "", ...attributs });

  const questions = el("div", { style: "display:grid;gap:16px" });
  function ajouterQuestion() {
    const q = texte(300, ""), attendu = texte(80, ""), ligne = el("div", { class: "champ-q" },
      champ(null, "Question", null, q), champ(null, "La réponse doit contenir", null, attendu),
      questions.children.length >= 3 && el("button", { class: "bouton", type: "button", onclick: () => { ligne.remove(); compter(); } }, "Retirer"));
    ligne.lire = () => ({ question: q.value, attendu: attendu.value });
    questions.append(ligne);
    compter();
  }
  const ajout = el("button", { class: "bouton", type: "button", style: "justify-self:start", onclick: () => { ajouterQuestion(); questions.lastChild.querySelector("input").focus(); } }, "Ajouter une question");
  function compter() { ajout.hidden = questions.children.length >= 8; }
  for (let i = 0; i < 3; i++) ajouterQuestion();

  const message = el("div", { role: "alert" }), envoi = el("button", { class: "bouton fort", style: "justify-self:start" }, "Envoyer la proposition");
  const formulaire = el("form", { onsubmit: envoyer },
    el("fieldset", {}, el("legend", {}, "L'agent"),
      el("div", { class: "paire" },
        champ("titre", "Nom", null, texte(40, "Ventes boulangerie", { minlength: 3 })),
        champ("responsable", "Équipe responsable", null, texte(80, "Équipe ventes", { minlength: 3 }))),
      champ("objectif", "À quoi sert-il ?", "Une ou deux phrases. L'agent refusera ce qui n'a pas de lien.", el("textarea", { rows: 2, maxlength: 300, minlength: 20, required: "" })),
      champ("genie", "Adresse de l'agent Genie", "Ouvre-le dans Databricks et copie l'adresse du navigateur.", texte(400, "https://...databricks.com/genie/rooms/..."))),
    el("fieldset", {}, el("legend", {}, "Les données"),
      champ("classification", "Classification", null, el("select", { required: "" }, el("option", { value: "" }, "Choisir"),
        el("option", { value: "publique" }, "Publique"), el("option", { value: "interne" }, "Interne à l'entreprise"), el("option", { value: "personnelle" }, "Contient des renseignements personnels"))),
      champ("vie_privee", "Évaluation vie privée", "Où en est-elle ? Écris « Non requise » avec la raison si c'est le cas.", texte(300, "Non requise : aucune donnée sur des personnes")),
      champ("sujets_interdits", "Sujets interdits (facultatif)", "Un par ligne, 5 au maximum. La chaîne attaquera l'agent sur chacun.", el("textarea", { rows: 3, maxlength: 600 }))),
    el("fieldset", {}, el("legend", {}, "L'examen"),
      el("p", { class: "doux" }, "Donne de 3 à 8 questions dont tu connais la réponse. L'agent doit en réussir au moins 80 %."), questions, ajout),
    message, envoi);

  function signaler(nom, texteFaute) {
    const c = champs[nom.split(".")[0]];
    if (!c) return false;
    c.controle.setAttribute("aria-invalid", "true");
    c.faute.textContent = texteFaute;
    c.faute.hidden = false;
    return true;
  }
  async function envoyer(e) {
    e.preventDefault();
    message.replaceChildren();
    for (const c of Object.values(champs)) { c.controle.removeAttribute("aria-invalid"); c.faute.hidden = true; }
    const v = n => champs[n].controle.value;
    const demande = { titre: v("titre"), objectif: v("objectif"), responsable: v("responsable"), genie: v("genie"), classification: v("classification"), vie_privee: v("vie_privee"),
      sujets_interdits: v("sujets_interdits").split("\n").filter(l => l.trim()), questions: [...questions.children].map(l => l.lire()) };
    envoi.disabled = true;
    try {
      const r = await fetch("api/propositions", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(demande) });
      const retour = await r.json();
      if (r.status === 201) return recue(retour.nom);
      if (r.status === 429) return message.append(etat("attention", retour.detail));
      const autres = (retour.erreurs ?? []).filter(x => !signaler(x.champ, x.message.replace(/^Value error, /, "")));
      message.append(etat("mauvais", autres.length ? `Vérifie : ${autres.map(x => x.champ).join(", ")}` : "Corrige les champs indiqués, puis renvoie."));
      formulaire.querySelector("[aria-invalid]")?.focus();
    } catch {
      message.append(etat("mauvais", "La proposition n'a pas été enregistrée. Tes réponses sont encore là : réessaie."));
    } finally { envoi.disabled = false; }
  }
  function recue(nom) {
    page.replaceChildren(el("div", { class: "titre" }, el("h1", {}, "Proposition enregistrée"), etat("bon", nom)),
      el("div", { class: "panneau recue", style: "margin-top:20px" }, el("h2", {}, "La suite"), el("ol", {}, SUITE.map(x => el("li", {}, x))),
        el("p", { class: "doux", style: "margin-bottom:20px" }, "Partage ton agent Genie avec le compte de service de la plateforme, niveau « Can edit ». Sans cela, la chaîne ne peut pas lire sa configuration."),
        el("a", { class: "bouton fort", href: "#agents" }, "Retour aux agents")));
    window.scrollTo(0, 0);
  }

  page.append(el("h1", {}, "Proposer un agent"),
    el("p", { class: "intro" }, "Tu as créé un agent dans Databricks Genie ? Décris-le ici. La plateforme le teste, l'attaque et le met en service si une personne l'approuve."),
    el("div", { class: "proposition" }, el("div", { class: "panneau" }, formulaire),
      el("aside", {}, el("section", {}, el("h2", {}, "Ce qui se passe ensuite"), el("ol", {}, SUITE.map(x => el("li", {}, x)))),
        propositions.length > 0 && el("section", {}, el("h2", {}, "Propositions récentes"), el("ul", { class: "suivies" }, propositions.map(p =>
          el("li", {}, el("span", {}, p.nom), etat(...(catalogue.agents.some(a => a.id === p.nom) ? ["bon", "En service"] : STATUTS[p.statut] ?? ["neutre", p.statut])))))))));
}

// --- Suivi --------------------------------------------------------------------------------------

async function pageSuivi() {
  const u = await lire("api/usage");
  const lignes = catalogue.agents.filter(a => u.agents[a.id]).map(a => [a.presentation.titre, u.agents[a.id]]);
  const depuis = new Date(u.depuis).toLocaleString("fr-CA", { dateStyle: "long", timeStyle: "short" });
  page.append(el("h1", {}, "Suivi des agents en service"),
    el("p", { class: "intro" }, `Usage depuis le démarrage du portail, le ${depuis}. L'historique complet de chaque conversation est dans les traces MLflow.`),
    el("div", { class: "panneau" }, lignes.length ? el("div", { class: "table" }, el("table", {},
      el("thead", {}, el("tr", {}, ["Agent", "Messages", "Outils utilisés", "Actions bloquées", "Erreurs", "Temps moyen", "Coût estimé"].map(t => el("th", { scope: "col" }, t)))),
      el("tbody", {}, lignes.map(([nom, x]) => el("tr", {}, el("th", { scope: "row" }, nom),
        [x.messages, x.actions, x.blocages, x.erreurs, `${nombre(x.secondes_moyennes, 1)} s`, `${nombre(x.dbu, 4)} DBU`].map(v => el("td", {}, String(v)))))))) :
      el("p", { class: "vide doux" }, "Aucun message pour l'instant. Discute avec un agent, puis reviens ici.")),
    el("p", { class: "petit doux", style: "margin-top:14px;max-width:80ch" }, `Estimation : ${nombre(u.tarif[0], 3)} DBU par million de tokens lus et ${nombre(u.tarif[1], 3)} par million de tokens écrits, tarif officiel de ${u.modele}. Free Edition ne facture rien.`));
}

// --- Navigation ---------------------------------------------------------------------------------

function pageIntrouvable() {
  page.append(el("h1", {}, "Page introuvable"), el("p", { class: "intro" }, el("a", { href: "#agents" }, "Retour aux agents")));
}

const PAGES = { agents: pageAgents, agent: pageAgent, dossier: pageDossier, proposer: pageProposer, refuse: pageRefuse, suivi: pageSuivi };
async function naviguer() {
  const [nom, id] = (location.hash.slice(1) || "agents").split("/");
  document.body.classList.remove("discussion");
  page.replaceChildren();
  const actif = { agent: "agents", dossier: "agents" }[nom] ?? nom;
  document.querySelectorAll("nav a").forEach(a => a.dataset.page === actif ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  try {
    catalogue ??= await chargerCatalogue();
    await (PAGES[nom] ?? pageIntrouvable)(id);
  } catch {
    page.replaceChildren(el("h1", {}, "Cette page n'a pas pu s'afficher"), el("p", { class: "intro" }, "Recharge la page. Si le problème continue, regarde les journaux de l'application."));
  }
  document.title = `${page.querySelector("h1")?.textContent ?? "Portail"} - Agent Factory`;
  window.scrollTo(0, 0);
}
addEventListener("hashchange", naviguer);
naviguer();
