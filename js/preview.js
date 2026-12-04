// A look at the first records a search line finds, as Ovid's "display" and PubMed's result list give:
// the quickest way to see that a line searches what you meant. Two requests (a search, then the records).

export const PREVIEW_SIZE = 10;

/** {count, items: [{pmid, title, year}]}; the items are the first PREVIEW_SIZE PubMed returns. */
export async function previewRecords(client, query, size = PREVIEW_SIZE) {
  if (!query) return { count: 0, items: [] };
  const [count, ids] = await client.search(query, size);
  if (!ids.length) return { count, items: [] };
  const info = await client.describe(ids);
  return { count, items: ids.map((id) => ({ pmid: String(id), title: (info[id] && info[id].title) || "", year: (info[id] && info[id].year) || "" })) };
}

/** A PubMed address for a PMID, or null when it is not a plain number. */
export const pubmedLink = (pmid) => (/^\d{1,9}$/.test(String(pmid)) ? `https://pubmed.ncbi.nlm.nih.gov/${pmid}/` : null);
