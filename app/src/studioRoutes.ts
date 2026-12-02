const studioPaths = {
  home: 'dashboard',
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
  if (!hash || hash === '#' || hash === '#/') return 'home'
  const path = hash.replace(/^#\/?/, '').split(/[/?]/, 1)[0]
  if (!path || path === 'home' || path === 'dashboard') return 'home'
  if (path === 'projects') return 'clips'
  return (Object.keys(studioPaths) as (keyof typeof studioPaths)[]).find(tab => studioPaths[tab] === path)
}

export function studioTabHash(tab: string): string | undefined {
  if (tab === 'dashboard' || tab === 'home') return '#dashboard'
  if (tab === 'projects' || tab === 'clips') return '#clips'
  return Object.hasOwn(studioPaths, tab) ? '#' + studioPaths[tab as keyof typeof studioPaths] : undefined
}
