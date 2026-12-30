# ADR 0008 — Vigil, serveur de connexion des projets personnels privés (OpenID Connect)

- Statut : acceptée (2026-12-30)
- Complète : [ADR 0007](0007-authentification-renforcee.md) (double authentification)

## Contexte

Chaque projet personnel privé (Cultrack d'abord, puis MasterPiano…) aurait sinon ses propres comptes et mots de passe,
sans double authentification. Vigil a déjà un compte protégé par mot de passe, second facteur, blocage des tentatives
et alertes.

## Décision

Vigil devient fournisseur **OpenID Connect**, avec `django-allauth` (`allauth.idp.oidc`). Les projets n'ont plus de mot
de passe : ils renvoient vers Vigil, qui confirme l'identité.

- **Périmètre minimal**, choisi dans `core/sso.py` et `core/sso_urls.py` plutôt que par les adresses d'allauth : code
  d'autorisation, avec PKCE (S256) **et** secret d'application. Fermés : connexion par appareil, inscription automatique
  d'applications, jetons de renouvellement, introspection, déconnexion à distance, toutes les pages de compte d'allauth.
- **Second facteur inchangé** : la page d'autorisation est une page connectée comme une autre, donc couverte par
  `Require2FAMiddleware`. Aucun code n'est délivré à une session non validée.
- **Liste fermée d'applications**, créées dans Accès › Applications connectées. Droits imposés par le code, adresse de
  retour comparée au caractère près, secret affiché une seule fois (seule son empreinte est stockée), alerte Discord.
- **Pas d'écran de consentement** : ce sont nos propres applications, ajoutées à la main.
- **Données transmises** : identifiant interne, nom d'utilisateur, nom. Pas l'e-mail, que Vigil ne vérifie pas.
- **Clé de signature** RSA dans `VIGIL_OIDC_PRIVATE_KEY`. Absente : tout répond 404 et le reste de Vigil fonctionne.
  Illisible : le démarrage échoue, et le déploiement revient à la version précédente.

## Conséquences

- (+) Un seul mot de passe, un seul second facteur, un seul endroit à protéger.
- (−) **Vigil arrêté = plus de nouvelle connexion** aux projets ; les sessions déjà ouvertes chez eux continuent.
- (−) Le compte Vigil ouvre aussi tous les projets : sa protection (ADR 0007) devient plus importante encore.
- (−) Se déconnecter de Vigil ne déconnecte pas des projets, et inversement : chacun a sa propre session.
- (−) Tout compte Vigil peut se connecter à toutes les applications. Suffisant avec un seul compte ; à revoir avant d'en
  créer un second.
- (−) `allauth.account` est exigé par allauth : deux tables d'adresses e-mail, inutilisées.
- `prompt=login` est refusé, et `max_age` ignoré : Vigil ne redemande pas le mot de passe pendant une session.

## Alternatives écartées

- **django-oauth-toolkit** : ne déclare encore ni Django 6.1 ni Python 3.15.
- **Keycloak, Authentik** : un service de plus à héberger, mettre à jour et sauvegarder, pour un seul utilisateur.
- **Cookie partagé sur `.nizard.dev`** : chaque projet pourrait voler la session d'admin de Vigil.
- **Compte Google ou GitHub** : dépendance externe, alors que Vigil protège déjà un compte.
