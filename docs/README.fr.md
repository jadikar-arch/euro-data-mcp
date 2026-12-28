# Europa : les données ouvertes européennes pour les assistants IA

Europa est un serveur [MCP](https://modelcontextprotocol.io) qui permet à Claude, ChatGPT, Copilot, Cursor et d'autres applications d'IA de trouver et de récupérer les données publiques des offices statistiques européens et de l'UE. Vous posez votre question en langage courant, aussi en français ; l'assistant choisit le bon tableau, récupère les chiffres et cite la source.

**Sources:**
🇪🇺 Eurostat · European Parliament · data.europa.eu
🇩🇪 Destatis, GovData · 🇳🇱 CBS · 🇸🇪 SCB · 🇫🇮 Statistics Finland · 🇪🇪 Statistics Estonia · 🇱🇻 CSB
🇳🇴 SSB · 🇸🇮 SiStat · 🇨🇭 BFS (STAT-TAB)
🇮🇸 Hagstofa · 🇭🇷 DZS · 🇨🇾 CYSTAT · 🇲🇰 MakStat · 🇲🇩 NBS · 🇽🇰 ASK

## Exemples de questions

- *Population de Genève*
- *Nuitées hôtelières en Suisse*
- *Salaires en Suisse*
- *Taux de chômage en France*

Ce graphique a été réalisé uniquement avec des données obtenues par les outils d'Europa :

![](https://raw.githubusercontent.com/jadikar-arch/euro-data-mcp/v0.6.1/docs/img/unemployment.png)

## Connexion

Installez d'abord [uv](https://docs.astral.sh/uv/getting-started/installation/). Ensuite :

**Claude Desktop** : *Réglages → Développeur → Modifier la configuration*, ajoutez ce qui suit, puis redémarrez Claude :

```json
{
  "mcpServers": {
    "europa": { "command": "uvx", "args": ["europa-mcp"] }
  }
}
```

**Claude Code** :

```bash
claude mcp add europa -- uvx europa-mcp
```

**Autres applications MCP** : lancez la commande `uvx europa-mcp` (stdio). Les applications web (claude.ai, ChatGPT) ont besoin d'Europa sur un serveur, avec une URL qui se termine par `/mcp`.

---

Chaque réponse se termine par une ligne `source:` (lien et licence). Les données sont transmises sans modification. Projet open source indépendant (EUPL-1.2), sans lien avec l'UE ni avec un office statistique.

Guide complet (toutes les applications, conseils, licences) : [README (English)](https://github.com/jadikar-arch/euro-data-mcp/blob/v0.6.1/README.md)
