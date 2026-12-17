import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { timingSafeEqual } from 'node:crypto';
const root=path.resolve('dist');
const backend=new URL(process.env.BACKEND_URL || 'http://backend.railway.internal:8000');
const types={'.html':'text/html; charset=utf-8','.js':'text/javascript','.css':'text/css','.json':'application/json','.svg':'image/svg+xml','.png':'image/png','.ico':'image/x-icon','.woff2':'font/woff2','.jpg':'image/jpeg'};
const equal=(a,b)=>{const x=Buffer.from(a),y=Buffer.from(b);return x.length===y.length&&timingSafeEqual(x,y)};
http.createServer((req,res)=>{
 const pathname=new URL(req.url,'http://localhost').pathname;
 if(pathname==='/healthz'){res.writeHead(200);return res.end('ok')}
 const user=process.env.PORTAL_USER,password=process.env.PORTAL_PASSWORD;
 if(!user||!password){res.writeHead(503);return res.end('Portal access is not configured')}
 const expected='Basic '+Buffer.from(user+':'+password).toString('base64');
 if(!equal(req.headers.authorization||'',expected)){res.writeHead(401,{'WWW-Authenticate':'Basic realm="Portal de Materiais"','Cache-Control':'no-store'});return res.end('Autenticacao necessaria')}
 if(pathname==='/api'||pathname.startsWith('/api/')){
  const headers={...req.headers,host:backend.host};delete headers.authorization;
  const upstream=http.request({hostname:backend.hostname,port:backend.port||80,path:req.url,method:req.method,headers},r=>{res.writeHead(r.statusCode||502,r.headers);r.pipe(res)});
  upstream.on('error',()=>{if(!res.headersSent)res.writeHead(502);res.end('Backend indisponivel')});req.pipe(upstream);return;
 }
 let file;try{file=path.resolve(root,'.'+decodeURIComponent(pathname))}catch{res.writeHead(400);return res.end()}
 if(file!==root&&!file.startsWith(root+path.sep)){res.writeHead(403);return res.end()}
 if(!fs.existsSync(file)||!fs.statSync(file).isFile())file=path.join(root,'index.html');
 res.writeHead(200,{'Content-Type':types[path.extname(file)]||'application/octet-stream','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'});fs.createReadStream(file).pipe(res);
}).listen(Number(process.env.PORT||3000),'0.0.0.0');
