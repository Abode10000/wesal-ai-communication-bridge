// Runs the Tailwind CSS watcher and the Vite dev server together.
import { spawn } from 'node:child_process';

const opts = { stdio: 'inherit', shell: true };
const css = spawn('node scripts/build-css.mjs --watch', opts);
const vite = spawn('npx vite', opts);
const stop = () => { css.kill(); vite.kill(); process.exit(); };
process.on('SIGINT', stop);
vite.on('exit', stop);
