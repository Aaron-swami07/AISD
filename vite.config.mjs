import {defineConfig} from 'vite';
import {readFile} from 'node:fs/promises';
import tailwind from 'tailwindcss';
import autoprefixer from 'autoprefixer';

export default defineConfig({
 plugins:[{
  name:'unisport-html',
  configureServer(server){
   server.watcher.add('src/carousel.html');
   server.watcher.on('change',file=>{
    if(file.endsWith('carousel.html'))server.ws.send({type:'full-reload'});
   });
   server.middlewares.use(async(req,res,next)=>{
    if(!['/','/verify-email'].includes(req.url?.split('?')[0]))return next();
    try{
     const shell=await readFile('src/carousel.html','utf8');
     const html=shell.replace('<!-- ACCOUNT_APP -->','<script type="module" src="/src/account.jsx"></script>');
     res.setHeader('Content-Type','text/html');
     res.end(await server.transformIndexHtml('/',html));
    }catch(error){next(error)}
   });
  }
 }],
 css:{postcss:{plugins:[tailwind({content:['./src/**/*.{jsx,js}'],corePlugins:{preflight:false}}),autoprefixer()]}},
 server:{host:'127.0.0.1',port:5173,strictPort:true,proxy:{'/api':process.env.UNISPORT_API_PROXY_TARGET||'http://127.0.0.1:8000'}},
 preview:{host:'127.0.0.1',port:4173,strictPort:true,proxy:{'/api':process.env.UNISPORT_API_PROXY_TARGET||'http://127.0.0.1:8000'}}
});
