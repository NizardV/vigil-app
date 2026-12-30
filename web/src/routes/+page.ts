import { get, type Overview } from '#lib/api.ts';

export const load = ({ fetch }: { fetch: typeof globalThis.fetch }) => get<Overview>('/overview', fetch);
