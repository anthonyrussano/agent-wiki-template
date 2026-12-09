#!/usr/bin/env node
'use strict';

// Entry point for the wiki CLI that keeps stdout clean (no Hexo INFO logs), so
// `--json` output can be piped straight into other tools. Works from any
// directory: `node source/bin/wiki.js context "Project Name"`.
// The same commands are available as `npx hexo wiki ...` from source/.

const path = require('node:path');
const { parseArgs } = require('node:util');


// Exit quietly when output is piped into a command that stops reading (head, grep -m).
process.stdout.on('error', error => {
  if (error.code === 'EPIPE') process.exit(0);
  throw error;
});

const OPTIONS = {
  help: { type: 'boolean', short: 'h' },
  json: { type: 'boolean' },
  remote: { type: 'string' },
  list: { type: 'boolean' },
  all: { type: 'boolean' },
  strict: { type: 'boolean' },
  'dry-run': { type: 'boolean' },
  debug: { type: 'boolean' },
  limit: { type: 'string' },
  days: { type: 'string' },
  title: { type: 'string' },
  project: { type: 'string' },
  category: { type: 'string' },
  tags: { type: 'string' },
  description: { type: 'string' },
  status: { type: 'string' },
  overview: { type: 'boolean' },
  file: { type: 'string' },
  base: { type: 'string' },
  fetch: { type: 'boolean' },
  citations: { type: 'boolean' },
  failed: { type: 'boolean' },
  url: { type: 'string' },
  artifact: { type: 'string' },
  article: { type: 'string' },
  reason: { type: 'string' },
  date: { type: 'string' },
  'stale-days': { type: 'string' }
};

function parseCliArgs(argv) {
  // Allow unquoted `-exclude` terms in `wiki search` (for example `search docker -nginx`)
  // while keeping strict option parsing for all known flags and other subcommands.
  if (argv[0] === 'search') {
    const knownFlags = new Set(Object.keys(OPTIONS).map(name => `--${name}`));
    const stringFlags = new Set(Object.entries(OPTIONS).filter(([, spec]) => spec.type === 'string').map(([name]) => `--${name}`));
    const knownShort = new Set(['-h']);
    const flagArgs = [];
    const queryTerms = ['search'];
    for (let i = 1; i < argv.length; i++) {
      const arg = argv[i];
      if (arg === '--') {
        queryTerms.push(...argv.slice(i + 1));
        break;
      }
      const eq = arg.indexOf('=');
      const key = eq === -1 ? arg : arg.slice(0, eq);
      if (knownFlags.has(key) || knownShort.has(arg)) {
        flagArgs.push(arg);
        if (eq === -1 && stringFlags.has(key) && i + 1 < argv.length) {
          flagArgs.push(argv[++i]);
        }
      } else {
        queryTerms.push(arg);
      }
    }
    const { values } = parseArgs({ args: flagArgs, options: OPTIONS, allowPositionals: true });
    return { values, positionals: queryTerms };
  }
  return parseArgs({ args: argv, allowPositionals: true, options: OPTIONS });
}

const { values, positionals } = parseCliArgs(process.argv.slice(2));

(async () => {
  if (values.help || !positionals.length || positionals[0] === 'help') {
    const { HELP } = require('../lib/cli');
    process.stdout.write(HELP);
    return;
  }
  if (values.remote) {
    if (positionals[0] !== 'search') throw new Error('Remote mode supports bounded search only');
    const { remoteSearch } = require('./wiki-remote');
    process.stdout.write(JSON.stringify(await remoteSearch(values.remote, positionals.slice(1).join(' '), values.limit)) + '\n');
    return;
  }
  const Hexo = require('hexo');
  const hexo = new Hexo(path.resolve(__dirname, '..'), { silent: !values.debug, debug: Boolean(values.debug) });
  await hexo.init();
  await hexo.call('wiki', { _: positionals, ...values });
  await hexo.exit();
})().catch(error => {
  process.stderr.write(`${error.stack || error.message}\n`);
  process.exit(1);
});
