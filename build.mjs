import {build} from 'vite';
import {readFile,writeFile,mkdir} from 'node:fs/promises';
import tailwind from 'tailwindcss';
import autoprefixer from 'autoprefixer';
const result=await build({
 define:{'process.env.NODE_ENV':'"production"'},
 css:{postcss:{plugins:[tailwind({content:['./src/**/*.{jsx,js}'],corePlugins:{preflight:false}}),autoprefixer()]}},
 build:{write:false,lib:{entry:'src/account.jsx',name:'AccountPages',formats:['iife']},minify:'esbuild'}
});
const files=[result].flat().flatMap(r=>r.output);
const code=files.find(f=>f.type==='chunk').code;
const css=files.find(f=>f.fileName.endsWith('.css')).source;
const shell=await readFile('src/carousel.html','utf8');
const html=shell.replace('</head>',()=>'<style>'+css+'</style></head>').replace('<!-- ACCOUNT_APP -->',()=>'<script>'+code.replaceAll('</script','<\\/script')+'</script>');
await mkdir('dist',{recursive:true});
await writeFile('dist/index.html',html);

