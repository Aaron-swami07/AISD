import catalog from './demo-lobbies.json';
// Only explicitly seeded synthetic lobbies carry this label; never infer it
// from a sport, creator name or a real student's personal information.
export function isDemoLobby(id){return catalog.ids.includes(id);}
