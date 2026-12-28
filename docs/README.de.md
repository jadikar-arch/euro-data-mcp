# Europa: Europäische offene Daten für KI-Assistenten

Europa ist ein [MCP](https://modelcontextprotocol.io)-Server, mit dem Claude, ChatGPT, Copilot, Cursor und andere KI-Apps öffentliche Daten europäischer Statistikämter und der EU finden und abrufen. Sie fragen in normaler Sprache, auch auf Deutsch; der Assistent wählt die passende Tabelle, holt die Zahlen und nennt die Quelle.

**Quellen:**
🇪🇺 Eurostat · European Parliament · data.europa.eu
🇩🇪 Destatis, GovData · 🇳🇱 CBS · 🇸🇪 SCB · 🇫🇮 Statistics Finland · 🇪🇪 Statistics Estonia · 🇱🇻 CSB
🇳🇴 SSB · 🇸🇮 SiStat · 🇨🇭 BFS (STAT-TAB)
🇮🇸 Hagstofa · 🇭🇷 DZS · 🇨🇾 CYSTAT · 🇲🇰 MakStat · 🇲🇩 NBS · 🇽🇰 ASK

## Beispielfragen

- *Arbeitslosenquote in Deutschland*
- *Wie viele Einwohner hat Zürich?*
- *Vergleiche die Arbeitslosigkeit in Norwegen, der Schweiz und Slowenien*

Diese Grafik wurde nur mit Daten aus Europas eigenen Werkzeugen erstellt:

![](https://raw.githubusercontent.com/jadikar-arch/euro-data-mcp/v0.6.1/docs/img/unemployment.png)

## Verbinden

Zuerst [uv](https://docs.astral.sh/uv/getting-started/installation/) installieren. Dann:

**Claude Desktop**: *Einstellungen → Entwickler → Konfiguration bearbeiten*, Folgendes einfügen und Claude neu starten:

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

**Andere MCP-Apps**: den Befehl `uvx europa-mcp` (stdio) starten. Web-Apps (claude.ai, ChatGPT) brauchen Europa auf einem Server mit einer URL, die auf `/mcp` endet.

---

Jede Antwort endet mit einer `source:`-Zeile (Link und Lizenz). Die Daten werden unverändert weitergegeben. Unabhängiges Open-Source-Projekt (EUPL-1.2), nicht mit der EU oder einem Statistikamt verbunden.

Vollständige Anleitung (alle Apps, Tipps, Lizenzen): [README (English)](https://github.com/jadikar-arch/euro-data-mcp/blob/v0.6.1/README.md)
