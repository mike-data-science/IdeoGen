// tests/templateWorkflows.test.mjs - Test Suite for IDEOGEN Template System & 5 Steps
import test from 'node:test';
import assert from 'node:assert/strict';

import {
  TEMPLATE_DEFINITIONS,
  getTemplate,
  listTemplates,
  registerTemplate,
  createInitialProjectState,
} from '../src/templates/templateRegistry.ts';

test('Template Registry - All 5 core template families exist and have valid metadata', () => {
  const expectedTemplates = [
    'stream-reframe',
    'podcast-cohost',
    'football-spotlight',
    'kinetic-viral',
    'character-story',
  ];

  for (const id of expectedTemplates) {
    const tmpl = getTemplate(id);
    assert.ok(tmpl, `Template ${id} must exist in registry`);
    assert.equal(tmpl.id, id);
    assert.ok(tmpl.title.length > 0, `Template ${id} has a title`);
    assert.ok(tmpl.category.length > 0, `Template ${id} has a category`);
    assert.ok(tmpl.previewVideoUrl.length > 0, `Template ${id} has preview video`);
    assert.ok(tmpl.requiredInputs.length > 0, `Template ${id} has required inputs`);
    assert.ok(tmpl.outputFormat.length > 0, `Template ${id} has output format`);
    assert.ok(tmpl.viralityBenchmark > 80, `Template ${id} has high virality benchmark`);
  }
});

test('Template Registry - Categories filter correctly', () => {
  const all = listTemplates('all');
  assert.equal(all.length, 5);

  const clipping = listTemplates('clipping');
  assert.ok(clipping.some((t) => t.id === 'stream-reframe'));
  assert.ok(clipping.some((t) => t.id === 'podcast-cohost'));

  const football = listTemplates('football');
  assert.equal(football.length, 1);
  assert.equal(football[0].id, 'football-spotlight');

  const kinetic = listTemplates('kinetic');
  assert.equal(kinetic.length, 1);
  assert.equal(kinetic[0].id, 'kinetic-viral');

  const story = listTemplates('story');
  assert.equal(story.length, 1);
  assert.equal(story[0].id, 'character-story');
});

test('Template Registry - Extensibility: Can register new templates dynamically', () => {
  const customTemplate = {
    id: 'ai-news-anchor',
    title: 'AI Virtual News Anchor',
    shortTitle: 'AI News',
    category: 'clipping',
    categoryLabel: 'Știri & AI',
    description: 'Prezentator virtual de știri cu teleprompter automat.',
    viralityBenchmark: 94,
    aspectRatio: '9:16 Vertical',
    previewVideoUrl: '/showcase-media/opus_clip_1.mp4',
    sourceSampleUrl: '/showcase-media/opus_clip_1.mp4',
    tags: ['News', 'Virtual Host'],
    requiredInputs: ['Text știre'],
    outputFormat: 'MP4 1080p',
    defaultSettings: {
      projectName: 'Proiect Știri AI',
    },
  };

  registerTemplate(customTemplate);
  const retrieved = getTemplate('ai-news-anchor');
  assert.ok(retrieved);
  assert.equal(retrieved.title, 'AI Virtual News Anchor');
});

test('5 Connected Steps - Project State Initialization and Navigation Survival', () => {
  // Test Football Spotlight state lifecycle
  const footballState = createInitialProjectState('football-spotlight');
  assert.equal(footballState.step, 1);
  assert.equal(footballState.templateId, 'football-spotlight');
  assert.equal(footballState.football.selectedPlayer, 'kane');
  assert.equal(footballState.football.spotlightIntensity, 85);
  assert.equal(footballState.candidateClips.length, 3);

  // Simulate Step 2: Choose Source
  footballState.step = 2;
  footballState.sourceMediaUrl = '/showcase-media/football_raw_16x9.mp4';
  footballState.sourceType = 'demo';
  assert.equal(footballState.step, 2);

  // Simulate Step 3: Setup - Modify settings
  footballState.step = 3;
  footballState.football.selectedPlayer = 'ronaldo';
  footballState.football.spotlightIntensity = 95;
  footballState.football.slowMotionImpact = true;
  assert.equal(footballState.step, 3);

  // Simulate Step 4: Review & Edit - Select second candidate clip
  footballState.step = 4;
  footballState.selectedClipIndex = 1;
  const activeClip = footballState.candidateClips[footballState.selectedClipIndex];
  assert.ok(activeClip);
  assert.equal(activeClip.viralityScore, 93);
  // Verify Step 3 settings survived to Step 4!
  assert.equal(footballState.football.selectedPlayer, 'ronaldo');
  assert.equal(footballState.football.spotlightIntensity, 95);

  // Simulate Step 5: Export
  footballState.step = 5;
  footballState.exportResolution = '1440p';
  assert.equal(footballState.step, 5);
  assert.equal(footballState.football.selectedPlayer, 'ronaldo');
  assert.equal(footballState.selectedClipIndex, 1);
});

test('5 Connected Steps - Stream Reframe Specific Options', () => {
  const streamState = createInitialProjectState('stream-reframe');
  assert.equal(streamState.streamReframe.facecamPlacement, 'top');
  assert.equal(streamState.streamReframe.gameplayCrop, 'center');
  assert.equal(streamState.streamReframe.splitRatio, 35);

  // Modify options
  streamState.streamReframe.facecamPlacement = 'pip-tr';
  streamState.streamReframe.splitRatio = 40;
  streamState.streamReframe.showKillfeed = true;

  assert.equal(streamState.streamReframe.facecamPlacement, 'pip-tr');
  assert.equal(streamState.streamReframe.splitRatio, 40);
  assert.equal(streamState.streamReframe.showKillfeed, true);
});

test('5 Connected Steps - Character Story Studio Script & Background State', () => {
  const storyState = createInitialProjectState('character-story');
  assert.equal(storyState.characterStory.selectedCharacter, 'peter');
  assert.equal(storyState.characterStory.gameplayBackground, 'subway');
  assert.ok(storyState.characterStory.scriptText.length > 0);

  // Switch character to rick and background to minecraft
  storyState.characterStory.selectedCharacter = 'rick';
  storyState.characterStory.gameplayBackground = 'minecraft';

  assert.equal(storyState.characterStory.selectedCharacter, 'rick');
  assert.equal(storyState.characterStory.gameplayBackground, 'minecraft');
});
