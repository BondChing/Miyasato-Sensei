import type { APIRoute } from 'astro';
import {
  biography,
  certificates,
  getArchivePhotos,
  lineageData,
  preface,
  teachings,
  tributes,
} from '../lib/data';
import type { SearchDocument } from '../lib/types';

function collectLineageNodes(obj: unknown, acc: Array<{ name: string; romaji?: string; note?: string }> = []): Array<{ name: string; romaji?: string; note?: string }> {
  if (!obj) return acc;
  if (Array.isArray(obj)) {
    for (const item of obj) collectLineageNodes(item, acc);
    return acc;
  }
  if (typeof obj === 'object') {
    const rec = obj as Record<string, unknown>;
    const name = rec.nameJa || rec.name || rec.nameZh;
    if (typeof name === 'string' && name.trim().length > 0 && name.trim().length < 40) {
      acc.push({
        name: name.trim(),
        romaji: typeof rec.romaji === 'string' ? rec.romaji : undefined,
        note: typeof rec.title === 'string' ? rec.title : (typeof rec.note === 'string' ? rec.note : undefined),
      });
    }
    for (const key of ['firstGeneration', 'children', 'branches', 'disciples', 'generations', 'seniors', 'members', 'nodes', 'students']) {
      if (rec[key]) collectLineageNodes(rec[key], acc);
    }
    if (rec.root && typeof rec.root === 'object') {
      const r = rec.root as Record<string, unknown>;
      if (r.pioneer) collectLineageNodes(r.pioneer, acc);
      if (r.founder) collectLineageNodes(r.founder, acc);
    }
  }
  return acc;
}

export const GET: APIRoute = async () => {
  const docs: SearchDocument[] = [];

  for (const p of getArchivePhotos({ includeArtifactsAndCalligraphy: true })) {
    docs.push({
      id: p.id,
      type: 'photo',
      url: {
        zh: `/zh/archive/#photo=${encodeURIComponent(p.id)}`,
        en: `/en/archive/#photo=${encodeURIComponent(p.id)}`,
        ja: `/ja/archive/#photo=${encodeURIComponent(p.id)}`,
      },
      title: p.title,
      subtitle: {
        zh: p.location?.zh || p.caption?.zh?.slice(0, 80) || '',
        en: p.location?.en || p.caption?.en?.slice(0, 80) || '',
        ja: p.location?.ja || p.caption?.ja?.slice(0, 80) || '',
      },
      keywords: [p.id, p.category, p.era, p.originalCaptionJa || '', ...(p.people || [])].join(' '),
      year: p.year ? String(p.year) : undefined,
    });
  }

  if (preface?.id) {
    docs.push({
      id: preface.id,
      type: 'tribute',
      url: {
        zh: '/zh/tributes/#preface',
        en: '/en/tributes/#preface',
        ja: '/ja/tributes/#preface',
      },
      title: preface.title,
      subtitle: {
        zh: `${preface.author?.zh || ''} (${preface.author?.romaji || ''})`,
        en: `${preface.author?.romaji || ''} — Preface`,
        ja: `${preface.author?.ja || ''}（発刊の辞）`,
      },
      keywords: [preface.author?.ja, preface.author?.zh, preface.author?.romaji, 'preface', '発刊の辞', '發刊之辭'].filter(Boolean).join(' '),
    });
  }

  for (const tr of tributes) {
    const authorNames = (tr.authors || []).map((a) => `${a.nameJa} ${a.nameZh} ${a.romaji}`).join(' ');
    docs.push({
      id: tr.id,
      type: 'tribute',
      url: {
        zh: `/zh/tributes/${tr.id}/`,
        en: `/en/tributes/${tr.id}/`,
        ja: `/ja/tributes/${tr.id}/`,
      },
      title: tr.title,
      subtitle: {
        zh: (tr.authors || []).map((a) => `${a.nameZh}（${a.romaji}）`).join('・'),
        en: (tr.authors || []).map((a) => a.romaji).join(' & '),
        ja: (tr.authors || []).map((a) => a.nameJa).join('・'),
      },
      keywords: [tr.id, authorNames, tr.excerpt?.zh || '', tr.excerpt?.en || '', tr.excerpt?.ja || ''].join(' '),
    });
  }

  for (const te of teachings) {
    docs.push({
      id: te.id,
      type: 'teaching',
      url: {
        zh: `/zh/teachings/${te.id}/`,
        en: `/en/teachings/${te.id}/`,
        ja: `/ja/teachings/${te.id}/`,
      },
      title: te.title,
      subtitle: te.summary || { zh: '', en: '', ja: '' },
      keywords: [
        te.id,
        te.originalEnglishTitle || '',
        ...(te.glossaryTerms || []).map((g) => `${g.termJa} ${g.termZh} ${g.termRomaji || ''}`),
      ].join(' '),
      year: '1978',
    });
  }

  for (const [idx, item] of (biography?.timeline || []).entries()) {
    docs.push({
      id: `timeline-${idx}`,
      type: 'timeline',
      url: {
        zh: '/zh/master/#timeline',
        en: '/en/master/#timeline',
        ja: '/ja/master/#timeline',
      },
      title: item.title,
      subtitle: item.description,
      keywords: [item.category, item.dateLabel, item.eraJa || ''].join(' '),
      year: String(item.year || ''),
    });
  }

  for (const c of certificates) {
    docs.push({
      id: c.id,
      type: 'certificate',
      url: {
        zh: `/zh/master/#photo=${encodeURIComponent(c.id)}`,
        en: `/en/master/#photo=${encodeURIComponent(c.id)}`,
        ja: `/ja/master/#photo=${encodeURIComponent(c.id)}`,
      },
      title: c.title,
      subtitle: c.issuer,
      keywords: [c.id, c.date, c.eraDateJa || '', c.signatory?.ja || '', c.signatory?.en || ''].join(' '),
      year: c.date?.slice(0, 4),
    });
  }

  const seenNames = new Set<string>();
  for (const node of collectLineageNodes(lineageData)) {
    if (seenNames.has(node.name)) continue;
    seenNames.add(node.name);
    docs.push({
      id: `lineage-${node.name}`,
      type: 'lineage',
      url: {
        zh: '/zh/heritage/#lineage',
        en: '/en/heritage/#lineage',
        ja: '/ja/heritage/#lineage',
      },
      title: { zh: node.name, en: node.romaji || node.name, ja: node.name },
      subtitle: {
        zh: '沖繩剛柔流空手道協會系譜',
        en: 'OGKK Lineage Member',
        ja: '沖縄剛柔流空手道協会 系譜',
      },
      keywords: `${node.name} ${node.romaji || ''} ${node.note || ''}`,
    });
  }

  return new Response(JSON.stringify(docs), {
    headers: { 'Content-Type': 'application/json; charset=utf-8' },
  });
};
