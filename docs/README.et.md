# Europa: Euroopa avaandmed tehisintellekti assistentidele

Europa on [MCP](https://modelcontextprotocol.io) server, mille abil Claude, ChatGPT, Copilot, Cursor ja teised tehisintellekti rakendused leiavad ja toovad Euroopa statistikaametite ja ELi avalikke andmeid. Küsige tavalises keeles, ka eesti keeles; assistent valib õige tabeli, toob arvud ja nimetab allika.

**Allikad:**
🇪🇺 Eurostat · European Parliament · data.europa.eu
🇩🇪 Destatis, GovData · 🇳🇱 CBS · 🇸🇪 SCB · 🇫🇮 Statistics Finland · 🇪🇪 Statistics Estonia · 🇱🇻 CSB
🇳🇴 SSB · 🇸🇮 SiStat · 🇨🇭 BFS (STAT-TAB)
🇮🇸 Hagstofa · 🇭🇷 DZS · 🇨🇾 CYSTAT · 🇲🇰 MakStat · 🇲🇩 NBS · 🇽🇰 ASK

## Näidisküsimused

- *Rahvaarv Tallinnas*
- *Töötuse määr Eestis*
- *Tarbijahinnaindeks Eestis*

See joonis on tehtud ainult Europa enda tööriistadega saadud andmetest:

![](https://raw.githubusercontent.com/jadikar-arch/euro-data-mcp/v0.6.1/docs/img/unemployment.png)

## Ühendamine

Paigaldage kõigepealt [uv](https://docs.astral.sh/uv/getting-started/installation/). Seejärel:

**Claude Desktop**: *Seaded → Arendaja → Muuda seadistust*, lisage järgnev ja käivitage Claude uuesti:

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

**Muud MCP rakendused**: käivitage käsk `uvx europa-mcp` (stdio). Veebirakendused (claude.ai, ChatGPT) vajavad Europat serveris, aadressiga, mis lõpeb `/mcp`.

---

Iga vastus lõpeb `source:` reaga (link ja litsents). Andmed edastatakse muutmata kujul. Sõltumatu avatud lähtekoodiga projekt (EUPL-1.2), ei ole seotud ELi ega ühegi statistikaametiga.

Täielik juhend (kõik rakendused, nõuanded, litsentsid): [README (English)](https://github.com/jadikar-arch/euro-data-mcp/blob/v0.6.1/README.md)
