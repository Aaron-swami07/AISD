import {readFile} from 'node:fs/promises';
const config=JSON.parse(await readFile(new URL('../vercel.json',import.meta.url),'utf8'));
const destination=config.rewrites.find(rule=>rule.source==='/api/:path*')?.destination;
let valid=false;
try {
 const url=new URL(destination);
 valid=url.protocol==='https:' && !url.username && !url.password &&
  !/REPLACE|localhost|127\.0\.0\.1/i.test(url.hostname) &&
  url.pathname==='/api/:path*' && !url.search && !url.hash;
} catch {}
if(!valid) throw new Error('Set the approved HTTPS Railway API domain in vercel.json before deployment. No secrets belong in this file.');
console.log('Vercel API rewrite configuration validated.');
