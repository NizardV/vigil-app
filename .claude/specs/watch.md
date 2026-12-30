# Spec — Module Vigil Watch (veille)

Module : `src/modules/watch/` · API : `src/config/api_watch.py` · Pages : `web/src/routes/veille/` · Décisions : ADR 0010.

## Fonctionnement (heures UTC)

1. **Collecte** (`fetch_sources`, toutes les 15 min) : sources des thématiques **suivies** dont l'intervalle (30 min) est
   écoulé ; 25 articles par source et par jour au plus. RSS/Atom, YouTube, Reddit, releases GitHub, Hacker News, ou simple
   adresse d'un site (flux découvert dans la page).
2. **Analyse** (`analyze_pending`, 15 min) : lots de 15, du plus récent au plus ancien. Titre français, résumé, score,
   étiquettes, paquets Linux touchés. Un lot refusé est découpé pour isoler l'article en cause ; abandon après 3 échecs.
3. **Sujets** (`update_stories`, toutes les heures de 5 h à 21 h) : regroupe les articles qui racontent le même événement,
   puis prévient sur Discord si besoin (`notify.py`).
4. **Suggestions** (`suggestions.py`) : calculées à l'affichage, sans IA.

## Règles

- Un article décoché, noté « Moins comme ça » ou déjà dans un sujet n'est pas suggéré.
- Discord : 3 sources au moins, ou sujet suivi, ou paquet installé touché. Salon de la thématique, avec le bot ou un webhook.
- Budget IA partagé (`core/ai_budget.py`) : atteint, l'analyse s'arrête sans être une panne.

## Sécurité

- **Article = donnée non fiable** : jamais dans les consignes ; réponse du modèle validée (types, bornes, longueurs, numéros
  connus), liens retirés, noms de paquets filtrés.
- Adresses saisies : téléchargées par `core/netfetch.py` (adresses privées refusées, taille bornée).
- Écritures de l'API : compte admin **et** jeton CSRF (`staff_write`).
- **Seul point public : `POST /watch/discord/interactions/`**, signature Ed25519 obligatoire ; sans `DISCORD_PUBLIC_KEY`, 503.
- Sources en échec suspendues après 10 échecs. Les tests tournent sans réseau.

## Configuration

`GEMINI_API_KEY` (secret), `GEMINI_MODEL`, `AI_DAILY_BUDGET`, `AI_INPUT_PRICE`, `AI_OUTPUT_PRICE`,
`WATCH_MAX_ANALYSES_PER_RUN`, `VIGIL_URL`, `DISCORD_BOT_TOKEN` (secret), `DISCORD_PUBLIC_KEY`, `DISCORD_WEBHOOK_WATCH_<SLUG>`.

## Limites connues

- Deux articles sur le même événement peuvent rester séparés si le modèle ne les rapproche pas.
- YouTube : une chaîne `@nom` est résolue en lisant sa page publique. Certains sites refusent les robots (403).
