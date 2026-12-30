import type { components } from './api-types';

type Schemas = components['schemas'];
export type Overview = Schemas['Overview'];
export type ProjectDetail = Schemas['ProjectDetail'];
export type Finding = Schemas['FindingOut'];
export type Site = Schemas['Site'];

/** Lit l'API. Session expirée : la page est rechargée, et Django renvoie vers la connexion. */
export async function get<T>(path: string, fetcher: typeof fetch): Promise<T> {
	const response = await fetcher(`/api${path}`);
	if (response.status === 401 || response.redirected) {
		location.reload();
		return new Promise(() => {}); // la page se recharge : ne rien afficher entre-temps
	}
	if (!response.ok) throw new Error(`Vigil a répondu ${response.status}`);
	return response.json();
}
