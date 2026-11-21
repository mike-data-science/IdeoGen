// src/templates/steps/Step4ReviewEdit.tsx
import React, { useState } from 'react';
import type { TemplateDefinition, TemplateProjectState } from '../types';
import { GamingLayoutNotice } from '../previews/GamingLayoutNotice';
import { PodcastPreview } from '../previews/PodcastPreview';
import { FootballSpotlightPreview } from '../previews/FootballSpotlightPreview';
import { KineticReelPreview } from '../previews/KineticReelPreview';
import { CharacterStoryPreview } from '../previews/CharacterStoryPreview';

interface Props {
  template: TemplateDefinition;
  state: TemplateProjectState;
  onUpdateState: (updates: Partial<TemplateProjectState>) => void;
  onNext: () => void;
  onBack: () => void;
}

export const Step4ReviewEdit: React.FC<Props> = ({
  template,
  state,
  onUpdateState,
  onNext,
  onBack,
}) => {
  const [showComparison, setShowComparison] = useState(false);
  const [showAiDetails, setShowAiDetails] = useState(false);
  const [mobileTab, setMobileTab] = useState<'clips' | 'preview' | 'tools'>('preview');

  const selectedClip = state.candidateClips[state.selectedClipIndex] || state.candidateClips[0];
  const activeVideoUrl = selectedClip?.videoUrl || template.previewVideoUrl;
  const displayedClips = template.id === 'stream-reframe' ? [] : state.candidateClips;

  return (
    <div className="step-review-wrapper">
      {/* Workspace Header with Safe Spacing */}
      <div className="review-top-bar">
        <div className="review-title-group">
          <h1 className="review-main-heading">Review the example</h1>
        </div>

        <div className="review-quick-actions">
          <button
            className="btn-secondary-sm"
            onClick={() => setShowComparison(!showComparison)}
          >
            {showComparison ? 'Hide source' : 'Compare source'}
          </button>
          <button className="btn-primary-sm" onClick={onNext}>
            Continue →
          </button>
        </div>
      </div>

      {/* Mobile Tab Selector (Narrow screens) */}
      <div className="mobile-workspace-tabs" role="tablist">
        <button
          className={`mobile-tab-btn ${mobileTab === 'clips' ? 'active' : ''}`}
          onClick={() => setMobileTab('clips')}
          role="tab"
          aria-selected={mobileTab === 'clips'}
        >
          Clips ({displayedClips.length})
        </button>
        <button
          className={`mobile-tab-btn ${mobileTab === 'preview' ? 'active' : ''}`}
          onClick={() => setMobileTab('preview')}
          role="tab"
          aria-selected={mobileTab === 'preview'}
        >
          📱 Previzualizare 9:16
        </button>
        <button
          className={`mobile-tab-btn ${mobileTab === 'tools' ? 'active' : ''}`}
          onClick={() => setMobileTab('tools')}
          role="tab"
          aria-selected={mobileTab === 'tools'}
        >
          ⚙ Instrumente
        </button>
      </div>

      {/* 3-Column OpusClip Workspace Hierarchy */}
      <div className="opus-workspace-grid">
        {/* Left Column: Candidate Clips List (OpusClip Hierarchy) */}
        <div className={`workspace-col clips-list-col ${mobileTab === 'clips' ? 'mobile-visible' : 'mobile-hidden'}`}>
          <div className="col-header-row">
            <h3 className="col-title">Example clips</h3>
            <span className="count-badge">{displayedClips.length} examples</span>
          </div>

          <div className="candidate-clips-scroll">
            {displayedClips.length === 0 && <p className="source-preview-caption">No gaming clips have been generated for this source yet.</p>}
            {displayedClips.map((clip, idx) => (
              <div
                key={clip.id}
                className={`candidate-clip-card ${state.selectedClipIndex === idx ? 'selected' : ''}`}
                onClick={() => onUpdateState({ selectedClipIndex: idx })}
              >
                <div className="clip-card-top">
                  <div className="virality-chip-mini" style={{ background: '#1C1C1C', borderColor: '#333333', color: '#EDEDED' }}>
                    <span>Segment #{idx + 1}</span>
                  </div>
                  <span className="clip-duration">⏱ {clip.duration}s</span>
                </div>

                <h4 className="clip-card-title">{clip.title}</h4>
                <p className="clip-hook-text">"{clip.hookText}"</p>

                <div className="clip-card-footer">
                  <span className="timestamp-range">
                    {clip.startTime.toFixed(1)}s - {clip.endTime.toFixed(1)}s
                  </span>
                  <span className="select-status">
                    {state.selectedClipIndex === idx ? '● Activ în Studio' : 'Alege'}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Center Column: Large 9:16 Output Preview with Safe Canvas Space */}
        <div className={`workspace-col main-preview-col ${mobileTab === 'preview' ? 'mobile-visible' : 'mobile-hidden'}`}>
          <div className="preview-canvas-wrapper">
            {template.id === 'stream-reframe' && (
              <GamingLayoutNotice state={state} />
            )}
            {template.id === 'podcast-cohost' && (
              <PodcastPreview
                videoUrl={activeVideoUrl}
                sourceUrl={template.sourceSampleUrl}
                settings={state.podcast}
                showComparison={showComparison}
                onToggleComparison={() => setShowComparison(!showComparison)}
                showDetails={showAiDetails}
              />
            )}
            {template.id === 'football-spotlight' && (
              <FootballSpotlightPreview
                videoUrl={activeVideoUrl}
                sourceUrl={template.sourceSampleUrl}
                settings={state.football}
                showComparison={showComparison}
                onToggleComparison={() => setShowComparison(!showComparison)}
                showDetails={showAiDetails}
              />
            )}
            {template.id === 'kinetic-viral' && (
              <KineticReelPreview
                videoUrl={activeVideoUrl}
                settings={state.kinetic}
                showDetails={showAiDetails}
              />
            )}
            {template.id === 'character-story' && (
              <CharacterStoryPreview
                videoUrl={activeVideoUrl}
                settings={state.characterStory}
                showDetails={showAiDetails}
              />
            )}
          </div>
        </div>

        {/* Right Column: Template-Specific Inspector Controls */}
        <div className={`workspace-col inspector-col ${mobileTab === 'tools' ? 'mobile-visible' : 'mobile-hidden'}`}>
          <div className="col-header-row">
            <h3 className="col-title">Instrumente & Ajustări</h3>
            <span className="template-type-tag">{template.shortTitle}</span>
          </div>

          <div className="inspector-controls-scroll">
            {/* Stream Reframe Specific Tools */}
            {template.id === 'stream-reframe' && (
              <div className="inspector-group">
                <label className="inspector-label">Poziție Cameră Streamer:</label>
                <div className="btn-group-column">
                  {[
                    { id: 'top', label: 'Sus (Standard Twitch)' },
                    { id: 'bottom', label: 'Jos (Focus Gameplay)' },
                    { id: 'pip-tr', label: 'Picture-in-Picture Dreapta' },
                    { id: 'split-50', label: 'Split 50% / 50%' },
                  ].map((p) => (
                    <button
                      key={p.id}
                      className={`btn-inspector-opt ${state.streamReframe.facecamPlacement === p.id ? 'active' : ''}`}
                      onClick={() =>
                        onUpdateState({
                          streamReframe: {
                            ...state.streamReframe,
                            facecamPlacement: p.id as any,
                          },
                        })
                      }
                    >
                      {p.label}
                    </button>
                  ))}
                </div>

                <label className="inspector-label" style={{ marginTop: '16px' }}>
                  Decupare Acțiune:
                </label>
                <div className="btn-group-column">
                  {[
                    { id: 'center', label: 'Centru Stabil' },
                    { id: 'crosshair', label: 'Țintă / Crosshair' },
                    { id: 'wide', label: 'Panoramare' },
                  ].map((c) => (
                    <button
                      key={c.id}
                      className={`btn-inspector-opt ${state.streamReframe.gameplayCrop === c.id ? 'active' : ''}`}
                      onClick={() =>
                        onUpdateState({
                          streamReframe: {
                            ...state.streamReframe,
                            gameplayCrop: c.id as any,
                          },
                        })
                      }
                    >
                      {c.label}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* Podcast Co-Host Specific Tools */}
            {template.id === 'podcast-cohost' && (
              <div className="inspector-group">
                <label className="inspector-label">Comutare Vorbitor:</label>
                <div className="btn-group-column">
                  {[
                    { id: 'auto', label: 'AI Auto-Zoom pe Vorbitor' },
                    { id: 'speaker1', label: 'Fixat: Invitat (Speaker 1)' },
                    { id: 'speaker2', label: 'Fixat: Gazdă (Speaker 2)' },
                    { id: 'split', label: 'Split Co-Host Amândoi' },
                  ].map((m) => (
                    <button
                      key={m.id}
                      className={`btn-inspector-opt ${state.podcast.speakerMode === m.id ? 'active' : ''}`}
                      onClick={() =>
                        onUpdateState({
                          podcast: {
                            ...state.podcast,
                            speakerMode: m.id as any,
                          },
                        })
                      }
                    >
                      {m.label}
                    </button>
                  ))}
                </div>

                <label className="inspector-label" style={{ marginTop: '16px' }}>
                  Culoare Text Activ:
                </label>
                <div className="color-palette-wrap">
                  {['#ffe600', '#00e599', '#ff3366', '#ffffff'].map((col) => (
                    <button
                      key={col}
                      className={`color-btn ${state.podcast.highlightColor === col ? 'selected' : ''}`}
                      style={{ backgroundColor: col }}
                      onClick={() =>
                        onUpdateState({
                          podcast: {
                            ...state.podcast,
                            highlightColor: col,
                          },
                        })
                      }
                    />
                  ))}
                </div>
              </div>
            )}

            {/* Football Spotlight Specific Tools */}
            {template.id === 'football-spotlight' && (
              <div className="inspector-group">
                <label className="inspector-label">Jucător Țintă Spotlight:</label>
                <div className="btn-group-column">
                  {[
                    { id: 'kane', label: 'Harry Kane (#9)' },
                    { id: 'ronaldo', label: 'Cristiano Ronaldo (#7)' },
                    { id: 'raphinha', label: 'Raphinha (#11)' },
                    { id: 'messi', label: 'Lionel Messi (#10)' },
                  ].map((j) => (
                    <button
                      key={j.id}
                      className={`btn-inspector-opt ${state.football.selectedPlayer === j.id ? 'active' : ''}`}
                      onClick={() =>
                        onUpdateState({
                          football: {
                            ...state.football,
                            selectedPlayer: j.id as any,
                          },
                        })
                      }
                    >
                      ⚽ {j.label}
                    </button>
                  ))}
                </div>

                <label className="inspector-label" style={{ marginTop: '16px' }}>
                  Intensitate Fascicul: {state.football.spotlightIntensity}%
                </label>
                <input
                  type="range"
                  min="0"
                  max="100"
                  value={state.football.spotlightIntensity}
                  onChange={(e) =>
                    onUpdateState({
                      football: {
                        ...state.football,
                        spotlightIntensity: parseInt(e.target.value, 10),
                      },
                    })
                  }
                  className="slider-input"
                />

                <div className="inspector-toggles" style={{ marginTop: '14px' }}>
                  <label className="checkbox-item">
                    <input
                      type="checkbox"
                      checked={state.football.showPulsingRing}
                      onChange={(e) =>
                        onUpdateState({
                          football: {
                            ...state.football,
                            showPulsingRing: e.target.checked,
                          },
                        })
                      }
                    />
                    <span>Inel Pulsant la Picioare</span>
                  </label>
                  <label className="checkbox-item">
                    <input
                      type="checkbox"
                      checked={state.football.slowMotionImpact}
                      onChange={(e) =>
                        onUpdateState({
                          football: {
                            ...state.football,
                            slowMotionImpact: e.target.checked,
                          },
                        })
                      }
                    />
                    <span>0.35x Slow-Mo la Șut</span>
                  </label>
                </div>
              </div>
            )}

            {/* Kinetic Reel Specific Tools */}
            {template.id === 'kinetic-viral' && (
              <div className="inspector-group">
                <label className="inspector-label">Editează Text Hook Intro:</label>
                <input
                  type="text"
                  className="text-input"
                  value={state.kinetic.hookText}
                  onChange={(e) =>
                    onUpdateState({
                      kinetic: {
                        ...state.kinetic,
                        hookText: e.target.value,
                      },
                    })
                  }
                />

                <label className="inspector-label" style={{ marginTop: '12px' }}>
                  Editează Text Climax:
                </label>
                <input
                  type="text"
                  className="text-input"
                  value={state.kinetic.bodyText}
                  onChange={(e) =>
                    onUpdateState({
                      kinetic: {
                        ...state.kinetic,
                        bodyText: e.target.value,
                      },
                    })
                  }
                />

                <label className="inspector-label" style={{ marginTop: '14px' }}>
                  Stil Animație Remotion:
                </label>
                <div className="btn-group-column">
                  {[
                    { id: 'hormozi-bounce', label: 'Hormozi Word-by-Word' },
                    { id: 'kinetic-pop', label: 'Pop & Scale' },
                    { id: 'smooth-fade', label: 'Smooth Fade' },
                    { id: 'neon-glow', label: 'Neon Glow' },
                  ].map((pr) => (
                    <button
                      key={pr.id}
                      className={`btn-inspector-opt ${state.kinetic.animationPreset === pr.id ? 'active' : ''}`}
                      onClick={() =>
                        onUpdateState({
                          kinetic: {
                            ...state.kinetic,
                            animationPreset: pr.id as any,
                          },
                        })
                      }
                    >
                      {pr.label}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* Character Story Studio Specific Tools */}
            {template.id === 'character-story' && (
              <div className="inspector-group">
                <label className="inspector-label">Personaj Animat:</label>
                <div className="btn-group-column">
                  {[
                    { id: 'peter', label: 'Peter Griffin' },
                    { id: 'rick', label: 'Rick Sanchez' },
                    { id: 'ai-host', label: 'IDEOGEN Host' },
                  ].map((ch) => (
                    <button
                      key={ch.id}
                      className={`btn-inspector-opt ${state.characterStory.selectedCharacter === ch.id ? 'active' : ''}`}
                      onClick={() =>
                        onUpdateState({
                          characterStory: {
                            ...state.characterStory,
                            selectedCharacter: ch.id as any,
                          },
                        })
                      }
                    >
                      🎭 {ch.label}
                    </button>
                  ))}
                </div>

                <label className="inspector-label" style={{ marginTop: '14px' }}>
                  Fundal Hipnotic:
                </label>
                <div className="btn-group-column">
                  {[
                    { id: 'subway', label: 'Subway Surfers' },
                    { id: 'minecraft', label: 'Minecraft Parkour' },
                    { id: 'gta', label: 'GTA V Mega Ramp' },
                  ].map((bg) => (
                    <button
                      key={bg.id}
                      className={`btn-inspector-opt ${state.characterStory.gameplayBackground === bg.id ? 'active' : ''}`}
                      onClick={() =>
                        onUpdateState({
                          characterStory: {
                            ...state.characterStory,
                            gameplayBackground: bg.id as any,
                          },
                        })
                      }
                    >
                      🎮 {bg.label}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* Collapsible Details Drawer (moved out of primary sight) */}
            <div className="collapsible-details-section">
              <button
                className="details-toggle-btn"
                onClick={() => setShowAiDetails(!showAiDetails)}
              >
                <span>{showAiDetails ? '▼ Ascunde Detalii Motor AI' : '▶ Afișează Scoruri & Detalii AI'}</span>
              </button>
              {showAiDetails && (
                <div className="details-content-box">
                  <div className="detail-row">
                    <span>Încredere Algoritm:</span>
                    <strong className="green">98.8%</strong>
                  </div>
                  <div className="detail-row">
                    <span>Latență Analiză:</span>
                    <strong>120ms (Browser Native)</strong>
                  </div>
                  <div className="detail-row">
                    <span>Stare Motor:</span>
                    <strong className="accent">Local Engine Ready</strong>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Navigation Footer */}
      <div className="step-navigation-bar" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <button className="btn-secondary" onClick={onBack}>
          ← Înapoi la Configurare
        </button>
        <span style={{ fontSize: '12px', color: '#8E8E93' }}>Clip gata pentru export</span>
      </div>
    </div>
  );
};
