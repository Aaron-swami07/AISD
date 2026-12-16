import {spawn} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import path from 'node:path';
const backend=fileURLToPath(new URL('./backend/',import.meta.url));
const python=path.join(backend,'.venv',process.platform==='win32'?'Scripts':'bin',process.platform==='win32'?'python.exe':'python');
const child=spawn(python,['-B','-m','ops.local_console'],{cwd:backend,stdio:'inherit',windowsHide:true});
child.on('error',()=>{console.error('Local verification helper could not start.');process.exitCode=1;});
child.on('exit',code=>{process.exitCode=code??1;});
