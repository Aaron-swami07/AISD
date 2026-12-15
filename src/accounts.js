import {createAuthClient} from './auth-api.mjs';
export const auth=createAuthClient({base:import.meta.env.VITE_API_BASE_URL||'/api/v1',storage:window.sessionStorage,onExpired:()=>window.dispatchEvent(new Event('unisport-auth-expired'))});
export const logout=()=>auth.logout();
export const current=()=>auth.current();
