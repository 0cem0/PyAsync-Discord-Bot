# PyAsync Discord Bot

🇫🇷 Version Française | [🇬🇧 Read in English](README.md)

> Un bot Discord léger et 100% asynchrone en Python, démontrant l'utilisation de requêtes API non-bloquantes et la gestion de tâches simultanées.

Ce projet démontre comment créer un bot Discord en Python capable de gérer de multiples tâches en simultané sans bloquer la boucle d'événements (Event Loop) grâce à `asyncio`.

---

## Fonctionnalités

- **Architecture Asynchrone** : Conçu avec `discord.py` et `aiohttp` pour des performances optimales.
- **Réponse Automatique** : Écoute du chat et interaction basique (détection de mots-clés).
- **Minuteur Non-Bloquant** : Lancement de minuteurs en arrière-plan permettant au bot de continuer à répondre aux autres utilisateurs.
- **Audit anti-raid** : repère les failles de configuration d'un serveur et explique comment les corriger.
- **Tracker Crypto en Direct** : Interrogation asynchrone de l'API publique CoinGecko pour récupérer le prix en euros de n'importe quelle cryptomonnaie.

---

## Installation

1. **Installer les dépendances** :
   ```bash
   pip install -r requirements.txt
   ```

2. **Configuration du Token** :
   - Créez un fichier `.env` à côté de `script.py`
   - Ajoutez la ligne `DISCORD_TOKEN=votre_token` (token généré sur le portail développeur Discord). Ne le publiez jamais.

3. **Inviter le bot** (remplacez `VOTRE_ID` par l'Application ID) :
   ```
   https://discord.com/oauth2/authorize?client_id=VOTRE_ID&scope=bot+applications.commands&permissions=536890400
   ```

---

## Utilisation

Lancez le bot directement depuis votre terminal :

```bash
python script.py
```

### Liste des commandes

| Commande | Exemple | Description |
| :--- | :--- | :--- |
| `!ping` | `!ping` | Renvoie la latence actuelle du bot en millisecondes. |
| `!timer` | `!timer 10` | Lance un compte à rebours asynchrone du nombre de secondes indiqué. |
| `!crypto` | `!crypto bitcoin` | Récupère et affiche le prix en temps réel de la cryptomonnaie spécifiée (en euros). |

---

## Audit anti-raid

Commandes réservées aux administrateurs :

| Commande | Description |
| :--- | :--- |
| `/audit` | Rapport des failles, visible seulement par vous. |
| `/alertes` | Choisit le salon privé qui reçoit les nouvelles failles (sinon MP au propriétaire). |

Un audit automatique a lieu au démarrage, toutes les 6 heures et après un changement sur le serveur.

Il vérifie le niveau de vérification, la 2FA des modérateurs, les permissions de @everyone et des membres, les bots administrateurs, AutoMod, le mode lent, les webhooks, les invitations et les rôles distribués à l'accueil. Il ne modifie rien.

Si le rôle de vos membres ne s'appelle pas « Membre », « Member » ou « Vérifié », ajoutez son nom en minuscules dans `NOMS_ROLES_MEMBRES` (`audit.py`).

Les permissions « Gérer le serveur » et « Gérer les webhooks » servent uniquement à lire. Sans elles, les vérifications concernées sont indiquées comme non faites.

---

## Prérequis API Discord
Assurez-vous d'avoir activé le **Message Content Intent** dans la section *Bot* du Discord Developer Portal pour que les commandes puissent être lues correctement.
