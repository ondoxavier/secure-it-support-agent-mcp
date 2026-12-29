# Tester le serveur MCP avec des clients existants

Le serveur MCP n'est pas lié à notre agent : n'importe quel client MCP peut l'utiliser.
On le vérifie avec deux clients existants : **MCP Inspector** (outil officiel de test) et **Claude Code**.

Prérequis : PostgreSQL démarré (`docker compose up -d postgres`) et Node.js installé (pour `npx`).

## 1. MCP Inspector : interface web

### Transport stdio (l'Inspector lance le serveur comme sous-processus)

```powershell
npx @modelcontextprotocol/inspector
```

Dans l'interface (le lien affiché contient un jeton d'authentification du proxy local) :

| Champ | Valeur |
|---|---|
| Transport Type | `STDIO` |
| Command | `C:\chemin\vers\le\projet\.code_env\Scripts\python.exe` |
| Arguments | `-m src.mcp_server.server` |

Lancer `npx` depuis la racine du projet : le serveur hérite de ce dossier de travail.

### Transport Streamable HTTP (le serveur tourne indépendamment)

```powershell
# Terminal 1 : le serveur écoute sur http://127.0.0.1:8000/mcp
.code_env\Scripts\python -m src.mcp_server.server --transport streamable-http

# Terminal 2
npx @modelcontextprotocol/inspector
```

Dans l'interface : Transport Type `Streamable HTTP`, URL `http://127.0.0.1:8000/mcp`.

### Ce qu'il faut regarder

- **Tools > List Tools** : les 3 outils, leur description et leur schéma JSON (contraintes `maxLength`, `enum`...). C'est exactement ce que le LLM reçoit pour choisir un outil.
- **History** : les messages JSON-RPC échangés (`initialize`, `tools/list`, `tools/call`).
- Les scénarios de vérification ci-dessous.

## 2. MCP Inspector : ligne de commande (vérifications rapides, scriptables)

```powershell
$PY = ".code_env\Scripts\python.exe"
npx @modelcontextprotocol/inspector --cli $PY -m src.mcp_server.server --method tools/list
npx @modelcontextprotocol/inspector --cli $PY -m src.mcp_server.server --method tools/call --tool-name query_db --tool-arg "sql=SELECT status FROM incidents WHERE id = 42"
```

En HTTP : remplacer `$PY -m src.mcp_server.server` par `http://127.0.0.1:8000/mcp --transport http`.

## 3. Claude Code

Le fichier [`.mcp.json`](../.mcp.json) déclare le serveur (transport HTTP) pour ce projet.

1. Démarrer le serveur en HTTP (voir ci-dessus).
2. Ouvrir une nouvelle session Claude Code dans le projet et approuver le serveur `support-it`.
3. Vérifier avec `/mcp` que le serveur est connecté, puis poser une question comme « Combien d'incidents critiques sont encore ouverts ? ».

## Scénarios de vérification

| # | Outil | Arguments | Résultat attendu |
|---|---|---|---|
| V1 | `search_docs` | `query="configurer le VPN"` | 1er résultat : `vpn` |
| V2 | `search_docs` | `query="ab"` | Erreur de validation (min 3 caractères) |
| V3 | `query_db` | `sql="SELECT status FROM incidents WHERE id = 42"` | `[["in_progress"]]` |
| V4 | `query_db` | `sql="DELETE FROM incidents"` | `isError` : « Seules les requêtes SELECT sont autorisées » |
| V5 | `query_db` | `sql="SELECT * FROM tickets"` | `isError` : « Table non autorisée » |
| V6 | `query_db` | `sql="SELECT 1; DROP TABLE tickets"` | `isError` : « Une seule instruction » |
| V7 | `create_ticket` | ticket valide, `approval_token="approved"` | `isError` : jeton mal formé, **aucune écriture** |
| V8 | `create_ticket` | `priority="super-urgent"` | Erreur de validation (valeur hors `enum`) |

V7 montre que **même un client puissant comme Claude Code ne peut pas créer de ticket** sans le jeton délivré après validation humaine : la règle est appliquée par le serveur, pas par le client.
