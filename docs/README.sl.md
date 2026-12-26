# Europa: evropski odprti podatki za asistente UI

Europa je strežnik [MCP](https://modelcontextprotocol.io), s katerim Claude, ChatGPT, Copilot, Cursor in druge aplikacije UI najdejo in pridobijo javne podatke evropskih statističnih uradov in EU. Sprašujete v običajnem jeziku, tudi v slovenščini; asistent izbere pravo tabelo, pridobi številke in navede vir.

**Viri:**
🇪🇺 Eurostat · European Parliament · data.europa.eu
🇩🇪 Destatis, GovData · 🇳🇱 CBS · 🇸🇪 SCB · 🇫🇮 Statistics Finland · 🇪🇪 Statistics Estonia · 🇱🇻 CSB
🇳🇴 SSB · 🇸🇮 SiStat · 🇨🇭 BFS (STAT-TAB)
🇮🇸 Hagstofa · 🇭🇷 DZS · 🇨🇾 CYSTAT · 🇲🇰 MakStat · 🇲🇩 NBS · 🇽🇰 ASK

## Primeri vprašanj

- *Število prebivalcev Ljubljane*
- *Brezposelnost v Sloveniji*
- *Inflacija v Sloveniji*

Ta graf je narejen samo s podatki, pridobljenimi z orodji Europa:

![](https://raw.githubusercontent.com/jadikar-arch/euro-data-mcp/v0.6.1/docs/img/unemployment.png)

## Povezava

Najprej namestite [uv](https://docs.astral.sh/uv/getting-started/installation/). Nato:

**Claude Desktop**: *Nastavitve → Razvijalec → Uredi konfiguracijo*, dodajte naslednje in znova zaženite Claude:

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

**Druge aplikacije MCP**: zaženite ukaz `uvx europa-mcp` (stdio). Spletne aplikacije (claude.ai, ChatGPT) potrebujejo Europo na strežniku, z URL-jem, ki se konča z `/mcp`.

---

Vsak odgovor se konča z vrstico `source:` (povezava in licenca). Podatki so posredovani nespremenjeni. Neodvisen odprtokodni projekt (EUPL-1.2), ni povezan z EU ali katerim koli statističnim uradom.

Celoten vodnik (vse aplikacije, nasveti, licence): [README (English)](https://github.com/jadikar-arch/euro-data-mcp/blob/v0.6.1/README.md)
