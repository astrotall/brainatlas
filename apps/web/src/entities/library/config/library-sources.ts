import { BRAND_COLOR } from '@/shared/config';
import type { BrandColor } from '@/shared/config';
import type ru from './locales/ru.json';

export const LIBRARY_GROUP = {
  ATLASES: 'atlases',
  ARTICLES: 'articles',
  VIDEOS: 'videos',
  LIBRARIES: 'libraries',
} as const;

export type LibraryGroupId = (typeof LIBRARY_GROUP)[keyof typeof LIBRARY_GROUP];

export const LIBRARY_GROUP_IDS: readonly LibraryGroupId[] = Object.values(LIBRARY_GROUP);

export const LIBRARY_GROUP_COLOR: Readonly<Record<LibraryGroupId, BrandColor>> = {
  [LIBRARY_GROUP.ATLASES]: BRAND_COLOR.BLUE,
  [LIBRARY_GROUP.ARTICLES]: BRAND_COLOR.INDIGO,
  [LIBRARY_GROUP.VIDEOS]: BRAND_COLOR.TERRACOTTA,
  [LIBRARY_GROUP.LIBRARIES]: BRAND_COLOR.GREEN,
};

export const SOURCE_KIND = {
  DATABASE: 'database',
  EXPLAINER: 'explainer',
  COURSE: 'course',
  ARTICLE: 'article',
  RECORD: 'record',
  VIDEO: 'video',
  LECTURES: 'lectures',
  JOURNAL: 'journal',
  SEARCH: 'search',
  ORGANIZATION: 'organization',
} as const;

export type SourceKind = (typeof SOURCE_KIND)[keyof typeof SOURCE_KIND];

export type SourceId = keyof (typeof ru)['sources'];

export interface LibrarySource {
  id: SourceId;
  href: string;
  kind: SourceKind;
  isFeatured?: boolean;
}

export interface LibraryGroup {
  id: LibraryGroupId;
  sources: readonly LibrarySource[];
}

export const LIBRARY_GROUPS: readonly LibraryGroup[] = [
  {
    id: LIBRARY_GROUP.ATLASES,
    sources: [
      {
        id: 'allenBrainAtlas',
        href: 'https://human.brain-map.org/',
        kind: SOURCE_KIND.DATABASE,
        isFeatured: true,
      },
      {
        id: 'brainAtlases',
        href: 'https://www.humanbrainproject.eu/en/science-development/focus-areas/brain-atlases/',
        kind: SOURCE_KIND.DATABASE,
      },
      {
        id: 'brainFacts',
        href: 'https://www.brainfacts.org/',
        kind: SOURCE_KIND.EXPLAINER,
        isFeatured: true,
      },
      {
        id: 'allenEducation',
        href: 'https://alleninstitute.org/education/resources',
        kind: SOURCE_KIND.COURSE,
      },
      {
        id: 'connectome',
        href: 'https://www.humanconnectome.org/',
        kind: SOURCE_KIND.DATABASE,
        isFeatured: true,
      },
    ],
  },
  {
    id: LIBRARY_GROUP.ARTICLES,
    sources: [
      {
        id: 'memoryEngrams',
        href: 'https://pmc.ncbi.nlm.nih.gov/articles/10618102/',
        kind: SOURCE_KIND.ARTICLE,
        isFeatured: true,
      },
      {
        id: 'pubmedRecord',
        href: 'https://pubmed.ncbi.nlm.nih.gov/26876924/',
        kind: SOURCE_KIND.RECORD,
      },
      {
        id: 'memoryNetworks',
        href: 'https://pmc.ncbi.nlm.nih.gov/articles/PMC12945457/',
        kind: SOURCE_KIND.ARTICLE,
      },
      {
        id: 'neuroplasticityReview',
        href: 'https://pmc.ncbi.nlm.nih.gov/articles/PMC11234674/',
        kind: SOURCE_KIND.ARTICLE,
        isFeatured: true,
      },
      {
        id: 'cerebralPlasticity',
        href: 'https://pmc.ncbi.nlm.nih.gov/articles/PMC11852462/',
        kind: SOURCE_KIND.ARTICLE,
      },
      {
        id: 'synapticPlasticity',
        href: 'https://pmc.ncbi.nlm.nih.gov/articles/PMC9700665/',
        kind: SOURCE_KIND.ARTICLE,
      },
      {
        id: 'mappingTheBrain',
        href: 'https://www.brainfacts.org/brain-anatomy-and-function/anatomy/2012/mapping-the-brain',
        kind: SOURCE_KIND.EXPLAINER,
        isFeatured: true,
      },
    ],
  },
  {
    id: LIBRARY_GROUP.VIDEOS,
    sources: [
      {
        id: 'youtubeNeuron',
        href: 'https://www.youtube.com/watch?v=0qlgd8HLn_M',
        kind: SOURCE_KIND.COURSE,
        isFeatured: true,
      },
      {
        id: 'youtubeBrain',
        href: 'https://www.youtube.com/watch?v=9UHAOi7NxOk',
        kind: SOURCE_KIND.VIDEO,
      },
      {
        id: 'youtubeMemory',
        href: 'https://www.youtube.com/watch?v=WiLhAOaBkSA',
        kind: SOURCE_KIND.VIDEO,
      },
      {
        id: 'tedSleep',
        href: 'https://www.ted.com/talks/russell_foster_why_do_we_sleep',
        kind: SOURCE_KIND.VIDEO,
        isFeatured: true,
      },
      {
        id: 'tedStroke',
        href: 'https://www.ted.com/talks/jill_bolte_taylor_my_stroke_of_insight',
        kind: SOURCE_KIND.VIDEO,
      },
      {
        id: 'brainInstitute',
        href: 'https://vk.com/anokhinfans?z=video-74058720_171123828%2Fc2aaf0069b5df5f300',
        kind: SOURCE_KIND.VIDEO,
      },
      {
        id: 'rutubeLecture',
        href: 'https://rutube.ru/video/3b2c1d38bffc44663fc6123ff728849e/',
        kind: SOURCE_KIND.VIDEO,
      },
      {
        id: 'hseVideos',
        href: 'https://neuro.hse.ru/videos',
        kind: SOURCE_KIND.LECTURES,
        isFeatured: true,
      },
      {
        id: 'neurobiologyRu',
        href: 'https://www.neurobiology.ru/doc/index.php?ID=49',
        kind: SOURCE_KIND.LECTURES,
      },
    ],
  },
  {
    id: LIBRARY_GROUP.LIBRARIES,
    sources: [
      {
        id: 'pubmed',
        href: 'https://pubmed.ncbi.nlm.nih.gov/',
        kind: SOURCE_KIND.SEARCH,
        isFeatured: true,
      },
      {
        id: 'pubmedCentral',
        href: 'https://pmc.ncbi.nlm.nih.gov/',
        kind: SOURCE_KIND.SEARCH,
        isFeatured: true,
      },
      {
        id: 'nature',
        href: 'https://www.nature.com/subjects/neuroscience',
        kind: SOURCE_KIND.JOURNAL,
      },
      { id: 'science', href: 'https://www.science.org/', kind: SOURCE_KIND.JOURNAL },
      {
        id: 'frontiers',
        href: 'https://www.frontiersin.org/journals/neuroscience',
        kind: SOURCE_KIND.JOURNAL,
        isFeatured: true,
      },
      { id: 'hseNeuroscience', href: 'https://neuro.hse.ru/', kind: SOURCE_KIND.ORGANIZATION },
    ],
  },
];
