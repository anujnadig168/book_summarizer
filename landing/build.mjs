// Puts the site together in site/: this page at the front, and the demo of the app in app/.
import { execFileSync } from 'node:child_process';
import { cpSync, existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

process.chdir(fileURLToPath(new URL('.', import.meta.url)));

const DEMO = '../frontend/build-demo';
if (!existsSync(`${DEMO}/index.html`)) {
  throw new Error('Build the demo first: run "npm run build:demo" in the frontend directory.');
}

const page = readFileSync('index.html', 'utf8');
const BROWSER_STYLES = /<!-- Compiles the classes[^]*?<style type="text\/tailwindcss">([^]*?)<\/style>/;
const [, styles] = page.match(BROWSER_STYLES);
const css = execFileSync('npx', ['--no-install', 'tailwindcss', '-i', '-', '--minify'], {
  input: `@import "tailwindcss" source(none);\n@source "./index.html";\n${styles}`,
  encoding: 'utf8',
  stdio: ['pipe', 'pipe', 'inherit'],
});

rmSync('site', { recursive: true, force: true });
mkdirSync('site');
writeFileSync('site/index.html', page.replace(BROWSER_STYLES, () => `<style>${css.trim()}</style>`));
cpSync(DEMO, 'site/app', { recursive: true });
