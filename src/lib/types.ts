export type Locale = 'zh' | 'en' | 'ja';

export interface TrilingualText {
  zh: string;
  en: string;
  ja: string;
}

export interface TrilingualArray {
  zh: string[];
  en: string[];
  ja: string[];
}

export interface ErrataEntry {
  id: string;
  bookPage: string;
  section: string;
  severity: 'error' | 'discrepancy' | 'typo' | 'note';
  printedText: string;
  verifiedText: TrilingualText;
  confidence: 'confirmed' | 'high' | 'partial' | 'unverified';
  sources: string[];
  editorNote: TrilingualText;
}

export interface PhotoManifestEntry {
  id: string;
  category: string;
  src: string;
  thumb: string;
  width: number;
  height: number;
  aspect: number;
  sourcePage?: string;
  bookPageNumber?: string | number | null;
  year?: number | string | null;
  restorationNote?: string;
  isColor?: boolean;
}

export interface CaptionEntry {
  id: string;
  category: string;
  year: number | string | null;
  era: string;
  dateDisplay: TrilingualText;
  location: TrilingualText;
  people: string[];
  title: TrilingualText;
  caption: TrilingualText;
  bookPage?: string | number | null;
  originalCaptionJa?: string;
  editorNote?: TrilingualText;
}

export interface MergedArchivePhoto extends CaptionEntry {
  src: string;
  thumb: string;
  width: number;
  height: number;
  aspect: number;
  restorationNote?: string;
  isColor?: boolean;
  sourcePage?: string;
}

export interface PrefaceData {
  id: string;
  bookPage: number | string;
  sourceImage?: string;
  title: TrilingualText;
  author: {
    ja: string;
    zh: string;
    romaji: string;
    role: TrilingualText;
  };
  paragraphs: TrilingualArray;
  portrait?: string | null;
}

export interface TributeAuthor {
  nameJa: string;
  nameZh: string;
  romaji: string;
  role: TrilingualText;
  portrait: string;
}

export interface TributeEntry {
  id: string;
  bookPage: number | string;
  sourceImage?: string;
  title: TrilingualText;
  authors: TributeAuthor[];
  paragraphs: TrilingualArray;
  excerpt: TrilingualText;
  relatedPhotoIds?: string[];
  editorNote?: TrilingualText;
}

export interface TimelineItem {
  year: number | string;
  dateLabel: string;
  eraJa?: string;
  category: string;
  title: TrilingualText;
  description: TrilingualText;
  relatedImageId?: string;
}

export interface BiographyData {
  lifespan: string;
  birth: {
    date: string;
    eraJa?: string;
    place: TrilingualText;
  };
  passing: {
    date: string;
    eraJa?: string;
  };
  timeline: TimelineItem[];
  ranks?: {
    karate?: Array<{ year?: string | number; rank?: TrilingualText | string; issuer?: TrilingualText | string; note?: TrilingualText | string }>;
    judo?: Array<{ year?: string | number; rank?: TrilingualText | string; issuer?: TrilingualText | string; note?: TrilingualText | string }>;
  };
  roles?: Array<Record<string, unknown>>;
  overseasCountries?: TrilingualText[];
  awardsSummary?: Array<Record<string, unknown>>;
}

export interface CertificateEntry {
  id: string;
  date: string;
  eraDateJa?: string;
  issuer: TrilingualText;
  signatory: TrilingualText;
  title: TrilingualText;
  transcript: TrilingualText;
  image: string;
  thumb: string;
  bookPage?: number | string;
  editorNote?: TrilingualText;
}

export interface GlossaryTerm {
  termJa: string;
  termZh: string;
  termRomaji?: string;
  definition: TrilingualText;
}

export interface TeachingEntry {
  id: string;
  bookPages?: string | number[];
  sourceBook?: TrilingualText;
  title: TrilingualText;
  originalEnglishTitle?: string;
  summary: TrilingualText;
  paragraphs: TrilingualArray;
  note?: TrilingualText;
  translationNote?: TrilingualText;
  glossaryTerms?: GlossaryTerm[];
}

export interface SearchDocument {
  id: string;
  type: 'photo' | 'tribute' | 'teaching' | 'timeline' | 'lineage' | 'certificate' | 'errata';
  url: Record<Locale, string>;
  title: TrilingualText;
  subtitle: TrilingualText;
  keywords: string;
  year?: string;
}
