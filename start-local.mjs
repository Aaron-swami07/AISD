import {spawn,spawnSync} from 'node:child_process';
import {writeFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
const root=fileURLToPath(new URL('.',import.meta.url));
const backend=path.join(root,'backend');
const python=path.join(backend,'.venv',process.platform==='win32'?'Scripts':'bin',process.platform==='win32'?'python.exe':'python');
const existing=spawnSync(python,['-B','-m','ops.run_local_stack','--status'],{cwd:backend,encoding:'utf8',windowsHide:true,timeout:15000});
if(existing.status===0){
 console.log('UniSport is already running: http://127.0.0.1:5173/');
}else{
 const child=spawn(python,['-u','-B','-m','ops.run_local_stack','--run'],{cwd:backend,stdio:'inherit',windowsHide:true});
 child.on('error',()=>{console.error('Cannot start UniSport. Check backend/.venv and the local setup guide.');process.exitCode=1;});
 child.on('exit',code=>{process.exitCode=code??1;});
 let stopping=false;
 const stop=async()=>{if(stopping)return;stopping=true;await writeFile(path.join(backend,'.local-ops','setup','local-stack.stop'),'');};
 process.on('SIGINT',stop);process.on('SIGTERM',stop);
}
