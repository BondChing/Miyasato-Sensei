import type {
  BiographyData,
  CaptionEntry,
  CertificateEntry,
  ErrataEntry,
  MergedArchivePhoto,
  PhotoManifestEntry,
  PrefaceData,
  TeachingEntry,
  TrilingualText,
  TributeEntry,
} from './types';

import errataRaw from '../data/research_errata.json';
import photoManifestRaw from '../data/photo_manifest.json';
import prefaceRaw from '../data/preface.json';
import tributesRaw from '../data/tributes.json';
import biographyRaw from '../data/biography.json';
import certificatesRaw from '../data/certificates.json';
import historyRaw from '../data/history.json';
import dojoKunKataRaw from '../data/dojo_kun_kata.json';
import lineageRaw from '../data/lineage.json';
import organizationRaw from '../data/organization.json';
import tournamentsRaw from '../data/tournaments.json';
import teachingsRaw from '../data/teachings.json';
import captionsRaw from '../data/captions.json';
import colophonRaw from '../data/colophon.json';

export const errata: ErrataEntry[] = Array.isArray(errataRaw) ? (errataRaw as ErrataEntry[]) : [];

// Normalize photo_manifest whether object map { id: entry } or array [ entry ]
const manifestList: PhotoManifestEntry[] = Array.isArray(photoManifestRaw)
  ? (photoManifestRaw as PhotoManifestEntry[])
  : Object.entries(photoManifestRaw as Record<string, PhotoManifestEntry>).map(([k, v]) => ({
      ...v,
      id: v.id || k,
    }));

export const photoManifestMap: Record<string, PhotoManifestEntry> = Object.fromEntries(
  manifestList.map((item) => [item.id, item]),
);

// Normalize captions whether object map { id: entry } or array [ entry ]
const captionList: CaptionEntry[] = Array.isArray(captionsRaw)
  ? (captionsRaw as CaptionEntry[])
  : Object.entries(captionsRaw as Record<string, CaptionEntry>).map(([k, v]) => ({
      ...v,
      id: v.id || k,
    }));

export const captionsMap: Record<string, CaptionEntry> = Object.fromEntries(
  captionList.map((item) => [item.id, item]),
);

// Fallback trilingual helper
function emptyText(): TrilingualText {
  return { zh: '', en: '', ja: '' };
}

// Merge manifest + captions for archive photos
function normalizeCategory(rawCat: string, id: string): string {
  const c = (rawCat || '').toLowerCase();
  if (c === 'training' || id.startsWith('train-')) return 'training';
  if (c === 'family-work' || c === 'family' || c === 'work' || id.startsWith('family-') || id.startsWith('work-')) return 'family-work';
  if (c === 'calligraphy' || c.includes('plaque')) return 'calligraphy';
  if (c === 'dojo' || c === 'hero' || c === 'artifacts' || c === 'artifact') return 'dojo';
  if (c === 'heritage' || id.startsWith('ch2-')) return 'heritage';
  if (c === 'karate' || id.startsWith('karate-')) return 'karate';
  return 'karate';
}

function deriveEra(year: number | string | null | undefined): string {
  if (year == null) return 'undated';
  const match = String(year).match(/(19\d\d|20\d\d)/);
  if (!match) return 'undated';
  const y = Number(match[1]);
  if (y < 1950) return '1940s';
  if (y < 1960) return '1950s';
  if (y < 1970) return '1960s';
  if (y < 1980) return '1970s';
  if (y < 1990) return '1980s';
  return '1990s';
}

export function getArchivePhotos(options?: { includeArtifactsAndCalligraphy?: boolean }): MergedArchivePhoto[] {
  const includeExtra = options?.includeArtifactsAndCalligraphy ?? true;
  const seen = new Set<string>();
  const results: MergedArchivePhoto[] = [];

  for (const m of manifestList) {
    if (!m.src) continue;
    // Skip portraits, certificates, compare raw scans, and thumbnails from main photo archive gallery
    if (
      m.src.includes('/portraits/') ||
      m.src.includes('/certificates/') ||
      m.src.includes('/compare/') ||
      m.id.startsWith('raw-') ||
      m.id.startsWith('author-') ||
      m.id.startsWith('champ-') ||
      m.id.startsWith('cert-') ||
      m.id === 'org-chart-p61' ||
      m.id === 'org-chart-p62' ||
      m.id === 'lineage-scan-p60'
    ) {
      continue;
    }
    const isArchive = m.src.includes('/archive/');
    if (!includeExtra && !isArchive) continue;

    seen.add(m.id);
    const cap = captionsMap[m.id];
    const year = cap?.year ?? m.year ?? null;
    const category = normalizeCategory(cap?.category || m.category, m.id);

    results.push({
      id: m.id,
      category,
      year,
      era: cap?.era || deriveEra(year),
      dateDisplay: cap?.dateDisplay || (year ? { zh: String(year), en: String(year), ja: String(year) } : { zh: '年代不詳', en: 'Date unknown', ja: '年代不詳' }),
      location: cap?.location || emptyText(),
      people: cap?.people || [],
      title: cap?.title || { zh: m.id, en: m.id, ja: m.id },
      caption: cap?.caption || emptyText(),
      bookPage: cap?.bookPage ?? m.bookPageNumber ?? null,
      originalCaptionJa: cap?.originalCaptionJa || '',
      editorNote: cap?.editorNote,
      src: m.src,
      thumb: m.thumb || m.src,
      width: m.width || 1200,
      height: m.height || 800,
      aspect: m.aspect || (m.width && m.height ? m.width / m.height : 1.5),
      restorationNote: m.restorationNote,
      isColor: m.isColor,
      sourcePage: m.sourcePage,
    });
  }

  // Sort: chronological where dated, iconic hero/ch2 highlights prioritized cleanly
  return results.sort((a, b) => {
    const isAArchive = a.src.includes('/archive/') ? 0 : 1;
    const isBArchive = b.src.includes('/archive/') ? 0 : 1;
    if (isAArchive !== isBArchive) return isAArchive - isBArchive;
    const ya = Number(String(a.year ?? '').match(/(19\d\d|20\d\d)/)?.[1] || 9999);
    const yb = Number(String(b.year ?? '').match(/(19\d\d|20\d\d)/)?.[1] || 9999);
    if (ya !== yb) return ya - yb;
    return a.id.localeCompare(b.id);
  });
}

export function getPhotoById(id: string): MergedArchivePhoto | undefined {
  const m = photoManifestMap[id];
  if (!m) return undefined;
  const cap = captionsMap[id];
  const year = cap?.year ?? m.year ?? null;
  return {
    id: m.id,
    category: normalizeCategory(cap?.category || m.category, m.id),
    year,
    era: cap?.era || deriveEra(year),
    dateDisplay: cap?.dateDisplay || (year ? { zh: String(year), en: String(year), ja: String(year) } : emptyText()),
    location: cap?.location || emptyText(),
    people: cap?.people || [],
    title: cap?.title || { zh: id, en: id, ja: id },
    caption: cap?.caption || emptyText(),
    bookPage: cap?.bookPage ?? m.bookPageNumber ?? null,
    originalCaptionJa: cap?.originalCaptionJa || '',
    editorNote: cap?.editorNote,
    src: m.src,
    thumb: m.thumb || m.src,
    width: m.width || 1200,
    height: m.height || 800,
    aspect: m.aspect || 1.5,
    restorationNote: m.restorationNote,
    isColor: m.isColor,
    sourcePage: m.sourcePage,
  };
}

export function getCalligraphyItems(): MergedArchivePhoto[] {
  const ids = [
    'ho-goju-donto',
    'kenkyo',
    'kyudo-mugen',
    'plaque-shinshin-jizai',
    'plaque-kyudo-mugen',
    'dojo-kun',
    'kata-names',
  ];
  return ids.map((id) => getPhotoById(id)).filter((x): x is MergedArchivePhoto => Boolean(x));
}

export const preface: PrefaceData = prefaceRaw as PrefaceData;
export const tributes: TributeEntry[] = Array.isArray(tributesRaw) ? (tributesRaw as TributeEntry[]) : [];
export const biography: BiographyData = biographyRaw as BiographyData;
export const certificates: CertificateEntry[] = Array.isArray(certificatesRaw)
  ? (certificatesRaw as CertificateEntry[])
  : [];
export const historyData: Record<string, any> = historyRaw as Record<string, any>;
export const dojoKunKata: Record<string, any> = dojoKunKataRaw as Record<string, any>;
export const lineageData: Record<string, any> = lineageRaw as Record<string, any>;
export const organizationData: Record<string, any> = organizationRaw as Record<string, any>;
export const tournamentsData: Record<string, any> = tournamentsRaw as Record<string, any>;
export const teachingsTranslationNote: TrilingualText | undefined = Array.isArray(teachingsRaw)
  ? undefined
  : ((teachingsRaw as any)?.translationNote as TrilingualText | undefined);
export const teachings: TeachingEntry[] = Array.isArray(teachingsRaw)
  ? (teachingsRaw as TeachingEntry[])
  : (Array.isArray((teachingsRaw as any)?.essays) ? ((teachingsRaw as any).essays as TeachingEntry[]) : []);
export const colophon: Record<string, any> = colophonRaw as Record<string, any>;
export const allManifestEntries: PhotoManifestEntry[] = manifestList;

export function getComparePairs() {
  const candidate = (rawPath: string, restoredId: string, label: TrilingualText, desc: TrilingualText) => {
    const rest = photoManifestMap[restoredId];
    return {
      id: restoredId,
      rawSrc: rawPath,
      restoredSrc: rest?.src || `/images/archive/${restoredId}.webp`,
      label,
      desc,
    };
  };
  return [
    candidate(
      '/images/compare/raw-1949-kumite.webp',
      'ch2-1949-01-kumite-miyagi',
      { zh: '1949 師弟約束組手', en: '1949 Kumite w/ Miyagi', ja: '1949年 師弟組手' },
      {
        zh: '去除黃綠偏色與印刷網點，校正傾斜構圖並重現銀鹽層次。',
        en: 'Neutralized color cast, reduced halftone moiré, perspective-deskewed, and balanced silver-gelatin contrast.',
        ja: '色かぶりと印刷網点を抑え、傾き補正と銀塩調階調を復元。',
      },
    ),
    candidate(
      '/images/compare/raw-1954-saifa.webp',
      'train-1954-01-saifa',
      { zh: '1954 碎破演武', en: '1954 Saifa Kata', ja: '1954年 砕破演武' },
      {
        zh: '精準裁切去除書頁白邊與反光，強化人物輪廓與道服紋理。',
        en: 'Trimmed page margins and glare, clarified dynamic posture and gi texture.',
        ja: '余白と反射光を取り除き、演武の輪郭と道着の質感を鮮明化。',
      },
    ),
    candidate(
      '/images/compare/raw-bushin-statue.webp',
      'bushin-statue',
      { zh: '武神像（原書 #54）', en: 'Bushin Statue (#54)', ja: '武神像（原書 #54）' },
      {
        zh: '大幅消除原書重度洋紅/翠綠摩爾紋，還原沈穩黑白石雕光影。',
        en: 'Eliminated severe magenta/green scan moiré to reveal clean monochrome stone shading.',
        ja: '顕著なマゼンタ・緑色のモアレを完全に除去し、端正なモノクロームへ復元。',
      },
    ),
  ];
}
