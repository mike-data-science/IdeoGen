import type { TemplateDefinition } from '../types'
import { TemplateMotionPreview } from '../TemplateMotionPreview'

interface Props {
  template: TemplateDefinition
  onNext: () => void
  onBackToCatalog: () => void
}

export function Step1Overview({ template, onNext, onBackToCatalog }: Props) {
  return (
    <div className="step-overview-wrapper gallery-overview">
      <div className="overview-hero-card">
        <div className="overview-video-column">
          <figure>
            <div className="overview-video-frame">
              <TemplateMotionPreview key={template.id} id={template.id} title={template.shortTitle} />
            </div>
            {template.id !== 'stream-reframe' && (
              <figcaption>
                <a className="template-overview-example-link" href={template.previewVideoUrl} target="_blank" rel="noreferrer">Open full example ↗</a>
              </figcaption>
            )}
          </figure>
        </div>
        <div className="overview-info-column">
          <p className="gallery-kicker">{template.categoryLabel}</p>
          <h1 className="overview-title">{template.shortTitle}</h1>
          <p className="overview-description">{template.description}</p>
          <div className="overview-format-line"><span>Output format</span><strong>{template.aspectRatio}</strong></div>
          <div className="overview-inputs-box">
            <h2 className="inputs-heading">What you need</h2>
            <ul className="inputs-list">
              {template.requiredInputs.map(input => (
                <li key={input} className="input-item"><span aria-hidden="true">✓</span><span>{input}</span></li>
              ))}
            </ul>
          </div>
          <div className="overview-actions-row">
            <button type="button" className="btn-primary-large" onClick={onNext}>Continue with this format</button>
            <button type="button" className="btn-secondary-link" onClick={onBackToCatalog}>Back to formats</button>
          </div>
        </div>
      </div>
    </div>
  )
}
