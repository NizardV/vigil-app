# ADR 0009 — Le projet comme entité centrale

- Statut : proposée (2026-12-30)
- Complète : [ADR 0001](0001-monolithe-modulaire-monorepo.md) (modules indépendants)

## Contexte

Vigil suit des dépôts (`projects`), des sites (`system`), des constats (`security`) et des applications connectées
(`core`), sans lien entre eux. Pour savoir où en est Cyna, il faut ouvrir plusieurs listes. La future interface doit
s'organiser par projet.

## Décision

1. **`core.Project`** (nom, description, application connectée) est le point commun. Il est dans `core` parce que
   plusieurs modules s'y rattachent et qu'un module n'en importe jamais un autre.
2. **Les modules pointent vers lui** par clé étrangère facultative (`TrackedRepo.project`, `SiteStatus.project`) ;
   `core` ne connaît pas leurs modèles. Supprimer un projet ne supprime ni ses dépôts ni ses sites.
3. **Un dépôt nouveau n'est pas rattaché d'office** : il est proposé (pastille du menu, filtre « À rattacher »), car un
   projet peut avoir plusieurs dépôts. Un dépôt peut être écarté (« hors projet »).
4. **Un dépôt absent de GitHub est marqué, puis retiré après 7 jours.** Un jeton qui perd l'accès aux dépôts privés les
   fait disparaître sans erreur : une suppression immédiate perdrait leur rattachement.
5. **Les sites surveillés sont en base**, modifiables dans l'admin. La variable `VIGIL_UPTIME_SITES` n'existe plus.

## Conséquences

- (+) Un projet se lit d'un seul endroit ; un dépôt renommé garde son projet (identifiant GitHub).
- (−) Les constats de sécurité restent liés par le nom du dépôt (`Finding.target`) ; à relier avec la nouvelle interface.
