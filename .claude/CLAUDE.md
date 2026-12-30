# Vigil — contexte projet

Plateforme perso d'automatisation et de veille : suivi des projets GitHub → Notion, veille RSS avec
scoring LLM (Gemini), notifications Discord. Un seul développeur, un seul VPS OVH.
Priorités : **stabilité, maintenabilité, sécurité**.

> Ce fichier est la source de vérité pour Claude. Si le code le contredit, corrige le fichier (ou
> signale-le), ne devine pas.

## Décisions d'architecture

- [ADR 0001](../docs/adr/0001-monolithe-modulaire-monorepo.md) — monolithe modulaire, monorepo
- [ADR 0002](../docs/adr/0002-django-comme-framework.md) — **Django** (remplace FastAPI + Streamlit)
- [ADR 0003](../docs/adr/0003-procrastinate-pour-les-taches-de-fond.md) — **Procrastinate** (tâches de fond, PostgreSQL requis)
- [ADR 0004](../docs/adr/0004-frontend-progressif-admin-puis-sveltekit-spa.md) — admin Django, puis **SvelteKit en SPA** statique
- [ADR 0006](../docs/adr/0006-theme-admin-django-unfold.md) — thème de l'admin **django-unfold** (tableau de bord, pastilles)
- [ADR 0007](../docs/adr/0007-authentification-renforcee.md) — **2FA** obligatoire (TOTP ou passkey), blocage des tentatives
- [ADR 0008](../docs/adr/0008-serveur-de-connexion-openid-connect.md) — Vigil est le **serveur de connexion** des projets personnels privés (OpenID Connect)
- [ADR 0009](../docs/adr/0009-projet-entite-centrale.md) — le **projet** (`core.Project`) relie dépôts, sites et connexion

Plan et état de la migration : `docs/architecture.md`.

## Structure

```
src/
  manage.py
  config/            réglages Django (tout vient des variables d'environnement)
  core/              socle commun : santé, auth, notifications, LLM, événements — ne dépend d'aucun module
  modules/
    projects/        suivi GitHub → Notion        (existe, portée depuis le prototype)
    system/          santé de Vigil : tâches en échec/bloquées/en retard, signal de vie externe (voir specs/system.md)
    watch/           veille RSS analysée par Gemini, suggestions sur `/veille`, Discord prévient seulement (voir specs/watch.md)
    security/        audits de sécurité (GitHub + VPS ; voir specs/security.md et infra/audit/README.md) (GitHub : fait ; infra/VPS, images, dépendances : à faire) — voir specs/security.md
    <futurs>         jobs, gaming, learn, social
web/                 interface SvelteKit (accueil, page projet, sécurité, recherche Ctrl+K), compilée dans l'image Docker
infra/               docker-compose, NGINX, scripts d'audit VPS
docs/                architecture, ADR, runbooks
.claude/             ce contexte, skills, specs
```

## Commandes

Toutes depuis la racine du repo. Python 3.15 (comme en production) géré par `uv`.

```
# PostgreSQL local (obligatoire). Option recommandée : Docker (même image que la prod).
docker compose -f infra/dev/docker-compose.yml up -d
set -a; . infra/dev/dev.env; set +a            # charge POSTGRES_*

# Solution de secours sans Docker (PostgreSQL embarqué, terminal séparé, Ctrl-C pour arrêter) :
#   uv run --no-project --python 3.12 --with pgserver --with tzdata python -I infra/dev/postgres.py
#   set -a; . ./.pgdev.env; set +a              # le port change à chaque démarrage

export DJANGO_DEBUG=1                          # dev ; sans, DJANGO_SECRET_KEY est obligatoire
uv run python src/manage.py procrastinate worker   # exécute les tâches de fond (PostgreSQL requis)
uv run python src/manage.py migrate
uv run python src/manage.py runserver
uv run python src/manage.py test modules core
uv run python src/manage.py check --deploy     # à lancer avec DJANGO_DEBUG=0 pour voir le durcissement
uv run ruff check src && uv run ruff format src
PYTHONPATH=src uv run lint-imports             # frontières entre modules

# Interface (dossier web/, Node 26) : « dev » relaie /api et /admin vers le Django local (port 8000)
cd web && npm ci && npm run dev
npm run check && npm run build
# Après une modification de src/config/api.py (la CI vérifie que ces deux fichiers sont à jour) :
uv run python src/manage.py export_openapi_schema --api config.api.api --indent 2 > web/openapi.json
cd web && npm run types
```

## Règles non négociables

1. **Un module n'importe jamais un autre module** (modèles, vues, services). Il passe par un événement
   ou par une interface publique exposée dans `core`. Vérifié par `import-linter`.
2. **`core/` ne dépend d'aucun module.** Sens des dépendances : `config → modules → core`.
3. **Un module = une app Django** (`modules.<nom>`, label court `<nom>`) avec ses modèles,
   ses migrations, son admin, ses tests. Les tables ont le préfixe d'app (`projects_trackedrepo`).
4. **Logique métier dans `services.py`**, jamais dans les vues, l'admin ou les commandes.
5. **Les tâches de fond sont des fonctions de service** enveloppées par Procrastinate (ADR 0003) et par une commande de management ; elles doivent être **idempotentes**.
6. **Aucun secret dans le repo.** Variables d'environnement uniquement ; `infra/prod/vigil.env.example` à jour.
7. **Ne désactive pas un contrôle (ruff, import-linter, `check --deploy`) pour faire passer un
   changement** : corrige la cause, ou écris une ADR.
8. Tout nouveau module est déclaré dans `INSTALLED_APPS` **et** dans le contrat « independence »
   de `pyproject.toml` (`[tool.importlinter]`).

## Stack

Django 6.1 · Python 3.15 · PostgreSQL 16 (sans pgvector, ADR 0005) partout (dev, tests, prod) ·
`uv` · ruff · import-linter · Docker Compose + NGINX · Gemini · Discord · Notion API · GitHub API ·
django-unfold (admin) · django-allauth (serveur OpenID Connect) · SvelteKit 3 et django-ninja (interface et son API).

## Conventions

- Typage sur les fonctions publiques ; `ruff` fait foi pour le style.
- Commits en Conventional Commits (`feat:`, `fix:`, `chore:`…) .
- Branches `feat/*`, `fix/*` → PR vers `main`.
- Les tests tournent sur PostgreSQL (le même moteur qu'en production) ; la CI devra démarrer un service PostgreSQL.

## Sécurité

- `DEBUG` faux par défaut ; un `DJANGO_SECRET_KEY` manquant fait échouer le démarrage (voulu).
- En production : cookies sécurisés, HSTS, redirection HTTPS (déjà dans `config/settings.py`).
- Admin exposé sur Internet (restriction réseau écartée, ADR 0007) : la protection repose sur la 2FA, le blocage des
  tentatives et les alertes. Les webhooks entrants publics ont une **vérification de signature**.
- Mots de passe : validateurs Django, 12 caractères minimum.
- **2FA obligatoire pour toute session connectée** (ADR 0007, `core/two_factor.py`) : TOTP ou passkey (second facteur
  uniquement, ajout depuis une session validée : Accès › Passkeys). Enrôlement TOTP web du premier
  appareil seulement ; ensuite `manage.py reset_2fa <compte>` sur le serveur. Un nouveau chemin public (webhook…)
  doit être ajouté à `EXEMPT_PREFIXES`. Tests : `core.testing.login_verified(client, user)` au lieu de `force_login`.
- **Blocage après 5 échecs / IP pendant 1 h** (django-axes ; débloquer : `manage.py axes_reset_ip <ip>`). Alertes
  #security-alerts : blocage, nouvel appareil 2FA, code de secours utilisé, nouvelle application connectée.
- **Connexion des projets personnels** (ADR 0008, `core/sso.py`) : code d'autorisation + PKCE + secret uniquement. Ne pas
  inclure `allauth.urls` ni `allauth.idp.urls` : ils ouvrent des pages volontairement fermées. `/identity/o/authorize`
  ne doit JAMAIS être dans `EXEMPT_PREFIXES`. Ajouter un projet : `docs/runbooks/connexion-projets.md`.

## Déploiement

**En production depuis le 2026-11-08** sur https://vigil.nizard.dev (dépôt `NizardV/vigil-app`, branche `main`).

- Un push sur `main` : tests (`ci.yml`) → image `ghcr.io/nizardv/vigil-app` (publique) → SSH sur le VPS (secrets
  `VPS_HOST`, `VPS_USER`, `VPS_SSH_KEY`, `VPS_KNOWN_HOSTS`). La clé du CI est restreinte à `vigil-deploy.sh`, qui
  retourne à la version précédente si `/health/` ne répond pas. Fichiers : `Dockerfile`, `infra/prod/`.
- Sur le VPS : `/home/debian/vigil/` (compose, `vigil.env` en 0600 = secrets, `audit/`, `backups/`). Les fichiers de
  `infra/prod/` sont copiés À LA MAIN sur le VPS : une modification du compose ou des scripts n'est pas déployée par le CI.
- Sauvegarde PostgreSQL : minuteur systemd `vigil-backup.timer` (03:30 UTC, 14 jours). Pas de `cron` sur ce serveur.
- Accès SSH : par clé uniquement (mots de passe désactivés, `/etc/ssh/sshd_config.d/10-vigil-hardening.conf`). Clés de
  `debian` : PC, clé de secours (Bitwarden), clés des déploiements GitHub. Audit : utilisateur `vigil-audit`, clé restreinte.
- Dependabot (écosystème `uv`) : les mises à jour patch/mineures sont fusionnées automatiquement si `quality` est vert ;
  les majeures restent à relire. CodeQL et SonarCloud (analyse automatique de `main`) sont actifs.
- À supprimer vers le 2026-12-08 : anciens conteneurs `vigil_*` arrêtés, leurs volumes, `/home/debian/vigil-infra`,
  `/home/debian/vigil-old-backup-2026-11-08.sql.gz`.
- **Relancer les conteneurs sur le VPS (après une modification de `vigil.env`)** : le compose utilise
  `ghcr.io/nizardv/vigil-app:${VIGIL_TAG:-latest}` et seul `vigil-deploy.sh` fixe `VIGIL_TAG`. Un simple
  `docker compose up -d` relance l'image `latest`, PLUS ANCIENNE (incident du 2026-11-13). Toujours :
  `VIGIL_TAG=$(docker inspect -f '{{.Config.Image}}' vigil-web-1 | cut -d: -f2) docker compose --env-file vigil.env up -d web worker`
- Runbooks dans `docs/runbooks/`.

## Notion

Base « 🧠 Personal OS » : voir le skill `vigil-notion`. Les pages doivent refléter l'état réel du code ;
ne marque pas un projet « Terminé » sans vérifier.

## Skills et specs

- `skills/vigil-module/` — créer un module Django au bon gabarit
- `skills/vigil-notion/` — lire/écrire la base Notion sans casser son schéma
- `docs/discord.md` — structure du serveur Discord, un webhook par salon (`DISCORD_WEBHOOK_<NOM>`)
- `specs/` — une spec par chantier (`audit-vps`, `audit-github`). Lis la spec avant de coder.

## Pièges connus

- **Les tests n'ont pas le droit d'accéder au réseau** (`core/test_runner.py`) : toute connexion sortante les fait échouer.
  Injecter les fonctions d'envoi/téléchargement (`send=`, `fetch=`) ; ne JAMAIS lier un client réseau en valeur par défaut
  d'un paramètre (il ne serait pas remplaçable par `mock.patch`) — résoudre à l'appel.
- Django 6 : `django.utils.timezone.utc` n'existe plus, utiliser `datetime.UTC`.
- Ne nomme pas une méthode de test `client` (masque `self.client` de Django).
- Admin (unfold, ADR 0006) : tout `ModelAdmin` hérite de `unfold.admin.ModelAdmin` ; pastilles via
  `@display(label={valeur: "danger"|"warning"|"info"|"success"})` en renvoyant `(valeur, libellé)`. Dans les gabarits,
  n'utiliser que des classes Tailwind présentes dans le CSS d'unfold (il est précompilé). Ses graphiques dessinent des
  barres de 4 px par défaut : passer `maxBarThickness` dans la série.
- Style : `ruff`, lignes de 120 caractères.

- **Les horaires des tâches planifiées sont en UTC** (Procrastinate), pas à l'heure de Paris : 05:00 UTC = 06:00
  en hiver. Toujours le préciser dans les messages et la documentation.

- `core` est aussi le nom d'un dossier sans `__init__` si on le crée avant `startapp` : crée l'app à la
  main ou via `startapp` sur un dossier inexistant.
- `PYTHONPATH=src` est nécessaire pour `lint-imports`.
- Le PostgreSQL de dev (`pgserver`) n'existe qu'en Python ≤ 3.12 : il tourne dans un environnement isolé
  (`--no-project`), jamais comme dépendance du projet. Son port change à chaque démarrage : toujours
  recharger `.pgdev.env`. Il n'a pas de base de fuseaux horaires : le script la fournit depuis `tzdata`.
- Un chemin d'import relatif au dossier du module (`from projects...`) passe `ruff` et les tests
  s'il n'est pas exécuté : chaque commande de management doit avoir un test qui l'appelle.
- Modèle Gemini : `gemini-3.5-flash-lite` (validé en réel ; `gemini-2.5-flash` est retiré, Google le redirige). Passer
  `thinking_level="minimal"` pour une sortie JSON : la réflexion est facturée et compte dans `maxOutputTokens`.
  `thinkingBudget: 0` est refusé (erreur 400). Tout appel passe par le budget quotidien (`core/ai_budget.py`).
- Les connexions « épinglées » (`core/netfetch.py`) doivent annoncer ALPN `http/1.1`, sinon certains sites (schneier.com)
  répondent 403.
- Le résumé filtre l'ancienneté sur la date de **publication** (à défaut de collecte) : un flux neuf contient des mois d'archives.
- Déploiement : `Dockerfile` + `infra/prod/` (compose, NGINX, `vigil-deploy.sh`, `backup.sh`) ; CI dans `.github/workflows/`.
  La sonde de santé est `/health/` (exemptée de la redirection HTTPS).
