# Connexion des projets personnels par Vigil

Décision et limites : [ADR 0008](../adr/0008-serveur-de-connexion-openid-connect.md).

## Allumer le serveur de connexion (une fois)

Sur le VPS. La clé va directement dans `vigil.env`, sans être affichée :

```
cd ~/vigil
grep -c '^VIGIL_OIDC_PRIVATE_KEY=.' vigil.env     # doit afficher 0 : ne pas remplacer une clé existante par mégarde
cp -p vigil.env vigil.env.avant-oidc
docker compose --env-file vigil.env exec -T web python manage.py generate_oidc_key >> vigil.env
export VIGIL_TAG="$(cat .current-tag)"            # sans cette ligne, Compose lancerait l'image « latest »
docker compose --env-file vigil.env up -d
curl -s https://vigil.nizard.dev/.well-known/openid-configuration
```

La sauvegarde de `vigil.env` n'est pas nécessaire pour cette clé : en cas de perte, en créer une autre suffit.

## Ajouter un projet

1. Vigil › Accès › Applications connectées › Ajouter : nom, et adresse de retour exacte
   (projet .NET : `https://<projet>.nizard.dev/signin-oidc`).
2. Copier l'identifiant (« Client ID ») et le secret, **affiché une seule fois**, dans le fichier `.env` du projet.
3. Côté projet : adresse du serveur `https://vigil.nizard.dev`, type de réponse `code`, PKCE activé, droits
   `openid profile`. Reconnaître l'utilisateur par `sub`, jamais par son nom.

## En cas de problème

| Situation | Action |
|---|---|
| Secret perdu ou divulgué | Applications connectées › cocher le projet › « Renouveler le secret » |
| Couper un projet | Supprimer son application (les sessions ouvertes chez lui durent jusqu'à leur fin) |
| Clé de signature divulguée | Supprimer la ligne de `vigil.env`, puis refaire « Allumer » ; les projets relisent la clé seuls |
| « Connexion refusée » | La page dit pourquoi ; le plus souvent, l'adresse de retour n'est pas exactement la même |
