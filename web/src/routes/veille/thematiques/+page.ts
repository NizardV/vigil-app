import { get, type Theme } from '#lib/api.ts';

export const load = async ({ fetch }: { fetch: typeof globalThis.fetch }) => ({
	themes: await get<Theme[]>('/watch/themes', fetch)
});
