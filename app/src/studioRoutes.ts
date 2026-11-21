const studioPaths = {
  home: 'home',
  analytics: 'analytics',
  integrations: 'integrations',
  calendar: 'calendar',
  clips: 'clips',
  campaigns: 'campaigns',
  system_lab: 'system-lab',
  pages: 'pages',
} as const

export type StudioTab = keyof typeof studioPaths | 'video_intelligence'

export function readStudioTab(hash: string): keyof typeof studioPaths | undefined {
  if (!hash) return 'home'
  const path = hash.replace(/^#\/?/, '').split(/[/?]/, 1)[0]
  return (Object.keys(studioPaths) as (keyof typeof studioPaths)[]).find(tab => studioPaths[tab] === path)
}

export function studioTabHash(tab: string): string | undefined {
  return Object.hasOwn(studioPaths, tab) ? '#' + studioPaths[tab as keyof typeof studioPaths] : undefined
}
