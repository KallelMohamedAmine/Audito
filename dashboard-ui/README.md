# Audito dashboard UI

The dashboard that `audito run` writes (`dashboard.html`) is a React app built on [Astryx](https://github.com/facebook/astryx),
Meta's open-source design system. This folder is its source. `npm run build` writes two files,
`preaudit/render/vendor/dashboard.js` and `dashboard.css`, which the Python renderer inlines with the run data,
so the dashboard stays one offline file and running audits never needs Node.

## Build

```bash
cd dashboard-ui
npm install
npm run build        # writes ../preaudit/render/vendor/dashboard.{js,css}; commit both
```

Then re-render a run to look at it (or run `audito run` again) and open its `dashboard.html`.

## Layout

| Path | What it holds |
| --- | --- |
| `src/App.tsx` | Shell: black side navigation (nested dark theme), views, report menu, detail drawer |
| `src/views/` | Overview, System map, Findings, ANCS coverage, Action plan, Method, Detail drawer |
| `src/data.ts` | Reads `<script id="data">` and the shared helpers (severity, controls, ANCS links) |
| `src/app.css` | Brand colours, severity scale and motion (springs, reduced-motion fallback) |
| `themes/audito/` | The `audito` Astryx theme, made with the Astryx theme editor; `src/themes/audito/` is its generated copy |

## Brand

- Logo blue `#2868E1`, logo red `#D82E46`, logo black `#0C0C0C`.
- The mark and the wordmark are `preaudit/render/assets/logo.svg` and `wordmark.svg`. The renderer inlines them at
  render time, so swapping a file needs no rebuild. The mark keeps the classes `ring-red`, `ring-blue`, `lens-dot`
  and `handle` so it stays animated.
- Change the theme with the editor, never by hand, for example:
  `npx astryx experimental theme editor set audito accent '#2868E1'`, then look with `... show audito --png`.

## Astryx for coding agents

`../.mcp.json` registers Astryx as an MCP server (`node dashboard-ui/mcp.mjs`, which runs `astryx mcp` in this folder).
A new Claude Code session in the repo picks it up after `npm install` here. The same tools are on the command line:
`npx astryx component Table`, `npx astryx docs tokens`, `npx astryx build "<page idea>"`.
