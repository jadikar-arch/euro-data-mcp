# Europa: Eiropas atvērtie dati mākslīgā intelekta asistentiem

Europa ir [MCP](https://modelcontextprotocol.io) serveris, ar kuru Claude, ChatGPT, Copilot, Cursor un citas mākslīgā intelekta lietotnes atrod un iegūst Eiropas statistikas iestāžu un ES publiskos datus. Jautājiet parastā valodā, arī latviski; asistents izvēlas pareizo tabulu, iegūst skaitļus un norāda avotu.

**Avoti:**
🇪🇺 Eurostat · European Parliament · data.europa.eu
🇩🇪 Destatis, GovData · 🇳🇱 CBS · 🇸🇪 SCB · 🇫🇮 Statistics Finland · 🇪🇪 Statistics Estonia · 🇱🇻 CSB
🇳🇴 SSB · 🇸🇮 SiStat · 🇨🇭 BFS (STAT-TAB)
🇮🇸 Hagstofa · 🇭🇷 DZS · 🇨🇾 CYSTAT · 🇲🇰 MakStat · 🇲🇩 NBS · 🇽🇰 ASK

## Jautājumu piemēri

- *Iedzīvotāju skaits Rīgā*
- *Bezdarba līmenis Latvijā*
- *Inflācija Latvijā*

Šis attēls izveidots tikai ar datiem, kas iegūti ar Europa rīkiem:

![](https://raw.githubusercontent.com/jadikar-arch/euro-data-mcp/v0.6.1/docs/img/unemployment.png)

## Pieslēgšana

Vispirms instalējiet [uv](https://docs.astral.sh/uv/getting-started/installation/). Pēc tam:

**Claude Desktop**: *Iestatījumi → Izstrādātājs → Rediģēt konfigurāciju*, pievienojiet tālāk norādīto un restartējiet Claude:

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

**Citas MCP lietotnes**: palaidiet komandu `uvx europa-mcp` (stdio). Tīmekļa lietotnēm (claude.ai, ChatGPT) Europa jādarbina serverī, ar URL, kas beidzas ar `/mcp`.

---

Katra atbilde beidzas ar `source:` rindu (saite un licence). Dati tiek nodoti nemainīti. Neatkarīgs atvērtā pirmkoda projekts (EUPL-1.2), nav saistīts ar ES vai kādu statistikas iestādi.

Pilna rokasgrāmata (visas lietotnes, padomi, licences): [README (English)](https://github.com/jadikar-arch/euro-data-mcp/blob/v0.6.1/README.md)
