// src/templates/steps/Step3Setup.tsx
import React from 'react';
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

export const Step3Setup: React.FC<Props> = ({
  template,
  state,
  onUpdateState,
  onNext,
  onBack,
}) => {
  return (
    <div className="step-setup-wrapper">
      <div className="step-section-header">
        <h1 className="step-heading">Set up your layout</h1>
        <p className="step-subheading">
          Choose the framing and editing controls for this format.
        </p>
      </div>

      <div className="setup-workspace-grid">
        {/* Left: Interactive Controls */}
        <div className="setup-controls-panel">
          {/* Universal Format Section */}
          <div className="control-group-card">
            <h3 className="group-title">Output format</h3>
            <div className="aspect-ratio-buttons">
              {(['9:16', '1:1', '16:9'] as const).map((r) => (
                <button
                  key={r}
                  aria-pressed={state.aspectRatio === r}
                  className={`btn-ratio ${state.aspectRatio === r ? 'active' : ''}`}
                  onClick={() => onUpdateState({ aspectRatio: r })}
                >
                  <span>{r === '9:16' ? '9:16 · Shorts' : r === '1:1' ? '1:1 · Square' : '16:9 · Landscape'}</span>
                </button>
              ))}
            </div>

            <div className="resolution-selector-row">
              <label className="field-label" htmlFor="template-export-resolution">Export resolution</label>
              <select
                id="template-export-resolution"
                className="select-field"
                value={state.exportResolution}
                onChange={(e) => onUpdateState({ exportResolution: e.target.value as any })}
              >
                <option value="1080p">Full HD · 1080p</option>
                <option value="1440p">2K · 1440p</option>
                <option value="2160p">4K UHD · 2160p</option>
              </select>
            </div>
          </div>

          {/* TEMPLATE-SPECIFIC CONTROLS */}

          {/* 1. Stream Reframe */}
          {template.id === 'stream-reframe' && (
            <div className="control-group-card">
              <h3 className="group-title">Gaming split layout</h3>

              <div className="form-field">
                <label className="field-label">Facecam position</label>
                <div className="options-grid-2x2">
                  {[
                    { id: 'top', label: 'Top' },
                    { id: 'bottom', label: 'Bottom' },
                    { id: 'pip-tr', label: 'Picture in picture · right' },
                    { id: 'split-50', label: 'Even split · 50 / 50' },
                  ].map((opt) => (
                    <button
                      key={opt.id}
                      className={`btn-option-choice ${state.streamReframe.facecamPlacement === opt.id ? 'active' : ''}`}
                      onClick={() =>
                        onUpdateState({
                          streamReframe: {
                            ...state.streamReframe,
                            facecamPlacement: opt.id as any,
                          },
                        })
                      }
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="form-field">
                <label className="field-label">Gameplay crop</label>
                <div className="options-row">
                  {[
                    { id: 'center', label: 'Centered' },
                    { id: 'crosshair', label: 'Follow target / cursor' },
                    { id: 'wide', label: 'Wide crop' },
                  ].map((opt) => (
                    <button
                      key={opt.id}
                      className={`btn-option-choice ${state.streamReframe.gameplayCrop === opt.id ? 'active' : ''}`}
                      onClick={() =>
                        onUpdateState({
                          streamReframe: {
                            ...state.streamReframe,
                            gameplayCrop: opt.id as any,
                          },
                        })
                      }
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="form-field">
                <label className="field-label">
                  Split ratio: {state.streamReframe.splitRatio}% facecam / {100 - state.streamReframe.splitRatio}% gameplay
                </label>
                <input
                  type="range"
                  min="25"
                  max="60"
                  value={state.streamReframe.splitRatio}
                  onChange={(e) =>
                    onUpdateState({
                      streamReframe: {
                        ...state.streamReframe,
                        splitRatio: parseInt(e.target.value, 10),
                      },
                    })
                  }
                  className="slider-input"
                />
              </div>

              <div className="toggles-row">
                <label className="checkbox-label">
                  <input
                    type="checkbox"
                    checked={state.streamReframe.showVuMeter}
                    onChange={(e) =>
                      onUpdateState({
                        streamReframe: {
                          ...state.streamReframe,
                          showVuMeter: e.target.checked,
                        },
                      })
                    }
                  />
                  <span>Show audio meter</span>
                </label>
                <label className="checkbox-label">
                  <input
                    type="checkbox"
                    checked={state.streamReframe.showKillfeed}
                    onChange={(e) =>
                      onUpdateState({
                        streamReframe: {
                          ...state.streamReframe,
                          showKillfeed: e.target.checked,
                        },
                      })
                    }
                  />
                  <span>Show highlight badge</span>
                </label>
              </div>
            </div>
          )}

          {/* 2. Podcast Co-Host */}
          {template.id === 'podcast-cohost' && (
            <div className="control-group-card">
              <h3 className="group-title">Interview framing</h3>

              <div className="form-field">
                <label className="field-label">Active speaker</label>
                <div className="options-grid-2x2">
                  {[
                    { id: 'auto', label: 'Automatic speaker framing' },
                    { id: 'speaker1', label: 'Guest only' },
                    { id: 'speaker2', label: 'Host only' },
                    { id: 'split', label: 'Vertical co-host split' },
                  ].map((opt) => (
                    <button
                      key={opt.id}
                      className={`btn-option-choice ${state.podcast.speakerMode === opt.id ? 'active' : ''}`}
                      onClick={() =>
                        onUpdateState({
                          podcast: {
                            ...state.podcast,
                            speakerMode: opt.id as any,
                          },
                        })
                      }
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="form-field">
                <label className="field-label">Caption highlight color</label>
                <div className="color-picker-row">
                  {['#ffe600', '#00e599', '#ff3366'].map((c) => (
                    <button
                      key={c}
                      className={`color-circle ${state.podcast.highlightColor === c ? 'active' : ''}`}
                      style={{ backgroundColor: c }}
                      onClick={() =>
                        onUpdateState({
                          podcast: {
                            ...state.podcast,
                            highlightColor: c,
                          },
                        })
                      }
                    />
                  ))}
                </div>
              </div>

              <div className="form-field">
                <label className="field-label">Silence trim threshold ({state.podcast.trimSilenceThreshold}s):</label>
                <input
                  type="range"
                  min="0.2"
                  max="1.5"
                  step="0.1"
                  value={state.podcast.trimSilenceThreshold}
                  onChange={(e) =>
                    onUpdateState({
                      podcast: {
                        ...state.podcast,
                        trimSilenceThreshold: parseFloat(e.target.value),
                      },
                    })
                  }
                  className="slider-input"
                />
              </div>
            </div>
          )}

          {/* 3. Football Spotlight */}
          {template.id === 'football-spotlight' && (
            <div className="control-group-card">
              <h3 className="group-title">Football tracking</h3>

              <div className="form-field">
                <label className="field-label">Featured player</label>
                <div className="options-grid-2x2">
                  {[
                    { id: 'kane', label: 'Harry Kane (#9 Striker)' },
                    { id: 'ronaldo', label: 'Cristiano Ronaldo (#7 Forward)' },
                    { id: 'raphinha', label: 'Raphinha (#11 Winger)' },
                    { id: 'messi', label: 'Lionel Messi (#10 Playmaker)' },
                  ].map((p) => (
                    <button
                      key={p.id}
                      className={`btn-option-choice ${state.football.selectedPlayer === p.id ? 'active' : ''}`}
                      onClick={() =>
                        onUpdateState({
                          football: {
                            ...state.football,
                            selectedPlayer: p.id as any,
                          },
                        })
                      }
                    >
                      ⚽ {p.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="form-field">
                <label className="field-label">
                  Spotlight intensity: {state.football.spotlightIntensity}%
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
              </div>

              <div className="toggles-row">
                <label className="checkbox-label">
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
                  <span>Show pulsing ring</span>
                </label>
                <label className="checkbox-label">
                  <input
                    type="checkbox"
                    checked={state.football.showHeadLabel}
                    onChange={(e) =>
                      onUpdateState({
                        football: {
                          ...state.football,
                          showHeadLabel: e.target.checked,
                        },
                      })
                    }
                  />
                  <span>Show player label</span>
                </label>
                <label className="checkbox-label">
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
                  <span>Slow motion at impact</span>
                </label>
              </div>
            </div>
          )}

          {/* 4. Kinetic Viral Reel */}
          {template.id === 'kinetic-viral' && (
            <div className="control-group-card">
              <h3 className="group-title">Kinetic captions</h3>

              <div className="form-field">
                <label className="field-label">Opening line</label>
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
              </div>

              <div className="form-field">
                <label className="field-label">Payoff line</label>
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
              </div>

              <div className="form-field">
                <label className="field-label">Animation preset</label>
                <div className="options-grid-2x2">
                  {[
                    { id: 'hormozi-bounce', label: 'Hormozi Word-by-Word' },
                    { id: 'kinetic-pop', label: 'Pop & Scale Dynamic' },
                    { id: 'smooth-fade', label: 'Smooth Push-In Fade' },
                    { id: 'neon-glow', label: 'Surge Neon Glow' },
                  ].map((opt) => (
                    <button
                      key={opt.id}
                      className={`btn-option-choice ${state.kinetic.animationPreset === opt.id ? 'active' : ''}`}
                      onClick={() =>
                        onUpdateState({
                          kinetic: {
                            ...state.kinetic,
                            animationPreset: opt.id as any,
                          },
                        })
                      }
                    >
                      {opt.label}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* 5. Character Story Studio */}
          {template.id === 'character-story' && (
            <div className="control-group-card">
              <h3 className="group-title">Character and voice</h3>

              <div className="form-field">
                <label className="field-label">Character</label>
                <div className="character-cards-picker">
                  {[
                    { id: 'peter', name: 'Peter Griffin', desc: 'Animated character' },
                    { id: 'rick', name: 'Rick Sanchez', desc: 'Sci-fi character' },
                    { id: 'ai-host', name: 'IDEOGEN Host', desc: 'Original IDEOGEN host' },
                  ].map((char) => (
                    <div
                      key={char.id}
                      className={`char-pick-card ${state.characterStory.selectedCharacter === char.id ? 'active' : ''}`}
                      onClick={() =>
                        onUpdateState({
                          characterStory: {
                            ...state.characterStory,
                            selectedCharacter: char.id as any,
                          },
                        })
                      }
                    >
                      <strong>{char.name}</strong>
                      <p>{char.desc}</p>
                    </div>
                  ))}
                </div>
              </div>

              <div className="form-field">
                <label className="field-label">Voice style</label>
                <div className="options-row">
                  {['energetic', 'deep', 'casual'].map((s) => (
                    <button
                      key={s}
                      className={`btn-option-choice ${state.characterStory.voiceStyle === s ? 'active' : ''}`}
                      onClick={() =>
                        onUpdateState({
                          characterStory: {
                            ...state.characterStory,
                            voiceStyle: s as any,
                          },
                        })
                      }
                    >
                      {s.toUpperCase()}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Right: Live Interactive Preview */}
        <div className="setup-preview-panel">
          <div className="preview-sticky-wrap">
            <span className="live-pill">{template.id === 'stream-reframe' ? 'Source view' : 'Example preview'}</span>
            {template.id === 'stream-reframe' && (
              <GamingLayoutNotice state={state} />
            )}
            {template.id === 'podcast-cohost' && (
              <PodcastPreview
                videoUrl={template.previewVideoUrl}
                settings={state.podcast}
              />
            )}
            {template.id === 'football-spotlight' && (
              <FootballSpotlightPreview
                videoUrl={template.previewVideoUrl}
                settings={state.football}
              />
            )}
            {template.id === 'kinetic-viral' && (
              <KineticReelPreview
                videoUrl={template.previewVideoUrl}
                settings={state.kinetic}
              />
            )}
            {template.id === 'character-story' && (
              <CharacterStoryPreview
                videoUrl={template.previewVideoUrl}
                settings={state.characterStory}
              />
            )}
          </div>
        </div>
      </div>

      {/* Navigation Footer */}
      <div className="step-navigation-bar">
        <button className="btn-secondary" onClick={onBack}>
          ← Source
        </button>
        <button className="btn-primary" onClick={onNext}>
          Continue to review →
        </button>
      </div>
    </div>
  );
};
