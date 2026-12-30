# ADR 0010 — Une veille qui suggère, Discord qui prévient

- Statut : proposée (2026-12-30)
- Remplace : le résumé Discord hebdomadaire de `modules/watch`

## Contexte

La veille envoyait des articles sur Discord une fois par semaine, sur trois thèmes fixes. Elle ne donnait pas envie de
lire et ne couvrait que l'informatique.

## Décision

1. **La lecture se fait sur `/veille`** : les sujets du moment (plusieurs sources qui racontent la même chose), puis « Pour toi ».
2. **Discord prévient** : deux messages par jour au plus, entre 8 h et 22 h (heure de Paris), avec un lien. Seule exception :
   un paquet installé sur le serveur est touché.
3. **Les thématiques sont au choix** : un catalogue à cocher, et n'importe quel sujet ajouté par son nom.
4. **Le classement est calculé sans IA**, à partir des avis, des lectures et des technologies des projets : il est
   explicable (chaque suggestion donne sa raison) et réagit dès le clic. Une part est réservée aux thématiques peu lues.
5. **L'IA a un budget quotidien** (`AI_DAILY_BUDGET`, 0,15 $), vérifié avant chaque appel. Les articles sont analysés par
   lots de 15, les plus récents d'abord.
6. **« Touché / pas touché »** compare les paquets cités à ceux relevés par l'audit du serveur. Sans relevé de moins de
   trois jours, rien n'est affiché : l'absence d'information n'est pas une bonne nouvelle.

## Conséquences

- (+) Coût borné quel que soit le nombre de thématiques. Mesuré : 0,076 $ pour 223 articles, 0,003 $ par regroupement.
- (−) Budget atteint : les articles restants attendent le lendemain, ou sortent s'ils ont plus de trois jours.
- (−) Le nom d'un paquet ne dit pas si la version installée est touchée : la note invite à vérifier.
- (−) Les images viennent des sites d'origine (chargées sans référent) ; la durée des vidéos n'est pas dans les flux.
