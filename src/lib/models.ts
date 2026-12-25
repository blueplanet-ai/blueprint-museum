import { getCollection, type CollectionEntry } from 'astro:content';

export type Model = CollectionEntry<'models'>;
export type History = CollectionEntry<'histories'>['data'];

/** The photo history of a model, if it has a history.json. */
export const getHistory = async (m: Model): Promise<History | undefined> => (await getCollection('histories')).find((h) => h.id === m.id)?.data;

const statusOrder = { published: 0, workshop: 1, planned: 2 } as const;

/** Published exhibits first (most recently added first), then models in the workshop, then planned ones in build order. */
export async function getModels(): Promise<Model[]> {
  const all = await getCollection('models');
  const order = (m: Model) => m.data.order ?? Infinity;
  const added = (m: Model) => m.data.added?.getTime() ?? 0;
  return all.sort(
    (a, b) =>
      statusOrder[a.data.status] - statusOrder[b.data.status] ||
      (a.data.status === 'published' ? added(b) - added(a) : order(a) - order(b)) ||
      b.data.sortYear - a.data.sortYear,
  );
}

export const base = import.meta.env.BASE_URL.replace(/\/?$/, '/');

/** Site path (under base) of a file the asset step copied to public/models/<slug>/. */
export const assetPath = (m: Model, file: string) => `models/${m.id}/${file}`;
export const assetUrl = (m: Model, file: string) => base + assetPath(m, file);
export const pageUrl = (m: Model) => `${base}models/${m.id}/`;

export const statusLabel = { published: 'Open', workshop: 'In the workshop', planned: 'Planned' } as const;
