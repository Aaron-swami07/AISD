# UniSport AI

Open the parent folder's UniSport.code-workspace file in VS Code, or open this unisport folder directly.

Install Node.js 22 LTS or newer, then run these commands in VS Code's terminal.

```powershell
npm install
npm run dev
```

Open http://127.0.0.1:5173/ in your browser. Source edits update the development preview.

After installing dependencies, you can also press F5 and select Run UniSport AI to launch Microsoft Edge with the development server.

## Other commands

- `npm run build` generates the portable single-file website in dist/index.html.
- `npm run preview` serves the built website at http://127.0.0.1:4173/.
- `npm test` runs the business-rule tests.

The source lives in src. The project uses React, Vite, Tailwind, GSAP and raw WebGL.

Accounts and application data are stored in the current browser. Use test credentials. Administrator and coordinator demo links are available in the page footer when logged out. This project currently has no backend.
