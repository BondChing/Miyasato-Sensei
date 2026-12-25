import type { Locale, TrilingualText } from './types';

export const LOCALES: Locale[] = ['zh', 'en', 'ja'];

export const HTML_LANG: Record<Locale, string> = {
  zh: 'zh-Hant',
  en: 'en',
  ja: 'ja',
};

export const OG_LOCALE: Record<Locale, string> = {
  zh: 'zh_HK',
  en: 'en_US',
  ja: 'ja_JP',
};

export const LOCALE_LABEL: Record<Locale, string> = {
  zh: '繁',
  en: 'EN',
  ja: '日',
};

export const LOCALE_FULL_NAME: Record<Locale, string> = {
  zh: '繁體中文',
  en: 'English',
  ja: '日本語',
};

export function tText(val: TrilingualText | string | undefined | null, locale: Locale): string {
  if (!val) return '';
  if (typeof val === 'string') return val;
  return val[locale] || val.ja || val.en || val.zh || '';
}

export function switchLocalePath(currentPathname: string, target: Locale): string {
  const cleaned = currentPathname.startsWith('/') ? currentPathname : `/${currentPathname}`;
  const match = cleaned.match(/^\/(zh|en|ja)(\/.*)?$/);
  if (match) {
    const rest = match[2] || '/';
    return `/${target}${rest.endsWith('/') ? rest : `${rest}/`}`;
  }
  return `/${target}/`;
}

export function localeUrl(locale: Locale, path = ''): string {
  const clean = path.replace(/^\/+/, '').replace(/\/+$/, '');
  return clean ? `/${locale}/${clean}/` : `/${locale}/`;
}

export function formatBookPage(val: string | number | null | undefined, compact = false): string {
  if (val == null || val === '') return '';
  const s = String(val).trim();
  if (/^\d+([–-]\d+)?$/.test(s)) return `p. ${s}`;
  if (compact) {
    const pMatch = s.match(/p\.\s*\d+/i);
    if (pMatch) return pMatch[0];
    const scanMatch = s.match(/#\d+/);
    if (scanMatch) return scanMatch[0];
  }
  return s;
}

/** Escape HTML first, then format lightweight **bold** markdown cleanly. */
export function formatRichInline(val: string | undefined | null): string {
  if (!val) return '';
  const escaped = String(val)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
  return escaped.replace(/\*\*([^*]+)\*\*/g, '<strong class="font-semibold text-sumi">$1</strong>');
}

const EN_MONTHS = [
  'January', 'February', 'March', 'April', 'May', 'June',
  'July', 'August', 'September', 'October', 'November', 'December',
];

const ERA_ROMAN: Record<string, string> = {
  明治: 'Meiji',
  大正: 'Taishō',
  昭和: 'Shōwa',
  平成: 'Heisei',
  令和: 'Reiwa',
};

export function formatEraLabel(eraJa: string | undefined | null, locale: Locale): string {
  if (!eraJa) return '';
  if (locale !== 'en') return eraJa;
  const m = eraJa.match(/^(明治|大正|昭和|平成|令和)\s*(\d+)\s*年?(?:\s*(\d+)\s*月)?(?:\s*(\d+)\s*日)?/);
  if (m) {
    const eraEn = ERA_ROMAN[m[1]] || m[1];
    return `${eraEn} ${m[2]}`;
  }
  return eraJa
    .replace(/明治/g, 'Meiji ')
    .replace(/大正/g, 'Taishō ')
    .replace(/昭和/g, 'Shōwa ')
    .replace(/平成/g, 'Heisei ')
    .replace(/令和/g, 'Reiwa ')
    .replace(/年/g, '')
    .trim();
}

export function formatDateLocalized(dateStr: string | undefined | null, locale: Locale): string {
  if (!dateStr) return '';
  if (locale !== 'en') return dateStr;
  // ISO YYYY-MM-DD
  let m = dateStr.match(/^(\d{4})-(\d{1,2})-(\d{1,2})$/);
  if (m) return `${EN_MONTHS[Number(m[2]) - 1]} ${Number(m[3])}, ${m[1]}`;
  // ISO YYYY-MM
  m = dateStr.match(/^(\d{4})-(\d{1,2})$/);
  if (m) return `${EN_MONTHS[Number(m[2]) - 1]} ${m[1]}`;
  // Japanese YYYY年M月D日
  m = dateStr.match(/^(\d{4})年(\d{1,2})月(\d{1,2})日$/);
  if (m) return `${EN_MONTHS[Number(m[2]) - 1]} ${Number(m[3])}, ${m[1]}`;
  // Japanese YYYY年M月
  m = dateStr.match(/^(\d{4})年(\d{1,2})月$/);
  if (m) return `${EN_MONTHS[Number(m[2]) - 1]} ${m[1]}`;
  // Japanese YYYY年頃 / YYYY年
  m = dateStr.match(/^(\d{4})年(頃)?$/);
  if (m) return m[2] ? `c. ${m[1]}` : m[1];
  // Japanese range e.g. 1940年〜1953年
  return dateStr
    .replace(/(\d{4})年(\d{1,2})月(\d{1,2})日/g, (_, y, mo, d) => `${EN_MONTHS[Number(mo) - 1]} ${Number(d)}, ${y}`)
    .replace(/(\d{4})年(\d{1,2})月/g, (_, y, mo) => `${EN_MONTHS[Number(mo) - 1]} ${y}`)
    .replace(/(\d{4})年/g, '$1')
    .replace(/〜/g, '–')
    .replace(/頃/g, ' (approx.)');
}

export const UI = {
  siteName: {
    zh: '宮里榮一先生數位紀念館',
    en: 'Eiichi Miyazato Digital Memorial',
    ja: '宮里栄一先生デジタル記念館',
  },
  siteShort: {
    zh: '宮里榮一紀念館',
    en: 'Eiichi Miyazato',
    ja: '宮里栄一記念館',
  },
  siteSubtitle: {
    zh: '沖繩剛柔流空手道協會・順道館創設者｜三回忌追善記念誌數位典藏',
    en: 'Okinawa Goju-ryu Karatedo Kyokai · Founder of Jundokan | 2001 Memorial Monograph Archive',
    ja: '沖縄剛柔流空手道協会・順道館創設者｜三回忌追善記念誌デジタルアーカイブ',
  },
  nav: {
    home: { zh: '首頁', en: 'Home', ja: 'ホーム' },
    master: { zh: '生平與榮譽', en: 'Master', ja: '軌跡と栄誉' },
    tributes: { zh: '追思文集', en: 'Tributes', ja: '追悼文集' },
    archive: { zh: '影像典藏', en: 'Archive', ja: '写真アーカイブ' },
    heritage: { zh: '傳承與協會', en: 'Heritage', ja: '系譜と協会' },
    teachings: { zh: '武道遺訓', en: 'Teachings', ja: '資料編・遺訓' },
    about: { zh: '關於典藏', en: 'About', ja: 'このサイトについて' },
  },
  common: {
    search: { zh: '搜尋', en: 'Search', ja: '検索' },
    searchPlaceholder: {
      zh: '搜尋人物、年份、型、照片、文集或證書…',
      en: 'Search people, years, kata, photos, tributes, certificates…',
      ja: '人物・年代・型・写真・追悼文・賞状を検索…',
    },
    close: { zh: '關閉', en: 'Close', ja: '閉じる' },
    backToTop: { zh: '返回頂部', en: 'Back to top', ja: '先頭へ戻る' },
    readMore: { zh: '閱讀全文', en: 'Read', ja: '読む' },
    viewAll: { zh: '瀏覽全部', en: 'View all', ja: 'すべて見る' },
    bookPage: { zh: '原書頁次', en: 'Book Ref.', ja: '原書頁' },
    editorNote: { zh: '附註', en: 'Note', ja: '注記' },
    restorationNote: { zh: '影像修復', en: 'Restoration', ja: '画像修復' },
    originalCaption: { zh: '原書日文圖說', en: 'Original Japanese Caption', ja: '原書キャプション' },
    sideBySide: { zh: '原文對照', en: 'Side-by-Side (JP)', ja: '対訳表示' },
    translationOnly: { zh: '僅顯示譯文', en: 'Translation Only', ja: '日本語のみ' },
    printPage: { zh: '列印 / 儲存 PDF', en: 'Print / PDF', ja: '印刷・PDF' },
    previous: { zh: '上一篇', en: 'Previous', ja: '前へ' },
    next: { zh: '下一篇', en: 'Next', ja: '次へ' },
    all: { zh: '全部', en: 'All', ja: 'すべて' },
    resetFilters: { zh: '清除篩選', en: 'Reset', ja: '解除' },
    noResults: { zh: '未找到相符的紀錄', en: 'No matching records found', ja: '該当する資料が見つかりませんでした' },
    showing: { zh: '顯示', en: 'Showing', ja: '表示中' },
    items: { zh: '件', en: 'items', ja: '件' },
    copyLink: { zh: '複製連結', en: 'Copy link', ja: 'リンクをコピー' },
    copied: { zh: '已複製', en: 'Copied', ja: 'コピー済み' },
    ogkkBack: { zh: '沖繩剛柔流空手道協會香港道場 (ogkk-hk.org)', en: 'OGKK Hong Kong Dojo (ogkk-hk.org)', ja: '沖縄剛柔流空手道協会香港道場 (ogkk-hk.org)' },
  },
  home: {
    eyebrow: {
      zh: '三回忌追善記念誌 數位典藏',
      en: '2001 Memorial Monograph Archive',
      ja: '三回忌追善記念誌 デジタルアーカイブ',
    },
    heroLead: {
      zh: '秉承宮城長順宗師衣缽，創設順道館並畢生推展沖繩剛柔流空手道至世界各地。謹以二〇〇一年《宮里榮一先生三回忌追善記念誌》為本，忠實保存原書文獻與珍貴歷史影像。',
      en: 'Successor to Chojun Miyagi, founder of the Jundokan, and pioneer who carried Okinawa Goju-ryu Karatedo across the world. Preserved from the 2001 clothbound memorial monograph with restored photography and verbatim Japanese texts.',
      ja: '宮城長順先生の教えを継ぎ、順道館を創設して沖縄剛柔流空手道を世界へ広めた宮里栄一先生。二〇〇一年刊『宮里栄一先生三回忌追善記念誌』の文面と写真をそのまま後世に残すデジタル記念館です。',
    },
    enterArchive: { zh: '影像典藏', en: 'Photo Archive', ja: '写真アーカイブ' },
    readBiography: { zh: '生平年表', en: 'Biography', ja: '先生の歩み' },
    spread1949Eyebrow: { zh: '1949年', en: '1949', ja: '1949年' },
    spread1949Title: {
      zh: '宮城長順先生與宮里榮一先生',
      en: 'Chojun Miyagi & Eiichi Miyazato',
      ja: '宮城長順先生と宮里栄一先生',
    },
    spread1949Body: {
      zh: '宮城長順先生親授組手之珍貴留影。原書第二章以整頁收錄此幅影像，見證剛柔流空手道之傳承。',
      en: 'A rare photograph of founder Chojun Miyagi practicing kumite with Eiichi Miyazato, reproduced as a full-page plate in Chapter II of the 2001 memorial book.',
      ja: '記念誌第二章に収録された、宮城長順先生との組手を収めた貴重な一枚です。',
    },
    inspectPhoto: { zh: '放大檢視', en: 'View full plate', ja: '拡大して見る' },
    chaptersEyebrow: { zh: '目次', en: 'Contents', ja: '目次' },
    chaptersTitle: { zh: '紀念誌篇章', en: 'Monograph Contents', ja: '収録内容' },
    restoreEyebrow: { zh: '影像保存', en: 'Restoration', ja: '画像修復' },
    restoreTitle: { zh: '舊書影像修復對照', en: 'Archival Plate Restoration', ja: '原稿と修復後の比較' },
    restoreDesc: {
      zh: '拖曳滑桿比較紙本翻拍原稿與去色偏、去網點、透視校正後之影像。',
      en: 'Move the divider to compare the original book capture against deskewed, neutral grayscale restoration.',
      ja: '中央の線を動かし、原稿撮影データと傾き補正・色かぶり除去後の画像をご比較いただけます。',
    },
    dragLabel: { zh: '原稿', en: 'Original', ja: '原稿' },
    restoredLabel: { zh: '修復後', en: 'Restored', ja: '修復後' },
    colophonEyebrow: { zh: '原書奧付', en: 'Colophon', ja: '奥付' },
  },
  master: {
    eyebrow: { zh: '第一章', en: 'Chapter I', ja: '第一章' },
    title: { zh: '宮里榮一先生の軌跡', en: 'Eiichi Miyazato (1922–1999)', ja: '宮里栄一先生の軌跡' },
    subtitle: {
      zh: '大正十一年七月五日生於那霸市東町，平成十一年十二月十一日逝世。沖繩剛柔流空手道範士十段・講道館柔道八段。',
      en: 'Born July 5, 1922 in Higashi-machi, Naha; passed away December 11, 1999. Hanshi 10th Dan in Okinawa Goju-ryu Karatedo and 8th Dan in Kodokan Judo.',
      ja: '大正11年7月5日那覇市東町生、平成11年12月11日逝去。沖縄剛柔流空手道範士十段・講道館柔道八段。',
    },
    timelineTitle: { zh: '年表（1922–1999）', en: 'Chronology (1922–1999)', ja: '宮里栄一先生の歩み（1922–1999）' },
    careerTitle: { zh: '段位・要職・海外指導・表彰', en: 'Ranks, Offices, Overseas Teaching & Honors', ja: '段位・役職・海外指導・受賞' },
    calligraphyTitle: { zh: '墨寶與道場匾額', en: 'Calligraphy & Plaques', ja: '揮毫・扁額' },
    certificatesTitle: { zh: '主要受賞・表彰', en: 'Certificates & Awards', ja: '主な受賞・表彰' },
    catLabels: {
      all: { zh: '全部', en: 'All', ja: 'すべて' },
      life: { zh: '生平', en: 'Life', ja: '生涯' },
      training: { zh: '修行', en: 'Training', ja: '修行' },
      dojo: { zh: '道場', en: 'Dojo', ja: '道場' },
      rank: { zh: '段位', en: 'Rank', ja: '段位' },
      leadership: { zh: '要職', en: 'Leadership', ja: '役職' },
      overseas: { zh: '海外', en: 'Overseas', ja: '海外' },
      award: { zh: '表彰', en: 'Award', ja: '表彰' },
    },
  },
  tributes: {
    eyebrow: { zh: '第一章・師恩追憶', en: 'Chapter I · Memorial Essays', ja: '第一章・師を偲ぶ' },
    title: { zh: '師恩追憶', en: 'Tributes', ja: '師を偲ぶ' },
    subtitle: {
      zh: '收錄原書《發刊之辭》及十篇遺族、友人與門弟之追悼文，支援日文原文對照閱讀。',
      en: 'The opening preface and ten memorial essays from family, lifelong friends, and disciples, readable alongside verbatim Japanese.',
      ja: '『発刊の辞』および遺族・友人・門弟による十篇の追悼文を全文収録しています。',
    },
    prefaceLabel: { zh: '發刊之辭', en: 'Preface', ja: '発刊の辞' },
    essaysLabel: { zh: '追悼文集', en: 'Memorial Essays', ja: '追悼文' },
    romanNote: {
      zh: '人名羅馬拼音依原書印刷拼寫保留（如 Iha Kousin、Iraha Choketu、Tokeshi shinei、Muramatu Masataka）。',
      en: 'Author romanizations follow the exact spellings printed in the 2001 book (e.g., Iha Kousin, Iraha Choketu, Tokeshi shinei, Muramatu Masataka).',
      ja: '欧文氏名表記は原書の印刷表記（Iha Kousin、Iraha Choketu、Tokeshi shinei、Muramatu Masataka 等）をそのまま収録しています。',
    },
    relatedPhotos: { zh: '相關影像', en: 'Related Photographs', ja: '関連写真' },
  },
  archive: {
    eyebrow: { zh: '思い出の写真', en: 'Photographic Archive', ja: '思い出の写真' },
    title: { zh: '歷史影像典藏', en: 'Photo Archive', ja: '写真アーカイブ' },
    subtitle: {
      zh: '點開任一影像即可使用滾輪或雙指縮放，細看團體合照與歷史現場。',
      en: 'Select any plate to inspect it closely with scroll or pinch zoom.',
      ja: '画像をクリックすると拡大ズームで集合写真や記録をご覧いただけます。',
    },
    filterCategory: { zh: '分類', en: 'Category', ja: '分類' },
    filterDecade: { zh: '年代', en: 'Decade', ja: '年代' },
    filterLocation: { zh: '地點', en: 'Location', ja: '場所' },
    searchPlaceholder: { zh: '搜尋人物、行事、地點或年份…', en: 'Search person, event, place, year…', ja: '人物・行事・場所・年代を検索…' },
    catLabels: {
      all: { zh: '全部', en: 'All', ja: 'すべて' },
      training: { zh: '鍛鍊', en: 'Training', ja: '鍛える' },
      'family-work': { zh: '家庭・職場', en: 'Family & Work', ja: '家族・職場' },
      karate: { zh: '空手', en: 'Karate', ja: '空手' },
      heritage: { zh: '傳承', en: 'Heritage', ja: '歴史' },
      calligraphy: { zh: '墨寶', en: 'Calligraphy', ja: '書・扁額' },
      dojo: { zh: '道場', en: 'Dojo', ja: '道場' },
    },
  },
  heritage: {
    eyebrow: { zh: '第二章', en: 'Chapter II', ja: '第二章' },
    title: { zh: '沖繩剛柔流空手道協會', en: 'Okinawa Goju-ryu & OGKK', ja: '沖縄剛柔流空手道協会' },
    subtitle: {
      zh: '剛柔流歷史與協會沿革、先師遺訓、道場訓、系譜圖、組織圖及全國大會紀錄。',
      en: 'History, founders’ precepts, Dojo Kun, interactive lineage tree, 2001 organization chart, and championship records.',
      ja: '歴史と沿革、略伝と遺訓、道場訓と形、系譜図、組織図、全国大会活躍の記録。',
    },
    historyTitle: { zh: '剛柔流歷史與協會沿革', en: 'History & Evolution', ja: '歴史と沿革' },
    discrepancyTitle: { zh: '原書附註', en: 'Notes', ja: '注記' },
    foundersTitle: { zh: '略傳與遺訓', en: 'Founders & Precepts', ja: '略伝と遺訓' },
    dojoKunTitle: { zh: '道場訓與形之名稱', en: 'Dojo Kun & Kata', ja: '道場訓と形の名称' },
    lineageTitle: { zh: '協會系譜', en: 'Lineage Tree', ja: '沖縄剛柔流空手道協会系譜' },
    orgChartTitle: { zh: '協會組織圖（2001）', en: 'Organization Chart (2001)', ja: '組織図（2001年）' },
    tournamentsTitle: { zh: '全國大會活躍紀錄', en: 'Championship Records', ja: '全国大会活躍の記録' },
    viewOriginalScan: { zh: '檢視原書掃描', en: 'Original scan', ja: '原書画像を見る' },
    viewInteractive: { zh: '互動檢視', en: 'Interactive view', ja: 'テキスト表示' },
    lineageSearch: { zh: '搜尋門人姓名…', en: 'Find a name…', ja: '氏名を検索…' },
    hkLinkBadge: { zh: '香港榮心館脈絡', en: 'HK Eishinkan', ja: '香港榮心館' },
  },
  teachings: {
    eyebrow: { zh: '資料編', en: 'Appendix', ja: '資料編' },
    title: { zh: '《沖繩傳剛柔流空手道》選篇', en: 'Selected Writings (1978)', ja: '『沖縄伝剛柔流空手道』より' },
    subtitle: {
      zh: '收錄自宮里榮一先生一九七八年著作，含修行心得、空手競技化、服裝、禮節與三戰等五篇論述。',
      en: 'Five essays reproduced from Eiichi Miyazato’s 1978 book, presented with verbatim Japanese and translations.',
      ja: '1978年刊『沖縄伝剛柔流空手道』から収録した五篇。',
    },
    glossaryTitle: { zh: '主要用語', en: 'Key Terms', ja: '用語解説' },
  },
  about: {
    eyebrow: { zh: '關於本館', en: 'About', ja: 'このサイトについて' },
    title: { zh: '關於本數位紀念館', en: 'About This Archive', ja: '本館について' },
    missionTitle: { zh: '緣起', en: 'Purpose', ja: '設立の趣旨' },
    errataTitle: { zh: '附註', en: 'Notes', ja: '注記' },
    methodTitle: { zh: '影像保存說明', en: 'Image Preservation', ja: '画像の保存と修復' },
    contributeTitle: { zh: '聯絡與資料補充', en: 'Contact & Contributions', ja: 'お問い合わせ' },
    colophonTitle: { zh: '原書奧付', en: 'Original Colophon', ja: '奥付' },
  },
  footer: {
    tribute: {
      zh: '謹此紀念 沖繩剛柔流空手道協會前會長・順道館館長 宮里榮一先生（1922–1999）。',
      en: 'In memory of Eiichi Miyazato Sensei (1922–1999), Founder of Jundokan & Former President of OGKK.',
      ja: '沖縄剛柔流空手道協会前会長・順道館館長 宮里栄一先生（1922–1999）を偲んで。',
    },
    sourceNote: {
      zh: '底本：《宮里榮一先生三回忌追善記念誌》（2001年7月29日 沖繩剛柔流空手道協會發行）',
      en: 'Source: Eiichi Miyazato Sensei 3rd Memorial Volume (OGKK, July 29, 2001)',
      ja: '底本：『宮里栄一先生三回忌追善記念誌』（2001年7月29日 沖縄剛柔流空手道協会発行）',
    },
    dojoNote: {
      zh: '',
      en: '',
      ja: '',
    },
  },
} as const;
