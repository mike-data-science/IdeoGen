import React, { useState } from 'react';
import type { TemplateDefinition, TemplateProjectState } from '../types';

interface Props {
  template: TemplateDefinition;
  state: TemplateProjectState;
  onUpdateState: (updates: Partial<TemplateProjectState>) => void;
  onBack: () => void;
  onBackToCatalog: () => void;
}

export const Step5Export: React.FC<Props> = ({ template, state, onBack, onBackToCatalog }) => {
  const [fileName, setFileName] = useState(() => state.projectName.toLowerCase().replace(/[^a-z0-9]+/g, '-') + '-example.mp4');
  const isGaming = template.id === 'stream-reframe';
  const selectedClip = state.candidateClips[state.selectedClipIndex] || state.candidateClips[0];
  const exampleUrl = selectedClip?.videoUrl || template.previewVideoUrl;

  return (
    <div className="step-export-wrapper">
      <div className="step-section-header">
        <h1 className="step-heading">{isGaming ? 'Your gaming source is ready' : 'Review the example clip'}</h1>
        <p className="step-subheading">
          {isGaming
            ? 'This template demo does not render a gaming split yet. Your selected recording stays available in the source step.'
            : 'This is existing example footage. Changing the controls in this demo does not render a new video.'}
        </p>
      </div>

      <div className="export-container-grid">
        <div className="export-settings-card">
          <h2 className="card-title">{isGaming ? 'Next step' : 'Example details'}</h2>
          <div className="export-specs-list">
            <div className="spec-row"><span className="spec-name">Format</span><span className="spec-value">{template.shortTitle}</span></div>
            <div className="spec-row"><span className="spec-name">Selected layout</span><span className="spec-value">{state.aspectRatio}</span></div>
            {isGaming && <div className="spec-row"><span className="spec-name">Source</span><span className="spec-value">{state.sourceFileName || 'No recording selected'}</span></div>}
          </div>
          {isGaming ? (
            <p className="export-hint-note">Add a gaming recording and use the production editor to create a finished split. This demo has no generated clip to download.</p>
          ) : (
            <>
              <div className="form-field">
                <label className="field-label" htmlFor="example-file-name">Download name</label>
                <input id="example-file-name" type="text" className="text-input" value={fileName} onChange={(event) => setFileName(event.target.value)} />
              </div>
              <a href={exampleUrl} download={fileName || 'example.mp4'} className="btn-download-primary">Download example video ↓</a>
              <p className="export-hint-note">The download is the source example shown here, not a new render.</p>
            </>
          )}
        </div>
        <div className="export-preview-card">
          <span className="card-label">{isGaming ? 'Reference thumbnail' : 'Example video'}</span>
          <div className="export-phone-frame">
            {isGaming
              ? <img src="/showcase-media/frames/gaming-source.webp" alt="Gaming video reference thumbnail" className="export-final-player" />
              : <video src={exampleUrl} poster={template.posterUrl} controls playsInline className="export-final-player" />}
          </div>
        </div>
      </div>
      <div className="step-navigation-bar">
        <button className="btn-secondary" onClick={onBack}>← Review</button>
        <button className="btn-secondary" onClick={onBackToCatalog}>Browse formats →</button>
      </div>
    </div>
  );
};
