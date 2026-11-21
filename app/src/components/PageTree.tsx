import { useState, useMemo, useEffect } from 'react'
import './PageTree.css'

export type NodeType = 'tab' | 'route' | 'subroute' | 'view' | 'modal' | 'dead'

export interface PageNode {
  id: string
  name: string
  type: NodeType
  file: string
  routeHash?: string
  tabId?: string
  appView?: string
  description: string
  category: 'workspace' | 'video_intelligence' | 'system_lab' | 'app_views' | 'modals' | 'legacy'
  repeatWarning?: {
    clusterId: string
    conflictsWith: string[]
    reason: string
    recommendation: string
    severity: 'high' | 'medium' | 'info'
  }
  children?: PageNode[]
}

export interface RefactorCluster {
  id: string
  title: string
  severity: 'high' | 'medium' | 'info'
  problem: string
  primaryFile: string
  redundantFiles: string[]
  solution: string
  checklistTasks: string[]
}

const REFACTOR_CLUSTERS: RefactorCluster[] = [
  {
    id: 'clips-displays',
    title: 'Cluster 4: Clip Reviewing & Showcases Overlap',
    severity: 'medium',
    problem: 'Clips are displayed across ProjectClips.tsx, ClipsShowcase.tsx, ClipDetails.tsx, and VideoIntelligenceSourceShorts.tsx, each with slightly differing card layouts, video players, and action buttons.',
    primaryFile: 'app/src/components/ProjectClips.tsx & ClipsShowcase.tsx',
    redundantFiles: ['app/src/components/VideoIntelligenceSourceShorts.tsx', 'app/src/components/VideoIntelligenceShortDetail.tsx'],
    solution: 'Extract a shared ClipCard / ClipVideoPlayer component used by both the project pipeline outputs and Video Intelligence shorts.',
    checklistTasks: [
      'Extract reusable clip video player & score badge into a shared widget',
      'Ensure consistent aspect ratio preview across Studio Clips tab and Video Intelligence'
    ]
  },
  {
    id: 'review-queues',
    title: 'Cluster 7: Human Review & Ground Truth Queues',
    severity: 'medium',
    problem: 'RegionalGroundTruthReview.tsx (21 KB) and ObservationReview.tsx (11 KB) represent older human-review screens, while VideoIntelligenceReview.tsx (7.6 KB) serves the modern review queue.',
    primaryFile: 'app/src/components/VideoIntelligenceReview.tsx',
    redundantFiles: ['app/src/components/RegionalGroundTruthReview.tsx', 'app/src/components/ObservationReview.tsx'],
    solution: 'Integrate observations mode from ObservationReview into VideoIntelligenceReview observation tab and sunset separate review components.',
    checklistTasks: [
      'Ensure VideoIntelligenceReview mode=observations covers all ObservationReview features',
      'Deprecate RegionalGroundTruthReview or isolate to SystemLab experiments'
    ]
  }
]

const PAGE_TREE: PageNode[] = [
  {
    id: 'top-workspace',
    name: '1. Left Navbar Workspace Tabs',
    type: 'tab',
    file: 'app/src/components/RedesignedStudio.tsx',
    description: 'Main navigation tabs accessible via the left sidebar of the application workspace.',
    category: 'workspace',
    children: [
      {
        id: 'tab-home',
        name: 'Home / Dashboard',
        type: 'tab',
        tabId: 'home',
        file: 'app/src/components/RedesignedStudio.tsx',
        description: 'Default landing screen. Video URL intake, active pipeline status banner, and searchable project grid with batch deletion.',
        category: 'workspace',
        children: [
          {
            id: 'modal-creative-v2',
            name: 'Clip setup',
            type: 'view',
            file: 'app/src/components/CreativeSetupV2.tsx',
            description: 'Choose a clip layout, preview the result, or expand settings for captions, branding, and reference styles.',
            category: 'workspace'
          },
          {
            id: 'modal-magic-run',
            name: 'Quick Run / Magic Intake Modal',
            type: 'modal',
            file: 'app/src/components/RedesignedStudio.tsx',
            description: 'Prompt modal for quick paste of YouTube, TikTok, or Instagram URLs.',
            category: 'modals'
          },
          {
            id: 'modal-upload',
            name: 'Video File Upload Modal',
            type: 'modal',
            file: 'app/src/components/RedesignedStudio.tsx',
            description: 'Direct drag-and-drop file upload dialog supporting MP4, MOV, and WebM up to 5 GB.',
            category: 'modals'
          }
        ]
      },
      {
        id: 'tab-analytics',
        name: 'Analytics Dashboard',
        type: 'tab',
        tabId: 'analytics',
        file: 'app/src/components/RedesignedStudio.tsx',
        description: 'Aggregated view counts, likes, shares, and loop performance across connected social platforms.',
        category: 'workspace',
        children: [
          {
            id: 'social-loop-panel',
            name: 'Social Loop Panel',
            type: 'subroute',
            file: 'app/src/components/SocialLoopPanel.tsx',
            description: 'Automated feedback loop sync with Instagram, YouTube, and TikTok channels.',
            category: 'workspace'
          }
        ]
      },
      {
        id: 'tab-calendar',
        name: 'Content Calendar',
        type: 'tab',
        tabId: 'calendar',
        file: 'app/src/components/RedesignedStudio.tsx',
        description: 'Interactive publishing calendar for scheduling planned clips and reviewing social drops.',
        category: 'workspace'
      },
      {
        id: 'tab-clips',
        name: 'Clips Showcase & Libraries',
        type: 'tab',
        tabId: 'clips',
        file: 'app/src/components/RedesignedStudio.tsx & ClipsShowcase.tsx',
        description: 'Gallery of all generated deliverables across all projects, with direct download and preview.',
        category: 'workspace',
        repeatWarning: {
          clusterId: 'clips-displays',
          conflictsWith: ['ProjectClips.tsx', 'VideoIntelligenceSourceShorts.tsx'],
          reason: 'Multiple places show clip lists with overlapping card presentation logic.',
          recommendation: 'Share clip preview components.',
          severity: 'medium'
        }
      },
      {
        id: 'tab-campaigns',
        name: 'Campaigns Organizer',
        type: 'tab',
        tabId: 'campaigns',
        file: 'app/src/components/RedesignedStudio.tsx & Campaigns.tsx',
        description: 'Group clips by client, theme, or social channel campaign.',
        category: 'workspace'
      },
      {
        id: 'tab-video-intelligence',
        name: 'Video Intelligence Hub',
        type: 'tab',
        tabId: 'video_intelligence',
        routeHash: '#video-intelligence/library',
        file: 'app/src/components/RedesignedStudio.tsx',
        description: 'Deep video analysis, viral candidate extraction, style learning, and source video registry.',
        category: 'video_intelligence'
      },
      {
        id: 'tab-system-lab',
        name: 'System Lab',
        type: 'tab',
        tabId: 'system_lab',
        routeHash: '#system-lab',
        file: 'app/src/components/SystemLab.tsx',
        description: 'ML/DSP experimental suite, DAG pipeline architecture visualizer, run trace debugger, and benchmarks.',
        category: 'system_lab'
      },
      {
        id: 'tab-integrations',
        name: 'Settings · API & Integrations',
        type: 'tab',
        tabId: 'integrations',
        file: 'app/src/components/RedesignedStudio.tsx',
        description: 'Configuration for Gemini API keys, Ollama host, Whisper models, and social oauth links.',
        category: 'workspace'
      },
      {
        id: 'tab-pages-tree',
        name: 'Pages Tree (Current Tab)',
        type: 'tab',
        tabId: 'pages',
        routeHash: '#pages',
        file: 'app/src/components/PageTree.tsx',
        description: 'Visual tree of all project pages, routes, modals, and identified code overlap clusters.',
        category: 'workspace'
      },
      {
        id: 'tab-templates-catalog',
        name: 'Catalog Șabloane & Editor OpusClip (5 Template Families)',
        type: 'route',
        routeHash: '#templates',
        file: 'app/src/templates/CatalogPage.tsx',
        description: 'Catalog media-led întunecat (Epic Games Store reference) și Workspace 3 coloane (OpusClip reference) cu 5 pagini conectate pentru fiecare șablon.',
        category: 'workspace',
        children: [
          {
            id: 'tmpl-stream-reframe',
            name: '1. Streamer Reframe & Dual Split (5 Pași)',
            type: 'subroute',
            routeHash: '#template/stream-reframe/1',
            file: 'app/src/templates/TemplateShell.tsx',
            description: '16:9 Raw la 9:16 Short, Facecam placement, Gameplay crop, VU meter.',
            category: 'workspace'
          },
          {
            id: 'tmpl-podcast-cohost',
            name: '2. Podcast Co-Host & Active Speaker (5 Pași)',
            type: 'subroute',
            routeHash: '#template/podcast-cohost/1',
            file: 'app/src/templates/TemplateShell.tsx',
            description: 'Voice Diarization, Auto-zoom pe vorbitor activ, Subtitrări Hormozi.',
            category: 'workspace'
          },
          {
            id: 'tmpl-football-spotlight',
            name: '3. Football Spotlight & Player Tracking (5 Pași)',
            type: 'subroute',
            routeHash: '#template/football-spotlight/1',
            file: 'app/src/templates/TemplateShell.tsx',
            description: 'Selecție jucător (Kane/Cristiano/Raphinha/Messi), inel pulsant, spotlight reglabil 0-100%, slow-mo 0.35x.',
            category: 'workspace'
          },
          {
            id: 'tmpl-kinetic-viral',
            name: '4. Kinetic Viral Reel (5 Pași)',
            type: 'subroute',
            routeHash: '#template/kinetic-viral/1',
            file: 'app/src/templates/TemplateShell.tsx',
            description: 'Compoziție Remotion cu text editabil în timp real, timeline scrubber, preseturi animație.',
            category: 'workspace'
          },
          {
            id: 'tmpl-character-story',
            name: '5. Character Story Studio (5 Pași)',
            type: 'subroute',
            routeHash: '#template/character-story/1',
            file: 'app/src/templates/TemplateShell.tsx',
            description: 'Input scenariu poveste, selecție avatar Peter Griffin / Rick & Morty, fundal Subway Surfers / Minecraft.',
            category: 'workspace'
          }
        ]
      }
    ]
  },
  {
    id: 'sec-video-intelligence',
    name: '2. Video Intelligence Sub-Routes (#video-intelligence/*)',
    type: 'route',
    file: 'app/src/components/videoIntelligenceRoute.ts',
    routeHash: '#video-intelligence/library',
    description: 'Nested routes managed by readIntelligenceRoute in videoIntelligenceRoute.ts.',
    category: 'video_intelligence',
    children: [
      {
        id: 'vi-library',
        name: 'Library Section',
        type: 'route',
        routeHash: '#video-intelligence/library',
        file: 'app/src/components/VideoIntelligenceLibrary.tsx',
        description: 'Catalog of processed source videos with metadata, search, and action menus.',
        category: 'video_intelligence',
        children: [
          {
            id: 'vi-source-detail',
            name: 'Source Overview',
            type: 'subroute',
            routeHash: '#video-intelligence/source/:id',
            file: 'app/src/components/VideoIntelligenceSource.tsx',
            description: 'Individual source video overview with thumbnail, duration, speaker breakdown, and navigation.',
            category: 'video_intelligence'
          },
          {
            id: 'vi-source-intel',
            name: 'Source Intelligence & Signals',
            type: 'subroute',
            routeHash: '#video-intelligence/source/:id/analyze',
            file: 'app/src/components/VideoIntelligenceSourceIntelligence.tsx',
            description: 'Signal plots, speech transcript, detected visual objects, and scoring timeline.',
            category: 'video_intelligence',

          },
          {
            id: 'vi-source-shorts',
            name: 'Source Extracted Shorts',
            type: 'subroute',
            routeHash: '#video-intelligence/source/:id/shorts',
            file: 'app/src/components/VideoIntelligenceSourceShorts.tsx',
            description: 'Candidate short clips generated from this specific source video.',
            category: 'video_intelligence'
          },
          {
            id: 'vi-source-short-detail',
            name: 'Short Detail & Review',
            type: 'subroute',
            routeHash: '#video-intelligence/source/:id/short/:shortId',
            file: 'app/src/components/VideoIntelligenceShortDetail.tsx',
            description: 'Deep dive into single short: hook duration, retention curve estimate, and caption alignment.',
            category: 'video_intelligence'
          },
          {
            id: 'vi-source-timeline',
            name: 'Source Timeline Inspector',
            type: 'subroute',
            file: 'app/src/components/VideoIntelligenceTimeline.tsx',
            description: 'Interactive scrubbing bar highlighting cut markers and audio energy peaks.',
            category: 'video_intelligence'
          },
          {
            id: 'vi-source-transcript',
            name: 'Source Transcript View',
            type: 'subroute',
            file: 'app/src/components/VideoIntelligenceTranscript.tsx',
            description: 'Word-level synchronized transcript inspector.',
            category: 'video_intelligence'
          }
        ]
      },
      {
        id: 'vi-discover',
        name: 'Discover & Creators',
        type: 'route',
        routeHash: '#video-intelligence/discover',
        file: 'app/src/components/VideoIntelligenceDiscover.tsx',
        description: 'Explore viral creator channels, top trending videos, and discover source content.',
        category: 'video_intelligence',
        children: [
          {
            id: 'vi-creator-profile',
            name: 'Creator Channel Profile',
            type: 'subroute',
            routeHash: '#video-intelligence/creator/:creatorId',
            file: 'app/src/components/VideoIntelligenceDiscover.tsx',
            description: 'Creator specific metrics, source video catalog, and average virality scores.',
            category: 'video_intelligence'
          },
          {
            id: 'vi-research-activity',
            name: 'Research Queue Activity',
            type: 'subroute',
            routeHash: '#video-intelligence/discover/activity',
            file: 'app/src/components/VideoIntelligenceResearchActivity.tsx',
            description: 'Background discovery tasks and automated creator scraping queues.',
            category: 'video_intelligence'
          }
        ]
      },
      {
        id: 'vi-analyze',
        name: 'Analyze / Collections',
        type: 'route',
        routeHash: '#video-intelligence/analyze',
        file: 'app/src/components/VideoIntelligenceCollections.tsx',
        description: 'Batch multi-source video intelligence collections and cross-source comparisons.',
        category: 'video_intelligence',
        children: [
          {
            id: 'vi-collection-inspector',
            name: 'Collection Inspector',
            type: 'subroute',
            file: 'app/src/components/CollectionInspector.tsx',
            description: 'Detailed view of collection contents, cluster groupings, and shared patterns.',
            category: 'video_intelligence'
          },
          {
            id: 'vi-collection-wizard',
            name: 'Collection Wizard',
            type: 'subroute',
            file: 'app/src/components/dataset/CollectionWizard.tsx',
            description: 'Step-by-step assistant for grouping videos into training or analysis datasets.',
            category: 'video_intelligence'
          }
        ]
      },
      {
        id: 'vi-review',
        name: 'Human Review Queue',
        type: 'route',
        routeHash: '#video-intelligence/review',
        file: 'app/src/components/VideoIntelligenceReview.tsx',
        description: 'Quality assurance queue for human evaluation of candidate hooks and clips.',
        category: 'video_intelligence',
        repeatWarning: {
          clusterId: 'review-queues',
          conflictsWith: ['RegionalGroundTruthReview.tsx', 'ObservationReview.tsx'],
          reason: 'Overlaps with standalone ground truth and observation review pages.',
          recommendation: 'Unify review modes under VideoIntelligenceReview.',
          severity: 'medium'
        },
        children: [
          {
            id: 'vi-review-obs',
            name: 'Review Observations Mode',
            type: 'subroute',
            routeHash: '#video-intelligence/review?mode=observations',
            file: 'app/src/components/VideoIntelligenceReview.tsx',
            description: 'Review granular annotation events and model prediction errors.',
            category: 'video_intelligence'
          }
        ]
      },
      {
        id: 'vi-compare',
        name: 'Compare Videos / Sources',
        type: 'route',
        routeHash: '#video-intelligence/compare',
        file: 'app/src/components/VideoIntelligenceCompare.tsx',
        description: 'Side-by-side comparative analyzer for two source videos or alternative edits.',
        category: 'video_intelligence'
      },
      {
        id: 'vi-learning',
        name: 'Style Learning & References',
        type: 'route',
        routeHash: '#video-intelligence/learning',
        file: 'app/src/components/VideoIntelligenceLearning.tsx',
        description: 'Style profile learning from viral reference reels and TikToks.',
        category: 'video_intelligence',
        children: [
          {
            id: 'vi-learning-backups',
            name: 'Learning Backups Panel',
            type: 'modal',
            routeHash: '#video-intelligence/learning?panel=backups',
            file: 'app/src/components/BackupPanel.tsx',
            description: 'Backup snapshots of trained style profiles and reference weights.',
            category: 'modals'
          }
        ]
      },
      {
        id: 'vi-legacy',
        name: 'Legacy Compatibility Route',
        type: 'route',
        routeHash: '#analyzer/... & #dataset/...',
        file: 'app/src/components/VideoIntelligenceLegacyRoute.tsx',
        description: 'Translates historical bookmark URLs into modern Video Intelligence hashes.',
        category: 'legacy'
      }
    ]
  },
  {
    id: 'sec-system-lab',
    name: '3. System Lab Architecture & Experiments (#system-lab)',
    type: 'route',
    routeHash: '#system-lab',
    file: 'app/src/components/SystemLab.tsx',
    description: 'Internal DSP & ML verification laboratory, pipeline node visualizer, and reproducibility benchmarks.',
    category: 'system_lab',
    children: [
      {
        id: 'sl-explore',
        name: 'Explore (22-Node Pipeline DAG)',
        type: 'subroute',
        file: 'app/src/components/SystemLab.tsx',
        description: 'Visual DAG of the entire Ideogen pipeline from Ingest -> Diarize -> ASR -> Scenes -> Candidates -> Camera -> Render with SHA-256 verification.',
        category: 'system_lab'
      },
      {
        id: 'sl-runs',
        name: 'Runs Trace Inspector',
        type: 'subroute',
        file: 'app/src/components/SystemLabTraceView.tsx',
        description: 'Detailed millisecond execution trace, waveform plots, and cursor fact inspector.',
        category: 'system_lab'
      },
      {
        id: 'sl-experiments',
        name: 'Experiment Workspaces',
        type: 'subroute',
        file: 'app/src/components/SystemLabExperimentWorkspace.tsx',
        description: 'Benchmarking suites for visual and audio detection accuracy.',
        category: 'system_lab',
        children: [
          {
            id: 'sl-exp-visual-truth',
            name: 'Visual Retrieval Truth',
            type: 'subroute',
            file: 'app/src/components/systemLab/VisualRetrievalTruth.tsx',
            description: 'Ground-truth benchmark for visual copy and source matching.',
            category: 'system_lab'
          },
          {
            id: 'sl-exp-sscd',
            name: 'SSCD Retrieval Baseline',
            type: 'subroute',
            file: 'app/src/components/systemLab/SscdRetrievalBaseline.tsx',
            description: 'Self-Supervised Copy Detection benchmark against ground truth transforms.',
            category: 'system_lab'
          },
          {
            id: 'sl-exp-orb',
            name: 'ORB Feature Matching Baseline',
            type: 'subroute',
            file: 'app/src/components/systemLab/OrbRetrievalBaseline.tsx',
            description: 'Classical computer vision keypoint matching baseline.',
            category: 'system_lab'
          },
          {
            id: 'sl-exp-boundaries',
            name: 'Graphic Boundary Review & Eval',
            type: 'subroute',
            file: 'app/src/components/systemLab/GraphicBoundaryReview.tsx',
            description: 'Evaluator for caption bounding boxes and safe zone graphics.',
            category: 'system_lab'
          },
          {
            id: 'sl-exp-temporal',
            name: 'Bounded Temporal Localization',
            type: 'subroute',
            file: 'app/src/components/systemLab/BoundedTemporalLocalization.tsx',
            description: 'Timestamp alignment verification between speech audio and visual cuts.',
            category: 'system_lab'
          }
        ]
      },
      {
        id: 'sl-sandbox',
        name: 'System Lab Sandbox',
        type: 'subroute',
        file: 'app/src/components/SystemLabSandbox.tsx',
        description: 'Isolated testbed for testing pipeline nodes on synthetic inputs.',
        category: 'system_lab'
      }
    ]
  },
  {
    id: 'sec-app-views',
    name: '4. App-Level Views & Dedicated Editors (App.tsx)',
    type: 'view',
    file: 'app/src/App.tsx',
    description: 'Top-level view states managed in App.tsx (state: view).',
    category: 'app_views',
    children: [
      {
        id: 'view-project-clips',
        name: 'Project Clips View (Job Finished)',
        type: 'view',
        appView: 'project',
        routeHash: '#project/:id/clips',
        file: 'app/src/components/ProjectClips.tsx',
        description: 'Full-screen clip review dashboard rendered upon job completion. Grid of clips, download buttons, aspect ratio switcher.',
        category: 'app_views'
      },
      {
        id: 'view-project-detail',
        name: 'Project Lifecycle Detail (Job Running)',
        type: 'view',
        appView: 'project-detail',
        routeHash: '#project/:id/lifecycle',
        file: 'app/src/components/ProjectLifecycleDetail.tsx',
        description: 'Real-time progress bars for each pipeline stage: diarize, events, scan candidates, judge, direct camera, render.',
        category: 'app_views'
      },
      {
        id: 'view-clip-details',
        name: 'Clip Details View',
        type: 'view',
        appView: 'clip-details',
        file: 'app/src/components/ClipDetails.tsx',
        description: 'In-depth inspection of a single clip: viral justification, speaker turns, visual framing timeline.',
        category: 'app_views'
      },
      {
        id: 'view-clip-editor',
        name: 'Clip Editor (Subtitle & Trim Editor)',
        type: 'view',
        appView: 'clip-editor',
        file: 'app/src/components/ClipEditor.tsx',
        description: 'Live interactive editor: subtitle text and timing correction, word highlight colors, crop fine-tuning, and one-click re-render.',
        category: 'app_views'
      }
    ]
  },
  {
    id: 'sec-modals',
    name: '5. Modals, Dialogs & Utility Overlays',
    type: 'modal',
    file: 'app/src/components/',
    description: 'Dialogs and floating overlays invoked across various views.',
    category: 'modals',
    children: [
      {
        id: 'modal-key',
        name: 'Key Modal (API Keys)',
        type: 'modal',
        file: 'app/src/components/KeyModal.tsx',
        description: 'Popup for setting Gemini, OpenAI, or local Ollama endpoints.',
        category: 'modals'
      },
      {
        id: 'modal-ig',
        name: 'Instagram Connect Modal',
        type: 'modal',
        file: 'app/src/components/IgModal.tsx',
        description: 'Instagram Graph API access token and account selector modal.',
        category: 'modals'
      },
      {
        id: 'modal-crop',
        name: 'Source Crop Dialog',
        type: 'modal',
        file: 'app/src/components/SourceCropDialog.tsx',
        description: 'Visual crop boundary adjustment tool for framing speakers in vertical formats.',
        category: 'modals'
      },
      {
        id: 'modal-gold-retention',
        name: 'Gold Retention Archive Modal',
        type: 'modal',
        file: 'app/src/components/GoldRetentionModal.tsx',
        description: 'High-performing viral examples modal for comparing retention metrics.',
        category: 'modals'
      },
      {
        id: 'modal-caption-preview',
        name: 'Caption Preset Preview Modal',
        type: 'modal',
        file: 'app/src/components/CaptionPresetPreview.tsx',
        description: 'Animated subtitle demo showing word-by-word active highlight animations.',
        category: 'modals'
      },
      {
        id: 'modal-template-preview',
        name: 'Template Preset Preview Modal',
        type: 'modal',
        file: 'app/src/components/TemplatePreview.tsx',
        description: 'Visual layout mockup for multi-speaker split screens.',
        category: 'modals'
      }
    ]
  }
]

interface Props {
  onSelectTab: (tab: string) => void
  onNavigateHash: (hash: string) => void
}

export default function PageTree({ onSelectTab, onNavigateHash }: Props) {
  const [activeViewMode, setActiveViewMode] = useState<'tree' | 'clusters' | 'checklist'>('tree')
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedCategory, setSelectedCategory] = useState<string>('all')
  const [expandedBranches, setExpandedBranches] = useState<Set<string>>(
    new Set(['top-workspace', 'sec-video-intelligence', 'sec-system-lab', 'sec-app-views', 'sec-modals'])
  )
  const [expandedDetails, setExpandedDetails] = useState<Set<string>>(new Set())
  const [completedTasks, setCompletedTasks] = useState<Set<string>>(() => {
    try {
      const saved = localStorage.getItem('ideogen_refactor_tasks')
      return saved ? new Set(JSON.parse(saved)) : new Set()
    } catch {
      return new Set()
    }
  })

  useEffect(() => {
    try {
      localStorage.setItem('ideogen_refactor_tasks', JSON.stringify([...completedTasks]))
    } catch {
      // ignore storage failure
    }
  }, [completedTasks])

  const currentTasks = REFACTOR_CLUSTERS.flatMap(cluster => cluster.checklistTasks)
  const completedCount = currentTasks.filter(task => completedTasks.has(task)).length

  const toggleTask = (task: string) => {
    setCompletedTasks((prev) => {
      const next = new Set(prev)
      next.has(task) ? next.delete(task) : next.add(task)
      return next
    })
  }

  const toggleBranch = (id: string) => {
    setExpandedBranches((prev) => {
      const next = new Set(prev)
      next.has(id) ? next.delete(id) : next.add(id)
      return next
    })
  }

  const toggleDetails = (id: string) => {
    setExpandedDetails((prev) => {
      const next = new Set(prev)
      next.has(id) ? next.delete(id) : next.add(id)
      return next
    })
  }

  const expandAll = () => {
    const allIds = new Set<string>()
    const collect = (nodes: PageNode[]) => {
      nodes.forEach((n) => {
        allIds.add(n.id)
        if (n.children) collect(n.children)
      })
    }
    collect(PAGE_TREE)
    setExpandedBranches(allIds)
  }

  const collapseAll = () => {
    setExpandedBranches(new Set())
  }

  // Count stats
  const stats = useMemo(() => {
    let totalNodes = 0
    let totalTabs = 0
    let totalRoutes = 0
    let totalModals = 0
    let totalRepeated = 0

    const count = (nodes: PageNode[]) => {
      nodes.forEach((n) => {
        totalNodes++
        if (n.type === 'tab') totalTabs++
        if (n.type === 'route' || n.type === 'subroute') totalRoutes++
        if (n.type === 'modal') totalModals++
        if (n.repeatWarning) totalRepeated++
        if (n.children) count(n.children)
      })
    }
    count(PAGE_TREE)
    return { totalNodes, totalTabs, totalRoutes, totalModals, totalRepeated, totalClusters: REFACTOR_CLUSTERS.length }
  }, [])

  // Filter tree
  const filterNode = (node: PageNode): PageNode | null => {
    const query = searchQuery.trim().toLowerCase()
    const matchesSearch =
      !query ||
      node.name.toLowerCase().includes(query) ||
      node.file.toLowerCase().includes(query) ||
      (node.routeHash && node.routeHash.toLowerCase().includes(query)) ||
      node.description.toLowerCase().includes(query) ||
      (node.repeatWarning && (
        node.repeatWarning.reason.toLowerCase().includes(query) ||
        node.repeatWarning.recommendation.toLowerCase().includes(query)
      ))

    const matchesCategory =
      selectedCategory === 'all' ||
      (selectedCategory === 'repeated' && !!node.repeatWarning) ||
      (selectedCategory === 'legacy' && node.category === 'legacy') ||
      node.category === selectedCategory ||
      (selectedCategory === 'modals' && node.type === 'modal')

    // Filter children
    const filteredChildren = node.children
      ? (node.children.map(filterNode).filter(Boolean) as PageNode[])
      : []

    if (matchesSearch && matchesCategory) {
      return { ...node, children: filteredChildren.length ? filteredChildren : node.children }
    }

    if (filteredChildren.length > 0) {
      return { ...node, children: filteredChildren }
    }

    return null
  }

  const displayedTree = useMemo(() => {
    if (!searchQuery && selectedCategory === 'all') return PAGE_TREE
    return PAGE_TREE.map(filterNode).filter(Boolean) as PageNode[]
  }, [searchQuery, selectedCategory])

  const renderNode = (node: PageNode, depth = 0) => {
    const hasChildren = node.children && node.children.length > 0
    const isExpanded = expandedBranches.has(node.id) || !!searchQuery
    const isDetailsOpen = expandedDetails.has(node.id)
    const isRepeated = !!node.repeatWarning
    const isDead = node.type === 'dead'
    const hash = node.routeHash && !/:[a-z]|\.\.\.|\s/i.test(node.routeHash) ? node.routeHash : undefined
    const { tabId } = node
    const open = hash
      ? () => onNavigateHash(hash)
      : tabId ? () => onSelectTab(tabId) : undefined

    return (
      <div key={node.id} className={`pt-node-item ${isRepeated ? 'is-repeated' : ''} ${isDead ? 'is-dead' : ''}`}>
        <div className="pt-node-primary-row">
          {depth > 0 && <span className="pt-indent-spacer" style={{ width: `${depth * 20}px` }} />}
          
          {hasChildren && (
            <button
              type="button"
              className={`pt-toggle-caret ${isExpanded ? 'open' : ''}`}
              onClick={() => toggleBranch(node.id)}
              aria-label="Toggle node children"
            >
              ▶
            </button>
          )}

          <span className={`pt-type-badge pt-type-${node.type}`}>{node.type}</span>

          <span className="pt-node-name">{node.name}</span>

          {node.routeHash && <span className="pt-node-route-hash">{node.routeHash}</span>}

          <span className="pt-node-file">{node.file}</span>

          <div className="pt-node-actions">
            {open && (
              <button
                type="button"
                className="pt-nav-btn"
                title="Go to this page / route"
                onClick={open}
              >
                Open ↗
              </button>
            )}
            <button
              type="button"
              className="pt-info-btn"
              onClick={() => toggleDetails(node.id)}
              title="Show details & refactor note"
            >
              {isDetailsOpen ? 'Hide' : 'Info'}
            </button>
          </div>
        </div>

        {isRepeated && node.repeatWarning && (
          <div className="pt-repeat-warning" style={{ marginLeft: depth > 0 ? `${depth * 20}px` : undefined }}>
            <span className="pt-repeat-warning-title">
              ⚠️ Refactoring Warning · Repeating / Overlapping Page
            </span>
            <p className="pt-repeat-warning-desc">{node.repeatWarning.reason}</p>
            <span className="pt-repeat-recommendation">
              💡 Recommendation: {node.repeatWarning.recommendation}
            </span>
          </div>
        )}

        {isDetailsOpen && (
          <div className="pt-node-details" style={{ marginLeft: depth > 0 ? `${depth * 20}px` : undefined }}>
            <p style={{ margin: '0 0 6px 0' }}><strong>Description:</strong> {node.description}</p>
            <p style={{ margin: '0 0 6px 0' }}><strong>Source File:</strong> <code>{node.file}</code></p>
            {node.routeHash && <p style={{ margin: '0 0 6px 0' }}><strong>URL Route Hash:</strong> <code>{node.routeHash}</code></p>}
            {node.tabId && <p style={{ margin: '0 0 6px 0' }}><strong>Sidebar Tab ID:</strong> <code>{node.tabId}</code></p>}
            {node.appView && <p style={{ margin: 0 }}><strong>App View State:</strong> <code>{node.appView}</code></p>}
          </div>
        )}

        {hasChildren && isExpanded && (
          <div className="pt-subnodes">
            {node.children!.map((child) => renderNode(child, depth + 1))}
          </div>
        )}
      </div>
    )
  }

  return (
    <div className="page-tree-container">
      {/* Header */}
      <div className="page-tree-header">
        <div className="page-tree-title-row">
          <h1 className="page-tree-title">
            <svg viewBox="0 0 24 24" width="22" height="22" stroke="currentColor" strokeWidth="2" fill="none" strokeLinecap="round" strokeLinejoin="round">
              <rect x="3" y="3" width="7" height="5" rx="1"/>
              <rect x="14" y="9" width="7" height="5" rx="1"/>
              <rect x="14" y="16" width="7" height="5" rx="1"/>
              <path d="M6.5 8v10h7.5M6.5 11.5H14"/>
            </svg>
            Page map
          </h1>
        </div>
        <p className="page-tree-subtitle">
          Find a screen, inspect its source file, or track remaining cleanup.
        </p>
      </div>

      {/* Summary Stats */}
      <div className="page-tree-stats">
        <div className="pt-stat-card">
          <span className="pt-stat-num">{stats.totalNodes}</span>
          <span className="pt-stat-label">Total Pages & Views</span>
        </div>
        <div className="pt-stat-card">
          <span className="pt-stat-num">{stats.totalTabs}</span>
          <span className="pt-stat-label">Sidebar Tabs</span>
        </div>
        <div className="pt-stat-card">
          <span className="pt-stat-num">{stats.totalRoutes}</span>
          <span className="pt-stat-label">Deep Routes</span>
        </div>
        <div className="pt-stat-card">
          <span className="pt-stat-num">{stats.totalModals}</span>
          <span className="pt-stat-label">Modals & Dialogs</span>
        </div>
        <div className="pt-stat-card alert">
          <span className="pt-stat-num">{stats.totalClusters}</span>
          <span className="pt-stat-label">⚠️ Overlap Clusters ({stats.totalRepeated} nodes)</span>
        </div>
      </div>

      {/* Inner Mode Switcher */}
      <div className="pt-mode-nav">
        <button
          type="button"
          className={`pt-mode-btn ${activeViewMode === 'tree' ? 'active' : ''}`}
          onClick={() => setActiveViewMode('tree')}
        >
          <svg viewBox="0 0 24 24" width="16" height="16" stroke="currentColor" strokeWidth="2" fill="none">
            <line x1="6" y1="3" x2="6" y2="15"></line>
            <circle cx="18" cy="6" r="3"></circle>
            <circle cx="6" cy="18" r="3"></circle>
            <path d="M18 9a9 9 0 0 1-9 9"></path>
          </svg>
          Interactive Page Tree
          <span className="pt-mode-pill">{displayedTree.length} sections</span>
        </button>

        <button
          type="button"
          className={`pt-mode-btn ${activeViewMode === 'clusters' ? 'active' : ''}`}
          onClick={() => setActiveViewMode('clusters')}
        >
          <svg viewBox="0 0 24 24" width="16" height="16" stroke="currentColor" strokeWidth="2" fill="none">
            <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>
            <line x1="12" y1="9" x2="12" y2="13"/>
            <line x1="12" y1="17" x2="12.01" y2="17"/>
          </svg>
          Duplicate & Repeating Clusters
          <span className="pt-mode-pill" style={{ background: '#fef3c7', color: '#b45309' }}>{REFACTOR_CLUSTERS.length} clusters</span>
        </button>

        <button
          type="button"
          className={`pt-mode-btn ${activeViewMode === 'checklist' ? 'active' : ''}`}
          onClick={() => setActiveViewMode('checklist')}
        >
          <svg viewBox="0 0 24 24" width="16" height="16" stroke="currentColor" strokeWidth="2" fill="none">
            <path d="M9 11l3 3L22 4"/>
            <path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>
          </svg>
          Refactoring Checklist
          <span className="pt-mode-pill">{completedCount} done</span>
        </button>
      </div>

      {activeViewMode === 'tree' && (
        <>
          {/* Search & Filter Toolbar */}
          <div className="pt-toolbar">
            <div className="pt-search-row">
              <div className="pt-search-wrapper">
                <span className="pt-search-icon">⌕</span>
                <input
                  type="text"
                  className="pt-search-input"
                  placeholder="Filter pages by name, file path, route hash, or keyword..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                />
                {searchQuery && (
                  <button type="button" className="pt-clear-btn" onClick={() => setSearchQuery('')}>
                    ✕
                  </button>
                )}
              </div>
              <div className="pt-expand-collapse-btns">
                <button type="button" className="pt-small-btn" onClick={expandAll}>
                  Expand All
                </button>
                <button type="button" className="pt-small-btn" onClick={collapseAll}>
                  Collapse All
                </button>
              </div>
            </div>

            {/* Filter Pills */}
            <div className="pt-filter-pills">
              <button
                type="button"
                className={`pt-filter-pill ${selectedCategory === 'all' ? 'active' : ''}`}
                onClick={() => setSelectedCategory('all')}
              >
                All Pages
              </button>
              <button
                type="button"
                className={`pt-filter-pill alert-pill ${selectedCategory === 'repeated' ? 'active' : ''}`}
                onClick={() => setSelectedCategory('repeated')}
              >
                ⚠️ Repeating / Overlaps ({stats.totalRepeated})
              </button>
              <button
                type="button"
                className={`pt-filter-pill ${selectedCategory === 'workspace' ? 'active' : ''}`}
                onClick={() => setSelectedCategory('workspace')}
              >
                Workspace Tabs ({stats.totalTabs})
              </button>
              <button
                type="button"
                className={`pt-filter-pill ${selectedCategory === 'video_intelligence' ? 'active' : ''}`}
                onClick={() => setSelectedCategory('video_intelligence')}
              >
                Video Intelligence
              </button>
              <button
                type="button"
                className={`pt-filter-pill ${selectedCategory === 'system_lab' ? 'active' : ''}`}
                onClick={() => setSelectedCategory('system_lab')}
              >
                System Lab
              </button>
              <button
                type="button"
                className={`pt-filter-pill ${selectedCategory === 'app_views' ? 'active' : ''}`}
                onClick={() => setSelectedCategory('app_views')}
              >
                App Views & Editors
              </button>
              <button
                type="button"
                className={`pt-filter-pill ${selectedCategory === 'modals' ? 'active' : ''}`}
                onClick={() => setSelectedCategory('modals')}
              >
                Modals & Overlays
              </button>
              <button
                type="button"
                className={`pt-filter-pill alert-pill ${selectedCategory === 'legacy' ? 'active' : ''}`}
                onClick={() => setSelectedCategory('legacy')}
              >
                Legacy routes
              </button>
            </div>
          </div>

          {/* Tree View */}
          <div className="pt-tree-root">
            {displayedTree.length === 0 ? (
              <div style={{ textAlign: 'center', padding: '48px', color: '#898b95' }}>
                No pages or routes matched your search criteria.
              </div>
            ) : (
              displayedTree.map((section) => {
                const isExpanded = expandedBranches.has(section.id) || !!searchQuery
                return (
                  <div key={section.id} className="pt-tree-branch">
                    <div className="pt-branch-header" onClick={() => toggleBranch(section.id)}>
                      <span className={`pt-toggle-caret ${isExpanded ? 'open' : ''}`}>▶</span>
                      <div className="pt-branch-icon">
                        <svg viewBox="0 0 24 24" width="16" height="16" stroke="currentColor" strokeWidth="2" fill="none">
                          <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>
                        </svg>
                      </div>
                      <span className="pt-branch-title">{section.name}</span>
                      <span className="pt-branch-count">
                        {section.children ? `${section.children.length} sub-items` : '1 item'}
                      </span>
                    </div>

                    {isExpanded && (
                      <div className="pt-branch-children">
                        {section.children
                          ? section.children.map((child) => renderNode(child, 0))
                          : renderNode(section, 0)}
                      </div>
                    )}
                  </div>
                )
              })
            )}
          </div>
        </>
      )}

      {activeViewMode === 'clusters' && (
        <div className="pt-clusters-container">
          <p style={{ margin: '0 0 8px 0', fontSize: '13px', color: '#646672' }}>
            These areas still need a closer look before consolidating them.
          </p>

          {REFACTOR_CLUSTERS.map((cluster) => (
            <div key={cluster.id} className="pt-cluster-card">
              <div className="pt-cluster-header">
                <h3 className="pt-cluster-title">
                  <span>{cluster.title}</span>
                </h3>
                <span className={`pt-cluster-severity pt-sev-${cluster.severity}`}>
                  {cluster.severity} priority
                </span>
              </div>
              <div className="pt-cluster-body">
                <p className="pt-cluster-problem">
                  <strong>Issue:</strong> {cluster.problem}
                </p>

                <div>
                  <span style={{ fontSize: '11px', fontWeight: 700, color: '#646672', textTransform: 'uppercase', letterSpacing: '0.04em' }}>
                    Active / Canonical Implementation:
                  </span>
                  <div style={{ marginTop: '4px' }}>
                    <div className="pt-file-pill highlight">
                      <span>✓ {cluster.primaryFile}</span>
                      <span style={{ fontSize: '10px', color: '#6c4df6' }}>[KEEP / ENHANCE]</span>
                    </div>
                  </div>
                </div>

                <div>
                  <span style={{ fontSize: '11px', fontWeight: 700, color: '#646672', textTransform: 'uppercase', letterSpacing: '0.04em' }}>
                    Redundant / Candidate for Cleanup:
                  </span>
                  <div className="pt-cluster-files" style={{ marginTop: '4px' }}>
                    {cluster.redundantFiles.map((f) => (
                      <div key={f} className="pt-file-pill redundant">
                        <span>✗ {f}</span>
                        <span style={{ fontSize: '10px', color: '#991b1b' }}>[CLEAN / MERGE]</span>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="pt-cluster-solution">
                  <strong>Recommended Refactoring Action:</strong>
                  <br />
                  {cluster.solution}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {activeViewMode === 'checklist' && (
        <div className="pt-checklist-box">
          <h3 className="pt-checklist-title">
            <span>Refactoring & Cleanup Progress Checklist</span>
            <span style={{ fontSize: '12px', fontWeight: 500, color: '#747681' }}>
              ({completedCount} of {currentTasks.length} completed)
            </span>
          </h3>
          <p style={{ margin: '0 0 16px 0', fontSize: '13px', color: '#646672' }}>
            Check off items as you clean up and refactor your codebase. Your progress is saved automatically in your browser.
          </p>

          <div className="pt-checklist-items">
            {REFACTOR_CLUSTERS.map((cluster) => (
              <div key={cluster.id} style={{ marginBottom: '16px' }}>
                <h4 style={{ margin: '0 0 8px 0', fontSize: '13px', fontWeight: 700, color: '#191a22' }}>
                  {cluster.title}
                </h4>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', paddingLeft: '8px' }}>
                  {cluster.checklistTasks.map((task) => {
                    const isChecked = completedTasks.has(task)
                    return (
                      <label key={task} className={`pt-checklist-item ${isChecked ? 'checked' : ''}`}>
                        <input
                          type="checkbox"
                          checked={isChecked}
                          onChange={() => toggleTask(task)}
                        />
                        <span>{task}</span>
                      </label>
                    )
                  })}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
