# Europa: europeiska öppna data för AI-assistenter

Europa är en [MCP](https://modelcontextprotocol.io)-server som låter Claude, ChatGPT, Copilot, Cursor och andra AI-appar hitta och hämta offentliga data från europeiska statistikmyndigheter och EU. Du frågar med vanliga ord, även på svenska; assistenten väljer rätt tabell, hämtar siffrorna och anger källan.

**Källor:**
🇪🇺 Eurostat · European Parliament · data.europa.eu
🇩🇪 Destatis, GovData · 🇳🇱 CBS · 🇸🇪 SCB · 🇫🇮 Statistics Finland · 🇪🇪 Statistics Estonia · 🇱🇻 CSB
🇳🇴 SSB · 🇸🇮 SiStat · 🇨🇭 BFS (STAT-TAB)
🇮🇸 Hagstofa · 🇭🇷 DZS · 🇨🇾 CYSTAT · 🇲🇰 MakStat · 🇲🇩 NBS · 🇽🇰 ASK

## Exempelfrågor

- *Hur många invånare har Göteborg?*
- *Arbetslöshet i Sverige*
- *Befolkning i Stockholm*

Diagrammet är gjort enbart med data hämtade med Europas egna verktyg:

![](https://raw.githubusercontent.com/jadikar-arch/euro-data-mcp/v0.6.1/docs/img/unemployment.png)

## Anslut

Installera först [uv](https://docs.astral.sh/uv/getting-started/installation/). Sedan:

**Claude Desktop**: *Inställningar → Utvecklare → Redigera konfiguration*, lägg till följande och starta om Claude:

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

**Andra MCP-appar**: kör kommandot `uvx europa-mcp` (stdio). Webbappar (claude.ai, ChatGPT) behöver Europa på en server, med en URL som slutar på `/mcp`.

---

Varje svar slutar med en `source:`-rad (länk och licens). Data lämnas vidare oförändrade. Oberoende öppen källkod (EUPL-1.2), utan koppling till EU eller någon statistikmyndighet.

Fullständig guide (alla appar, tips, licenser): [README (English)](https://github.com/jadikar-arch/euro-data-mcp/blob/v0.6.1/README.md)
