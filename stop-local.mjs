import {writeFile} from 'node:fs/promises';
await writeFile(new URL('./backend/.local-ops/setup/local-stack.stop',import.meta.url),'');
console.log('UniSport shutdown requested. The API and lifecycle worker will finish their current work.');
