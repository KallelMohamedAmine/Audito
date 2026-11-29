// Builds the Audito dashboard (React + Astryx) into two files that the Python renderer inlines into
// dashboard.html: preaudit/render/vendor/dashboard.js and dashboard.css. Run: npm run build
import { build } from 'esbuild';
import { readFileSync, writeFileSync } from 'node:fs';

const OUT = '../preaudit/render/vendor';
await build({
  entryPoints: ['src/main.tsx'],
  outfile: `${OUT}/dashboard.js`,
  bundle: true,
  minify: true,
  format: 'iife',
  jsx: 'automatic',
  target: ['chrome120', 'edge120', 'firefox121', 'safari17'],
  loader: { '.woff2': 'dataurl', '.svg': 'text' },
  define: { 'process.env.NODE_ENV': '"production"' },
  legalComments: 'eof',
  banner: { js: '/*! Audito dashboard. Bundles React (MIT), Astryx by Meta (MIT), Cytoscape.js by the Cytoscape Consortium (MIT). */',
            css: '/*! Audito dashboard. Astryx by Meta (MIT); Manrope font (SIL Open Font License 1.1). */' },
  logLevel: 'info',
});
// The bundle is inlined in a <script>: never let it close the tag early.
const js = `${OUT}/dashboard.js`;
writeFileSync(js, readFileSync(js, 'utf8').replace(/<\/(script)/gi, '<\/$1'));
