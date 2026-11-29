export const HOME_TOPIC_IDS = [
  'neuron',
  'synapses',
  'anatomy',
  'senses',
  'memory',
  'sleep',
] as const;

export const NEXT_TOPIC_IDS = [
  'spinalCord',
  'sensorySystems',
  'hormones',
  'muscles',
  'genetics',
  'methods',
] as const;

export const ATLAS_STEP_IDS = ['find', 'understand', 'connect', 'check'] as const;

export const ATLAS_STATS = [
  { id: 'structures', value: '28' },
  { id: 'processes', value: '13' },
  { id: 'neurotransmitters', value: '9' },
] as const;

export const LIBRARY_GROUPS = [
  {
    id: 'atlases',
    links: [
      { id: 'allenBrainAtlas', href: 'https://human.brain-map.org/' },
      {
        id: 'brainAtlases',
        href: 'https://www.humanbrainproject.eu/en/science-development/focus-areas/brain-atlases/',
      },
      { id: 'brainFacts', href: 'https://www.brainfacts.org/' },
      { id: 'allenEducation', href: 'https://alleninstitute.org/education/resources' },
      { id: 'connectome', href: 'https://www.humanconnectome.org/' },
    ],
  },
  {
    id: 'articles',
    links: [
      { id: 'memoryEngrams', href: 'https://pmc.ncbi.nlm.nih.gov/articles/10618102/' },
      { id: 'pubmedRecord', href: 'https://pubmed.ncbi.nlm.nih.gov/26876924/' },
      { id: 'memoryNetworks', href: 'https://pmc.ncbi.nlm.nih.gov/articles/PMC12945457/' },
      { id: 'neuroplasticityReview', href: 'https://pmc.ncbi.nlm.nih.gov/articles/PMC11234674/' },
      { id: 'cerebralPlasticity', href: 'https://pmc.ncbi.nlm.nih.gov/articles/PMC11852462/' },
      { id: 'synapticPlasticity', href: 'https://pmc.ncbi.nlm.nih.gov/articles/PMC9700665/' },
      {
        id: 'mappingTheBrain',
        href: 'https://www.brainfacts.org/brain-anatomy-and-function/anatomy/2012/mapping-the-brain',
      },
    ],
  },
  {
    id: 'videos',
    links: [
      { id: 'youtubeNeuron', href: 'https://www.youtube.com/watch?v=0qlgd8HLn_M' },
      { id: 'youtubeBrain', href: 'https://www.youtube.com/watch?v=9UHAOi7NxOk' },
      { id: 'youtubeMemory', href: 'https://www.youtube.com/watch?v=WiLhAOaBkSA' },
      { id: 'tedSleep', href: 'https://www.ted.com/talks/russell_foster_why_do_we_sleep' },
      { id: 'tedStroke', href: 'https://www.ted.com/talks/jill_bolte_taylor_my_stroke_of_insight' },
      {
        id: 'brainInstitute',
        href: 'https://vk.com/anokhinfans?z=video-74058720_171123828%2Fc2aaf0069b5df5f300',
      },
      { id: 'rutubeLecture', href: 'https://rutube.ru/video/3b2c1d38bffc44663fc6123ff728849e/' },
      { id: 'hseVideos', href: 'https://neuro.hse.ru/videos' },
      { id: 'neurobiologyRu', href: 'https://www.neurobiology.ru/doc/index.php?ID=49' },
    ],
  },
  {
    id: 'libraries',
    links: [
      { id: 'pubmed', href: 'https://pubmed.ncbi.nlm.nih.gov/' },
      { id: 'pubmedCentral', href: 'https://pmc.ncbi.nlm.nih.gov/' },
      { id: 'nature', href: 'https://www.nature.com/subjects/neuroscience' },
      { id: 'science', href: 'https://www.science.org/' },
      { id: 'frontiers', href: 'https://www.frontiersin.org/journals/neuroscience' },
      { id: 'hseNeuroscience', href: 'https://neuro.hse.ru/' },
    ],
  },
] as const;

export const REVIEWS_SHOWN = 12;

export const REVIEW_SKELETONS = 3;

export const ATLAS_CANVAS_ID = 'brain3d';

export const ATLAS_EMBED_TIMEOUT_MS = 10_000;

export const ATLAS_PREVIEW_SIZE = { width: 880, height: 632 } as const;
