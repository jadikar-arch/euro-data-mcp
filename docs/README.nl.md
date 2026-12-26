# Europa: Europese open data voor AI-assistenten

Europa is een [MCP](https://modelcontextprotocol.io)-server waarmee Claude, ChatGPT, Copilot, Cursor en andere AI-apps openbare gegevens van Europese statistiekbureaus en de EU vinden en ophalen. U vraagt in gewone taal, ook in het Nederlands; de assistent kiest de juiste tabel, haalt de cijfers op en noemt de bron.

**Bronnen:**
🇪🇺 Eurostat · European Parliament · data.europa.eu
🇩🇪 Destatis, GovData · 🇳🇱 CBS · 🇸🇪 SCB · 🇫🇮 Statistics Finland · 🇪🇪 Statistics Estonia · 🇱🇻 CSB
🇳🇴 SSB · 🇸🇮 SiStat · 🇨🇭 BFS (STAT-TAB)
🇮🇸 Hagstofa · 🇭🇷 DZS · 🇨🇾 CYSTAT · 🇲🇰 MakStat · 🇲🇩 NBS · 🇽🇰 ASK

## Voorbeeldvragen

- *Hoeveel inwoners heeft Amsterdam?*
- *Inflatie in Nederland*
- *Vergelijk de werkloosheid in Noorwegen, Zwitserland en Slovenië*

Deze grafiek is gemaakt met alleen gegevens uit de tools van Europa:

![](https://raw.githubusercontent.com/jadikar-arch/euro-data-mcp/v0.6.1/docs/img/unemployment.png)

## Verbinden

Installeer eerst [uv](https://docs.astral.sh/uv/getting-started/installation/). Daarna:

**Claude Desktop**: *Instellingen → Ontwikkelaar → Configuratie bewerken*, voeg het volgende toe en start Claude opnieuw:

```json
{
  "mcpServers": {
    "europa": { "command": "uvx", "args": ["europa-mcp"] }
  }
}
```

**Claude Code**:

```bash
claude mcp add europa -- uvx europa-mcp
```

**Andere MCP-apps**: start het commando `uvx europa-mcp` (stdio). Web-apps (claude.ai, ChatGPT) hebben Europa nodig op een server, met een URL die eindigt op `/mcp`.

---

Elk antwoord eindigt met een `source:`-regel (link en licentie). De gegevens worden ongewijzigd doorgegeven. Onafhankelijk open-sourceproject (EUPL-1.2), niet verbonden aan de EU of een statistiekbureau.

Volledige handleiding (alle apps, tips, licenties): [README (English)](https://github.com/jadikar-arch/euro-data-mcp/blob/v0.6.1/README.md)
