# Europa: European open data for AI assistants

<!-- mcp-name: io.github.jadikar-arch/europa-mcp -->

**Read this in:** [Deutsch](https://github.com/jadikar-arch/euro-data-mcp/blob/v0.6.1/docs/README.de.md) · [Français](https://github.com/jadikar-arch/euro-data-mcp/blob/v0.6.1/docs/README.fr.md) · [Italiano](https://github.com/jadikar-arch/euro-data-mcp/blob/v0.6.1/docs/README.it.md) · [Español](https://github.com/jadikar-arch/euro-data-mcp/blob/v0.6.1/docs/README.es.md) · [Nederlands](https://github.com/jadikar-arch/euro-data-mcp/blob/v0.6.1/docs/README.nl.md) · [Svenska](https://github.com/jadikar-arch/euro-data-mcp/blob/v0.6.1/docs/README.sv.md) · [Norsk](https://github.com/jadikar-arch/euro-data-mcp/blob/v0.6.1/docs/README.nb.md) · [Suomi](https://github.com/jadikar-arch/euro-data-mcp/blob/v0.6.1/docs/README.fi.md) · [Eesti](https://github.com/jadikar-arch/euro-data-mcp/blob/v0.6.1/docs/README.et.md) · [Latviešu](https://github.com/jadikar-arch/euro-data-mcp/blob/v0.6.1/docs/README.lv.md) · [Slovenščina](https://github.com/jadikar-arch/euro-data-mcp/blob/v0.6.1/docs/README.sl.md)

Europa is an [MCP](https://modelcontextprotocol.io) server that lets Claude, ChatGPT, Copilot,
Cursor and other AI apps find and fetch public data from European statistics offices and EU
sources. You ask in plain language; the assistant picks a dataset, gets the figures and names the source.

| | Sources |
|---|---|
| 🇪🇺 **EU** | Eurostat, European Commission, European Parliament, data.europa.eu |
| 🇩🇪 **Germany** | Destatis, GovData |
| 🇳🇱 **Netherlands** | CBS (Statistics Netherlands) |
| 🇸🇪 **Sweden** | SCB (Statistics Sweden) |
| 🇫🇮 **Finland** | StatFin (Statistics Finland) |
| 🇪🇪 **Estonia** | Statistics Estonia |
| 🇱🇻 **Latvia** | CSB (Central Statistical Bureau) |
| 🇳🇴 **Norway** | SSB (Statistics Norway) |
| 🇸🇮 **Slovenia** | SiStat (Statistical Office of the Republic of Slovenia) |
| 🇨🇭 **Switzerland** | BFS (Swiss Federal Statistical Office), STAT-TAB |
| 🇮🇸 **Iceland** | Hagstofa (Statistics Iceland) |
| 🇭🇷 **Croatia** | DZS (Croatian Bureau of Statistics) |
| 🇨🇾 **Cyprus** | CYSTAT (Statistical Service of Cyprus) |
| 🇲🇰 **North Macedonia** | MakStat (State Statistical Office) |
| 🇲🇩 **Moldova** | NBS (National Bureau of Statistics of the Republic of Moldova) |
| 🇽🇰 **Kosovo** | ASK (Kosovo Agency of Statistics) |

Ask *"which countries do you cover?"* to list them. Other EU/EEA countries are covered by Eurostat.

Example questions: *"Compare unemployment in Germany, France and the Netherlands"*,
*"What was German inflation last month?"*, *"How many people live in Amsterdam?"*, *"Population of Bergen and Trondheim"*, *"How did Parliament vote on 8 July?"*

> Independent open-source project (EUPL-1.2), not affiliated with the EU or any statistics office.
> Data is passed on unchanged, with a `source:` link and licence in every answer.

## See it work

Every number below was fetched through Europa's own MCP tools (no other data), then plotted with Plotly by
[`docs/charts.py`](https://github.com/jadikar-arch/euro-data-mcp/blob/v0.6.1/docs/charts.py). The source line under each chart is the one the tool returned.

**Eurostat, four countries in one call:** `stats_data("eu", "une_rt_m", {"geo": ["NO", "CH", "SI", "EU27_2020"], …})`

![Unemployment rate in Norway, Switzerland, Slovenia and the EU, last 36 months](https://raw.githubusercontent.com/jadikar-arch/euro-data-mcp/v0.6.1/docs/img/unemployment.png)

**Three national offices, the latest city figures:** `stats_data` for `no`, `si` and `ch`

![Population of the largest cities of Norway, Switzerland and Slovenia](https://raw.githubusercontent.com/jadikar-arch/euro-data-mcp/v0.6.1/docs/img/cities.png)

**A national series:** `stats_data("ch", "1003020000_102", …)`, Swiss hotel nights per year, with the 2020 drop

![Hotel overnight stays in Switzerland per year, 2015 to 2025](https://raw.githubusercontent.com/jadikar-arch/euro-data-mcp/v0.6.1/docs/img/swiss-hotel-nights.png)

## Ask in your language

Questions work in the languages of the countries covered, not only in English. Europa translates the topic
words, recognises city and country names in their local forms (*Suomessa*, *Sloveniji*, *Genève*) and leads with
the national office. Each example below was tested (`eval/run_eval.py --set readme`) and returns the right office's table in the first three results. Without a country in the question, the EU-wide Eurostat table may come first.

| Language | Example question | Answered from |
|---|---|---|
| Deutsch | *Arbeitslosenquote in Deutschland* · *Wie viele Einwohner hat Zürich?* | Destatis · BFS |
| Français | *Nuitées hôtelières en Suisse* · *Taux de chômage en France* | BFS · Eurostat |
| Italiano | *Popolazione di Lugano* · *Tasso di disoccupazione in Italia* | BFS · Eurostat |
| Español | *Tasa de paro en España* · *Esperanza de vida en España* | Eurostat |
| Nederlands | *Hoeveel inwoners heeft Amsterdam?* · *Inflatie in Nederland* | CBS |
| Svenska | *Hur många invånare har Göteborg?* · *Arbetslöshet i Sverige* | SCB |
| Norsk | *Hvor mange innbyggere har Bergen?* · *Inflasjon i Norge* | SSB |
| Suomi | *Kuinka monta asukasta Helsingissä on?* · *Työttömyysaste Suomessa* | Statistics Finland |
| Eesti | *Rahvaarv Tallinnas* · *Töötuse määr Eestis* | Statistics Estonia |
| Latviešu | *Iedzīvotāju skaits Rīgā* · *Inflācija Latvijā* | CSB |
| Slovenščina | *Število prebivalcev Ljubljane* · *Brezposelnost v Sloveniji* | SiStat |
| Íslenska | *Hversu margir búa í Reykjavík?* · *Hvað er atvinnuleysi á Íslandi?* | Hagstofa |
| Hrvatski | *Koliko stanovnika ima Zagreb?* · *Kolika je stopa nezaposlenosti u Hrvatskoj?* · *Inflacija u Hrvatskoj* | DZS |
| Ελληνικά | *Πόσος είναι ο πληθυσμός της Κύπρου;* · *Ποσοστό ανεργίας στην Κύπρο* | CYSTAT |
| Македонски | *Колку е невработеноста во Македонија?* · *просечна плата* | MakStat |
| Română | *Care este rata șomajului în Moldova?* · *Câți locuitori are Chișinăul?* | NBS Moldova |
| Shqip | *Popullsia e Prishtinës* · *Inflacioni në Kosovë* · *Norma e papunësisë* | ASK |

**Countries without their own office** (French, Italian, Spanish, Portuguese, Polish, Czech, Slovak, Hungarian,
Lithuanian, Bulgarian, Danish, Greek ...): everyday questions on the main topics (population, unemployment, inflation,
wages, GDP, house prices, births, life expectancy, tourism nights, exports and imports) are understood and answered from
Eurostat, e.g. *Quante persone vivono in Italia?*, *Taxa de desemprego em Portugal*, *Ceny bytů v Česku*. Other topics
and other words: ask in English. Not covered as question languages: Maltese, Finnish-Swedish variants and smaller
languages not listed above; Estonian, Latvian, Slovenian, Croatian, Romanian, Albanian, Macedonian, Icelandic,
Norwegian, Swedish, Finnish, Dutch and German questions go to their national office as before.

`find_data(topic, country=…)` takes an ISO2 code or the country's name (`se`, `Sweden`, `Kosovo`) and then lists that
country's own office plus the EU-wide sources, never another country's national tables. The United Kingdom
(`UK`/`GB`) is rejected with a reason: it left the EU, so Eurostat has no current UK figures, and no UK office is connected.
A misspelt word that finds nothing gets a *did you mean* suggestion.

Tables keep the language their office publishes them in (Destatis, CBS and BFS: German or Dutch; the others: English);
the assistant translates the answer for you.

---

## Connect it

There are two ways to connect:

- **Desktop apps** (Claude Desktop, Claude Code, VS Code, Cursor) run Europa on your own computer.
- **Web apps** (claude.ai, ChatGPT) need Europa running on a server, reachable at a URL ending in `/mcp`.

### Desktop apps

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) first:

```bash
# Mac / Linux
curl -LsSf https://astral.sh/uv/install.sh | sh
# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

**Claude Desktop**: open **Settings → Developer → Edit Config**, add the following, then restart Claude completely:

```json
{
  "mcpServers": {
    "europa": {
      "command": "uvx",
      "args": ["europa-mcp@latest"]
    }
  }
}
```

Use `europa-mcp@latest`: plain `uvx europa-mcp` keeps running an old cached version.

**Cursor**: put the same JSON in `~/.cursor/mcp.json`.

**VS Code (Copilot)**: create `.vscode/mcp.json`, then click **Start** and use Copilot Chat in **Agent** mode:

```json
{
  "servers": {
    "europa": { "type": "stdio", "command": "uvx", "args": ["europa-mcp@latest"] }
  }
}
```

**Claude Code**:

```bash
claude mcp add europa -- uvx europa-mcp@latest
```

**Any other MCP app**: run the command `uvx europa-mcp@latest` (stdio).

### Web apps

**claude.ai**: **Customize → Connectors → Add custom connector**. Name it *Europa*, paste your
`https://<your-server>/mcp` URL and click **Add**. In a chat, enable it under **+ → Connectors**.

**ChatGPT**: **Settings → Apps → Advanced settings**, turn on **Developer mode**, then **Create**
a connector with your `https://<your-server>/mcp` URL and authentication **None**. Enable it in a chat.
(Custom connectors are not available on every ChatGPT plan.)

Running the hosted connector yourself: redeploy with 0.7.x and set the confirmation key once, `cd deploy/cloudflare && npx wrangler secret put EUROPA_CONFIRM_KEY` (32+ characters), so confirmations survive restarts.

---

## What it does

- `find_data` ranks datasets across all sources and asks which country first when the question does not say.
- `ask_user` asks you back (card, pop-up or chat) and, before numbers are shown, lets you confirm each dataset once.
- `stats_search`, `stats_describe`, `stats_codes` and `stats_data` take a country first (`eu`, `de`, `nl`, `se`, …) and work the same for every statistics office; other tools cover agri-food, the European Parliament, data.europa.eu and GovData.
- Every answer carries a citation block and ends with a "How this was done" summary.
- Settings (for people who run their own server): `EUROPA_REQUIRE_CONFIRMATION=0` turns the confirmation check off; `EUROPA_CONFIRM_KEY` (32+ characters) signs confirmations so they survive restarts. See [DEVELOPMENT.md](https://github.com/jadikar-arch/euro-data-mcp/blob/main/DEVELOPMENT.md).

## Tips

- The first question works at once: Europa ships a snapshot of its table index (dated in the answer) and refreshes it
  from the live sources in the background. Sweden's office limits requests, so its live refresh takes about 12 minutes
  the first time; until then the snapshot is used.
- If the assistant doesn't use the tools, add *"use the europa tools"* to your question.
- Mac: if the app can't find `uvx`, replace `"uvx"` with the full path from `which uvx`.

## Known limits

- The question card and the table/chart views are not yet verified in every MCP Apps host; where a host shows neither, the pop-up or a numbered list in the chat is used.
- Hiding the app-only `record_answer` tool from the model depends on the host; the one-time code on each card is a second line of defence.
- The hand check in a real MCP Apps host is still to do. The security of the card path assumes the host hides app-only tools (`record_answer`) and does not pass `structuredContent` to the model.
- Chart points do not show quality flags (provisional, estimate); the table does.
- Button words beyond English and German are machine-written.

## Developers

Architecture, tools, configuration and tests: see [DEVELOPMENT.md](https://github.com/jadikar-arch/euro-data-mcp/blob/main/DEVELOPMENT.md).
Changes: [CHANGELOG.md](https://github.com/jadikar-arch/euro-data-mcp/blob/main/CHANGELOG.md).

## Licence

Code: [EUPL-1.2](https://github.com/jadikar-arch/euro-data-mcp/blob/main/LICENSE). Data: [Eurostat](https://ec.europa.eu/eurostat), the European Commission,
the [European Parliament](https://data.europarl.europa.eu), [data.europa.eu](https://data.europa.eu)
(CC BY 4.0 / Commission reuse policy), [Destatis](https://www.destatis.de) and
[GovData](https://www.govdata.de) (Datenlizenz Deutschland or per-dataset licence) and
[CBS](https://www.cbs.nl) (CC BY 4.0), [SCB](https://www.scb.se) (CC0),
[Statistics Finland](https://stat.fi) (CC BY 4.0), [Statistics Estonia](https://stat.ee) (CC BY-SA 4.0), the
[Latvian Central Statistical Bureau](https://stat.gov.lv) (reuse with attribution, terms like CC BY 4.0),
[Statistics Norway](https://www.ssb.no) (CC BY 4.0), the [Statistical Office of the Republic of Slovenia](https://www.stat.si)
(free reuse with attribution), the [Swiss Federal Statistical Office](https://www.bfs.admin.ch) (open use, source required),
[Statistics Iceland](https://hagstofa.is) (CC BY 4.0), the [Croatian Bureau of Statistics](https://dzs.gov.hr) (source must be named),
the [Statistical Service of Cyprus](https://www.cystat.gov.cy) (free reuse, source acknowledged), the
[State Statistical Office of North Macedonia](https://www.stat.gov.mk) (no licence stated, source cited), the
[National Bureau of Statistics of Moldova](https://statistica.gov.md) (CC BY 4.0) and the
[Kosovo Agency of Statistics](https://ask.rks-gov.net) (no copyright declared, source cited).
