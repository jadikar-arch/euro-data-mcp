# Europa: Euroopan avoin data tekoälyavustajille

Europa on [MCP](https://modelcontextprotocol.io)-palvelin, jonka avulla Claude, ChatGPT, Copilot, Cursor ja muut tekoälysovellukset löytävät ja hakevat julkista dataa Euroopan tilastovirastoilta ja EU:lta. Kysy tavallisella kielellä, myös suomeksi; avustaja valitsee oikean taulukon, hakee luvut ja kertoo lähteen.

**Lähteet:**
🇪🇺 Eurostat · European Parliament · data.europa.eu
🇩🇪 Destatis, GovData · 🇳🇱 CBS · 🇸🇪 SCB · 🇫🇮 Statistics Finland · 🇪🇪 Statistics Estonia · 🇱🇻 CSB
🇳🇴 SSB · 🇸🇮 SiStat · 🇨🇭 BFS (STAT-TAB)
🇮🇸 Hagstofa · 🇭🇷 DZS · 🇨🇾 CYSTAT · 🇲🇰 MakStat · 🇲🇩 NBS · 🇽🇰 ASK

## Esimerkkikysymyksiä

- *Kuinka monta asukasta Helsingissä on?*
- *Työttömyysaste Suomessa*

Tämä kuva on tehty pelkästään Europan omilla työkaluilla haetusta datasta:

![](https://raw.githubusercontent.com/jadikar-arch/euro-data-mcp/v0.6.1/docs/img/unemployment.png)

## Käyttöönotto

Asenna ensin [uv](https://docs.astral.sh/uv/getting-started/installation/). Sitten:

**Claude Desktop**: *Asetukset → Kehittäjä → Muokkaa asetuksia*, lisää seuraava ja käynnistä Claude uudelleen:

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

**Muut MCP-sovellukset**: käynnistä komento `uvx europa-mcp` (stdio). Verkkosovellukset (claude.ai, ChatGPT) tarvitsevat Europan palvelimelle, osoitteeseen joka päättyy `/mcp`.

---

Jokainen vastaus päättyy `source:`-riviin (linkki ja lisenssi). Data välitetään muuttamattomana. Itsenäinen avoimen lähdekoodin projekti (EUPL-1.2), ei EU:n eikä minkään tilastoviraston hanke.

Täydellinen ohje (kaikki sovellukset, vinkit, lisenssit): [README (English)](https://github.com/jadikar-arch/euro-data-mcp/blob/v0.6.1/README.md)
