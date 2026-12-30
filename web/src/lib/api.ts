import type { components } from './api-types';

type Schemas = components['schemas'];
export type Overview = Schemas['Overview'];
export type ProjectDetail = Schemas['ProjectDetail'];
export type Finding = Schemas['FindingOut'];
export type Site = Schemas['Site'];
export type Watch = Schemas['Watch'];
export type WatchItem = Schemas['Item'];
export type Story = Schemas['StoryRow'];
export type StoryDetail = Schemas['StoryDetail'];
export type Theme = Schemas['ThemeOut'];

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

/** Modifie des données. Lève une erreur dont le message peut être affiché tel quel. */
export async function send<T = void>(path: string, body: object = {}, method = 'POST'): Promise<T> {
	const token = document.cookie.match(/(?:^|; )csrftoken=([^;]+)/)?.[1] ?? '';
	let response: Response;
	try {
		response = await fetch(`/api${path}`, {
			method,
			headers: { 'Content-Type': 'application/json', 'X-CSRFToken': token },
			body: JSON.stringify(body)
		});
	} catch {
		throw new Error('Vigil ne répond pas. Réessaie dans un instant.');
	}
	if (response.status === 401 || response.redirected) {
		location.reload();
		return new Promise(() => {});
	}
	if (!response.ok) {
		const detail = (await response.json().catch(() => null))?.detail;
		throw new Error(typeof detail === 'string' ? detail : "La modification n'a pas été enregistrée.");
	}
	return response.status === 204 ? (undefined as T) : response.json();
}
