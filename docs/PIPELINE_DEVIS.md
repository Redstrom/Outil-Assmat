# Pipeline Devis ‚‚‚Äö¨‚‚Ç¨ù Automatismes par statut

> R√©f√©rence unique pour comprendre ce que l'outil fait AUTOMATIQUEMENT quand
> un devis change de statut. Source de v√©rit√© : `app/backend/main.py`
> (endpoint `PATCH /api/devis/{id}`) et `app/backend/database.py` (`DEVIS_STATUTS`).

## Les 5 statuts

| Statut | Libell√© UI | Sens m√©tier |
|---|---|---|
| `contact` | Contact | Premier contact parent (par d√©faut √† la cr√©ation) |
| `entretien` | Entretien | RDV d'entretien physique ou t√©l√©phonique pr√©vu/r√©alis√© |
| `devis_envoye` | Devis envoy√© | Le devis a √©t√© envoy√© aux parents |
| `accord` | Accord | Les parents ont accept√© le devis |
| `refuse` | Refus√© | Les parents ont refus√© le devis |

## Dates remplies automatiquement

Quand l'utilisateur change le statut via le menu d√©roulant d'un devis
(front : `devisStatutChange`), la date du jour est inscrite dans le champ
chronologique correspondant :

| Statut choisi | Champ mis √† `date.today()` |
|---|---|
| `entretien` | `date_entretien` |
| `devis_envoye` | `date_envoi_devis` |
| `accord` ou `refuse` | `date_reponse_parents` |

Le champ `date_premier_contact` est rempli √† la cr√©ation du devis (date du jour).

## Effets de bord au passage √† `accord` (CRITIQUE)

C'est l'√©tape qui transforme un devis en **famille en attente** dans
l'outil. Concr√®tement, quand un devis passe √† `accord` :

1. **Statut de la famille li√©** : si le devis a un `family_id` ET que la
   famille est en `pending` ou `draft`, elle **reste** dans son statut
   (l'activation se fait plus tard, voir ci-dessous). Si la famille est
   d√©j√† `active` ou `closed`, elle n'est **pas** retouch√©e.
2. **Date de contrat** : si la famille n'a pas encore de
   `contract_start_date` ET que le devis renseigne `enfant_naissance`,
   on initialise la date de contrat √† aujourd'hui.
3. **Hypoth√®ses du devis recopi√©es** dans la famille (tarif horaire,
   entretien, parent isol√©, revenus CAF/fiscaux) ET dans une
   `FamilyTariff` (incluant le tarif repas).
4. Le devis est li√© √† la famille pour de bon (l'ID famille est conserv√©).

**Cons√©quence** : l'outil ne passe **jamais** une famille directement √†
`active` au moment de l'accord. C'est la date de d√©but de contrat qui
d√©clenche l'activation (voir section suivante).

## Effets de bord au passage √† `refuse`

Aucun effet de bord. Le devis est marqu√© refus√©, la date de r√©ponse est
renseign√©e, mais la famille reste dans son statut courant. Aucune
suppression automatique.

## Cycle de vie typique d'un devis

```
   [Cr√©ation du devis]
          ‚‚‚Ç¨ù‚‚Ç¨≈°
          ‚‚‚Ç¨‚Äúº
      contact ‚‚‚Ç¨ù‚‚Äö¨‚‚‚Ç¨ù‚‚Äö¨‚‚‚Ç¨ù‚‚Äö¨‚‚‚Ç¨ù‚‚Äö¨‚‚‚Ç¨‚Äú∫ entretien ‚‚‚Ç¨ù‚‚Äö¨‚‚‚Ç¨ù‚‚Äö¨‚‚‚Ç¨ù‚‚Äö¨‚‚‚Ç¨ù‚‚Äö¨‚‚‚Ç¨‚Äú∫ devis_envoye ‚‚‚Ç¨ù‚‚Äö¨‚‚‚Ç¨ù‚‚Äö¨‚‚‚Ç¨ù‚‚Äö¨‚‚‚Ç¨ù¨‚‚‚Ç¨ù‚‚Äö¨‚‚‚Ç¨‚Äú∫ accord ‚‚‚Ç¨ù‚‚Äö¨‚‚‚Ç¨ù‚‚Äö¨‚‚‚Ç¨‚Äú∫ [famille en attente]
                                                     ‚‚‚Ç¨ù‚‚Ç¨≈°
                                                     ‚‚‚Ç¨ù‚‚Ç¨ù‚‚‚Ç¨ù‚‚Äö¨‚‚‚Ç¨‚Äú∫ refuse   ‚‚‚Ç¨ù‚‚Äö¨‚‚‚Ç¨ù‚‚Äö¨‚‚‚Ç¨‚Äú∫ [statu quo]

   [Famille en attente] ‚‚‚Ç¨ù‚‚Äö¨‚‚‚Ç¨ù‚‚Äö¨‚‚‚Ç¨ù‚‚Äö¨‚‚‚Ç¨‚Äú∫ date de d√©but de contrat atteinte ‚‚‚Ç¨ù‚‚Äö¨‚‚‚Ç¨ù‚‚Äö¨‚‚‚Ç¨ù‚‚Äö¨‚‚‚Ç¨‚Äú∫ [famille active]
                                                                       ‚‚‚Ç¨ù‚‚Ç¨≈°
                                                                       ‚‚‚Ç¨‚Äúº
                                                  date de fin de contrat atteinte
                                                                       ‚‚‚Ç¨ù‚‚Ç¨≈°
                                                                       ‚‚‚Ç¨‚Äúº
                                                                [famille cl√¥tur√©e]
```

## Activation / cl√¥ture automatiques des familles

Ind√©pendamment du pipeline devis, l'outil synchronise automatiquement le
statut des familles en fonction des dates de contrat. Cette logique est
d√©clench√©e √† chaque appel qui touche aux familles (liste familles,
pointages, mensualisation‚‚‚Äö¨¶) :

1. **Activation** : toute famille en `pending` ou `draft` dont la
   `contract_start_date` est atteinte (‚‚‚Ç¨∞§ aujourd'hui) passe √† `active`.
2. **Cl√¥ture** : toute famille en `active` dont la `contract_end_date`
   est d√©pass√©e (< aujourd'hui) passe √† `closed`. La date de fin
   effective est alors `contract_end_date` (ou aujourd'hui si elle est
   dans le futur, pour r√©tro-compatibilit√©).

Cela permet :

- d'activer automatiquement une famille le jour J de son contrat sans
  intervention manuelle, m√™me si l'utilisatrice oublie de faire passer
  son devis √† `accord` ;
- de cl√¥turer automatiquement une famille √† la fin de son contrat (fin
  d'ann√©e scolaire, d√©m√©nagement, etc.).

Source : `app/backend/main.py` (boucle `_auto_update_family_status` appel√©e
depuis `list_families`, `loadFamilies`, les endpoints de pointage et la
mensualisation).

## Suppression d'un devis

- `DELETE /api/devis/{id}` ne supprime **que** le devis.
- Si le devis est li√© √† une famille (`family_id` non null), **la famille
  est conserv√©e** (cf. confirmation explicite c√¥t√© UI).
- Aucune action sur les paiements / pointages / contrats enfants.

## Cas particuliers

- **Devis sans famille li√©e** (`family_id` null) : c'est une
  pr√©-inscription ¬´ simple ¬ª. Le passage √† `accord` ne cr√©e pas de
  famille automatiquement. L'utilisatrice doit cr√©er la famille
  s√©par√©ment.
- **Devis avec `family_name` libre √† la cr√©ation** : si la famille n'existe
  pas, l'outil la cr√©e avec les hypoth√®ses du devis (tarif horaire,
  entretien, repas, parent isol√©, revenus CAF/fiscaux) en `pending`. Elle
  deviendra `active` automatiquement le jour de son `contract_start_date`.
- **Devis refus√© puis r√©-ouvert** : il suffit de re-passer le statut
  (ex. `refuse` ‚‚‚Ç¨†‚‚Ç¨‚Ñ¢ `contact`) ‚‚‚Äö¨‚‚Ç¨ù les dates ne sont pas √©cras√©es par
  l'outil (seules les dates associ√©es au nouveau statut sont mises √†
  jour si le code les renseigne).
