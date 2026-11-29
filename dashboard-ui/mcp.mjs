// Astryx as an MCP server for coding agents (Claude Code reads ../.mcp.json): serves every astryx CLI command
// as an MCP tool over stdio, run from this folder so it sees our "audito" theme. Needs `npm install` here first.
import { spawn } from 'node:child_process';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const cli = join(here, 'node_modules', '@astryxdesign', 'cli', 'clients', 'cli', 'bin', 'astryx.mjs');
const child = spawn(process.execPath, [cli, 'mcp', ...process.argv.slice(2)], { cwd: here, stdio: 'inherit' });
child.on('exit', code => process.exit(code ?? 0));
