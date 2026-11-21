import React, { useState } from 'react';
import type { TemplateDefinition, TemplateProjectState } from '../types';

interface Props {
  template: TemplateDefinition;
  state: TemplateProjectState;
  onUpdateState: (updates: Partial<TemplateProjectState>) => void;
  onNext: () => void;
  onBack: () => void;
}

const samples = [
  { id: 'podcast', title: 'Interview', kind: 'Podcast', url: '/showcase-media/opus_clip_1.mp4', poster: '/showcase-media/frames/interview.webp' },
  { id: 'football', title: 'Football match', kind: 'Sports', url: '/showcase-media/football_raw_16x9.mp4', poster: '/showcase-media/frames/football-source.webp' },
  { id: 'story', title: 'Story clip', kind: 'Story', url: '/showcase-media/story_sample_1.mp4', poster: '/showcase-media/frames/story.webp' },
];

export const Step2Source: React.FC<Props> = ({ template, state, onUpdateState, onNext, onBack }) => {
  const [dragOver, setDragOver] = useState(false);
  const isGaming = template.id === 'stream-reframe';
  const activeSample = samples.find((sample) => sample.url === state.sourceMediaUrl);

  const setFile = (file?: File) => {
    if (!file || !file.type.startsWith('video/')) return;
    onUpdateState({
      sourceType: 'upload',
      sourceMediaUrl: URL.createObjectURL(file),
      sourceFileName: file.name,
      localFileBlob: file,
    });
  };

  return (
    <div className="step-source-wrapper">
      <div className="step-section-header">
        <h1 className="step-heading">Choose your source</h1>
        <p className="step-subheading">
          {isGaming
            ? 'Upload a recording with gameplay and a facecam. You will position each region in the next step.'
            : 'Upload your own video, or explore the editor with an example clip.'}
        </p>
      </div>

      <div className="source-selection-grid">
        <div className="source-inputs-col">
          <div
            className={'dropzone-card' + (dragOver ? ' dragover' : '')}
            onDragOver={(event) => { event.preventDefault(); setDragOver(true); }}
            onDragLeave={() => setDragOver(false)}
            onDrop={(event) => { event.preventDefault(); setDragOver(false); setFile(event.dataTransfer.files[0]); }}
          >
            <input id="file-input-source" type="file" accept="video/mp4,video/quicktime,video/webm,video/x-matroska" onChange={(event) => setFile(event.target.files?.[0])} className="visually-hidden-input" />
            <label htmlFor="file-input-source" className="dropzone-label">
              <span className="drop-icon" aria-hidden="true">↑</span>
              <h2 className="drop-title">Add a video from your device</h2>
              <p className="drop-hint">Drag it here or browse your files</p>
              <span className="btn-secondary-pill">Browse files</span>
              <small className="drop-limits">MP4, MOV, WebM or MKV</small>
            </label>
          </div>

          {state.sourceType === 'upload' && state.sourceFileName && (
            <div className="uploaded-file-banner">
              <div className="file-info"><strong>{state.sourceFileName}</strong><span>Local video selected</span></div>
              <button className="btn-text-small" onClick={() => onUpdateState({ sourceType: 'demo', sourceMediaUrl: isGaming ? '' : template.sourceSampleUrl, sourceFileName: undefined, localFileBlob: null })}>Remove</button>
            </div>
          )}

          {!isGaming && (
            <details className="demo-sources-box">
              <summary className="box-title">Choose an example video</summary>
              <div className="demo-cards-list">
                {samples.map((sample) => (
                  <button key={sample.id} type="button" aria-pressed={state.sourceType === 'demo' && state.sourceMediaUrl === sample.url} className={'demo-source-item' + (state.sourceType === 'demo' && state.sourceMediaUrl === sample.url ? ' active' : '')} onClick={() => onUpdateState({ sourceType: 'demo', sourceMediaUrl: sample.url, sourceFileName: undefined, localFileBlob: null })}>
                    <img src={sample.poster} alt="" loading="lazy" />
                    <span className="demo-info"><strong>{sample.title}</strong><span className="demo-meta">{sample.kind} · Example video</span></span>
                    <span className="select-check">{state.sourceType === 'demo' && state.sourceMediaUrl === sample.url ? 'Selected' : 'Select'}</span>
                  </button>
                ))}
              </div>
            </details>
          )}

          {template.id === 'character-story' && (
            <div className="demo-sources-box">
              <h2 className="box-title">Story script</h2>
              <label className="field-label" htmlFor="character-story-script">Add the words for your story</label>
              <textarea id="character-story-script" className="story-textarea" rows={5} value={state.characterStory.scriptText} onChange={(event) => onUpdateState({ characterStory: { ...state.characterStory, scriptText: event.target.value } })} placeholder="Paste your script here" />
            </div>
          )}
        </div>

        <aside className="source-preview-col">
          <div className="preview-card-sticky">
            <span className="card-label">Source preview</span>
            <div className="source-video-container">
              {state.sourceType === 'upload' ? (
                <video key={state.sourceMediaUrl} src={state.sourceMediaUrl} controls playsInline className="source-preview-player" />
              ) : isGaming ? (
                <img src="/showcase-media/frames/gaming-source.webp" alt="Thumbnail from the gaming video reference" className="source-preview-player" />
              ) : (
                <video key={state.sourceMediaUrl} src={state.sourceMediaUrl} poster={activeSample?.poster || template.posterUrl} controls playsInline className="source-preview-player" />
              )}
            </div>
            <p className="source-preview-caption">
              {isGaming && state.sourceType !== 'upload'
                ? 'Reference thumbnail only. Add a gaming recording to work with its actual facecam and gameplay.'
                : state.sourceType === 'upload'
                  ? 'Your selected video is ready for the layout preview.'
                  : 'Example media for exploring the template. No new clip has been generated.'}
            </p>
          </div>
        </aside>
      </div>

      <div className="step-navigation-bar">
        <button className="btn-secondary" onClick={onBack}>← Overview</button>
        <button className="btn-primary" onClick={onNext}>Continue to setup →</button>
      </div>
    </div>
  );
};
