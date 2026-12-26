# Europa: dati aperti europei per gli assistenti IA

Europa è un server [MCP](https://modelcontextprotocol.io) che permette a Claude, ChatGPT, Copilot, Cursor e ad altre app di IA di trovare e scaricare i dati pubblici degli istituti di statistica europei e dell'UE. Si chiede in linguaggio naturale, anche in italiano; l'assistente sceglie la tabella giusta, recupera i numeri e cita la fonte.

**Fonti:**
🇪🇺 Eurostat · European Parliament · data.europa.eu
🇩🇪 Destatis, GovData · 🇳🇱 CBS · 🇸🇪 SCB · 🇫🇮 Statistics Finland · 🇪🇪 Statistics Estonia · 🇱🇻 CSB
🇳🇴 SSB · 🇸🇮 SiStat · 🇨🇭 BFS (STAT-TAB)
🇮🇸 Hagstofa · 🇭🇷 DZS · 🇨🇾 CYSTAT · 🇲🇰 MakStat · 🇲🇩 NBS · 🇽🇰 ASK

## Esempi di domande

- *Popolazione di Lugano*
- *Pernottamenti in Svizzera*
- *Tasso di disoccupazione in Italia*

Questo grafico è stato creato solo con dati ottenuti dagli strumenti di Europa:

![](https://raw.githubusercontent.com/jadikar-arch/euro-data-mcp/v0.6.1/docs/img/unemployment.png)

## Collegamento

Installare prima [uv](https://docs.astral.sh/uv/getting-started/installation/). Poi:

**Claude Desktop**: *Impostazioni → Sviluppatore → Modifica configurazione*, aggiungere quanto segue e riavviare Claude:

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

**Altre app MCP**: eseguire il comando `uvx europa-mcp` (stdio). Le app web (claude.ai, ChatGPT) richiedono Europa su un server, con un URL che termina con `/mcp`.

---

Ogni risposta termina con una riga `source:` (link e licenza). I dati sono trasmessi senza modifiche. Progetto open source indipendente (EUPL-1.2), non collegato all'UE né ad alcun istituto di statistica.

Guida completa (tutte le app, consigli, licenze): [README (English)](https://github.com/jadikar-arch/euro-data-mcp/blob/v0.6.1/README.md)
