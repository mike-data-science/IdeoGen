// src/templates/types.ts - Type definitions for IDEOGEN Template System

export type TemplateCategory = 'all' | 'clipping' | 'football' | 'kinetic' | 'story';

export type TemplateId = 
  | 'stream-reframe'
  | 'podcast-cohost'
  | 'football-spotlight'
  | 'kinetic-viral'
  | 'character-story';

export type StepNumber = 1 | 2 | 3 | 4 | 5;

export interface CandidateClip {
  id: string;
  title: string;
  startTime: number;
  endTime: number;
  duration: number;
  viralityScore: number;
  hookGrade: string;
  hookText: string;
  thumbnailUrl?: string;
  videoUrl: string;
}

export interface StreamReframeSettings {
  facecamPlacement: 'top' | 'bottom' | 'pip-tr' | 'split-50';
  gameplayCrop: 'center' | 'crosshair' | 'wide';
  splitRatio: number; // 30 to 70
  showVuMeter: boolean;
  showKillfeed: boolean;
}

export interface PodcastSettings {
  speakerMode: 'auto' | 'speaker1' | 'speaker2' | 'split';
  captionStyle: 'hormozi' | 'clean' | 'boxed' | 'minimal';
  highlightColor: string;
  activeSpeakerPadding: number;
  trimSilenceThreshold: number;
}

export interface FootballSettings {
  selectedPlayer: 'kane' | 'ronaldo' | 'raphinha' | 'messi';
  trackingTarget: 'head' | 'body' | 'ball' | 'goal';
  spotlightIntensity: number; // 0 to 100
  showPulsingRing: boolean;
  showHeadLabel: boolean;
  slowMotionImpact: boolean; // 0.35x
}

export interface KineticSettings {
  hookText: string;
  bodyText: string;
  ctaText: string;
  animationPreset: 'hormozi-bounce' | 'kinetic-pop' | 'smooth-fade' | 'neon-glow';
  highlightWordColor: string;
  wpmSpeed: number;
  showProgressBar: boolean;
}

export interface CharacterStorySettings {
  selectedCharacter: 'peter' | 'rick' | 'ai-host';
  gameplayBackground: 'minecraft' | 'subway' | 'gta';
  scriptText: string;
  voiceStyle: 'energetic' | 'deep' | 'casual';
  captionPreset: 'yellow-pop' | 'comic-sans' | 'tiktok-bold';
  characterScale: number;
}

export interface TemplateProjectState {
  templateId: TemplateId;
  step: StepNumber;
  projectName: string;
  sourceType: 'demo' | 'upload';
  sourceMediaUrl: string;
  sourceFileName?: string;
  aspectRatio: '9:16' | '1:1' | '16:9';
  exportResolution: '1080p' | '1440p' | '2160p';
  exportFps: 30 | 60;
  
  // Specific settings bags
  streamReframe: StreamReframeSettings;
  podcast: PodcastSettings;
  football: FootballSettings;
  kinetic: KineticSettings;
  characterStory: CharacterStorySettings;

  // Selected candidate clip index
  selectedClipIndex: number;
  candidateClips: CandidateClip[];
  
  // Custom uploaded file
  localFileBlob?: Blob | null;
}

export interface TemplateDefinition {
  id: TemplateId;
  title: string;
  shortTitle: string;
  category: TemplateCategory;
  categoryLabel: string;
  description: string;
  viralityBenchmark: number;
  aspectRatio: string;
  featured?: boolean;
  previewVideoUrl: string;
  sourceSampleUrl: string;
  posterUrl?: string;
  tags: string[];
  requiredInputs: string[];
  outputFormat: string;
  defaultSettings: Partial<TemplateProjectState>;
}
