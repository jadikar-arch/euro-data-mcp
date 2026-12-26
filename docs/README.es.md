# Europa: datos abiertos europeos para asistentes de IA

Europa es un servidor [MCP](https://modelcontextprotocol.io) que permite a Claude, ChatGPT, Copilot, Cursor y otras aplicaciones de IA encontrar y obtener datos públicos de las oficinas de estadística europeas y de la UE. Se pregunta en lenguaje natural, también en español; el asistente elige la tabla adecuada, obtiene las cifras y cita la fuente. Para España responde con Eurostat.

**Fuentes:**
🇪🇺 Eurostat · European Parliament · data.europa.eu
🇩🇪 Destatis, GovData · 🇳🇱 CBS · 🇸🇪 SCB · 🇫🇮 Statistics Finland · 🇪🇪 Statistics Estonia · 🇱🇻 CSB
🇳🇴 SSB · 🇸🇮 SiStat · 🇨🇭 BFS (STAT-TAB)
🇮🇸 Hagstofa · 🇭🇷 DZS · 🇨🇾 CYSTAT · 🇲🇰 MakStat · 🇲🇩 NBS · 🇽🇰 ASK

## Preguntas de ejemplo

- *Tasa de paro en España*
- *Esperanza de vida en España*
- *Compara el paro en Noruega, Suiza y Eslovenia*

Este gráfico se hizo solo con datos obtenidos con las herramientas de Europa:

![](https://raw.githubusercontent.com/jadikar-arch/euro-data-mcp/v0.6.1/docs/img/unemployment.png)

## Conexión

Instale primero [uv](https://docs.astral.sh/uv/getting-started/installation/). Después:

**Claude Desktop**: *Ajustes → Desarrollador → Editar configuración*, añada lo siguiente y reinicie Claude:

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

**Otras aplicaciones MCP**: ejecute el comando `uvx europa-mcp` (stdio). Las aplicaciones web (claude.ai, ChatGPT) necesitan Europa en un servidor, con una URL que termine en `/mcp`.

---

Cada respuesta termina con una línea `source:` (enlace y licencia). Los datos se transmiten sin cambios. Proyecto de código abierto independiente (EUPL-1.2), sin relación con la UE ni con ninguna oficina de estadística.

Guía completa (todas las aplicaciones, consejos, licencias): [README (English)](https://github.com/jadikar-arch/euro-data-mcp/blob/v0.6.1/README.md)
