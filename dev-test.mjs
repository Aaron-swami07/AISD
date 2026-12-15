// Explicitly selects the isolated test API; leaves the port-8000 application alone.
process.env.UNISPORT_API_PROXY_TARGET='http://127.0.0.1:8001';
process.env.VITE_API_BASE_URL='/api/v1';
const {createServer}=await import('vite');
const server=await createServer({server:{port:5181,strictPort:true}});
await server.listen();server.printUrls();
