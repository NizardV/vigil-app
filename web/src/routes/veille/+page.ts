import { get, type Watch } from '#lib/api.ts';

export const load = async ({ fetch, url }: { fetch: typeof globalThis.fetch; url: URL }) => {
	const saved = url.searchParams.has('plus-tard');
	const theme = Number(url.searchParams.get('thematique')) || null;
	const query = saved ? '?saved=true' : theme ? `?theme=${theme}` : '';
	return { saved, theme, watch: await get<Watch>(`/watch${query}`, fetch) };
};
