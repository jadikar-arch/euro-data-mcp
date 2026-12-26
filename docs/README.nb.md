# Europa: europeiske åpne data for KI-assistenter

Europa er en [MCP](https://modelcontextprotocol.io)-server som lar Claude, ChatGPT, Copilot, Cursor og andre KI-apper finne og hente offentlige data fra europeiske statistikkbyråer og EU. Du spør med vanlige ord, også på norsk; assistenten velger riktig tabell, henter tallene og oppgir kilden.

**Kilder:**
🇪🇺 Eurostat · European Parliament · data.europa.eu
🇩🇪 Destatis, GovData · 🇳🇱 CBS · 🇸🇪 SCB · 🇫🇮 Statistics Finland · 🇪🇪 Statistics Estonia · 🇱🇻 CSB
🇳🇴 SSB · 🇸🇮 SiStat · 🇨🇭 BFS (STAT-TAB)
🇮🇸 Hagstofa · 🇭🇷 DZS · 🇨🇾 CYSTAT · 🇲🇰 MakStat · 🇲🇩 NBS · 🇽🇰 ASK

## Eksempelspørsmål

- *Hvor mange innbyggere har Bergen?*
- *Arbeidsledighet i Norge*
- *Inflasjon i Norge*

Denne grafen er laget kun med data hentet med Europas egne verktøy:

![](https://raw.githubusercontent.com/jadikar-arch/euro-data-mcp/v0.6.1/docs/img/unemployment.png)

## Koble til

Installer først [uv](https://docs.astral.sh/uv/getting-started/installation/). Deretter:

**Claude Desktop**: *Innstillinger → Utvikler → Rediger konfigurasjon*, legg til følgende og start Claude på nytt:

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

**Andre MCP-apper**: kjør kommandoen `uvx europa-mcp` (stdio). Nettapper (claude.ai, ChatGPT) trenger Europa på en server, med en URL som slutter på `/mcp`.

---

Hvert svar slutter med en `source:`-linje (lenke og lisens). Dataene videreformidles uendret. Uavhengig åpen kildekode (EUPL-1.2), uten tilknytning til EU eller noe statistikkbyrå.

Fullstendig veiledning (alle apper, tips, lisenser): [README (English)](https://github.com/jadikar-arch/euro-data-mcp/blob/v0.6.1/README.md)
