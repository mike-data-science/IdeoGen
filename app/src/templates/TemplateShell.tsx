// src/templates/TemplateShell.tsx - Shared 5-Step Editor Shell for IDEOGEN Templates
import React, { useState, useEffect, useCallback } from 'react';
import type { StepNumber, TemplateId, TemplateProjectState } from './types';
import { getTemplate, createInitialProjectState } from './templateRegistry';
import { Step1Overview } from './steps/Step1Overview';
import { Step2Source } from './steps/Step2Source';
import { Step3Setup } from './steps/Step3Setup';
import { Step4ReviewEdit } from './steps/Step4ReviewEdit';
import { Step5Export } from './steps/Step5Export';
import '../styles/media-gallery.css';

interface Props {
  templateId: TemplateId;
  initialStep?: StepNumber;
  onNavigateToCatalog: () => void;
  onReturnToStudio: () => void;
}

export const TemplateShell: React.FC<Props> = ({
  templateId,
  initialStep = 1,
  onNavigateToCatalog,
  onReturnToStudio,
}) => {
  const template = getTemplate(templateId) || getTemplate('stream-reframe')!;
  
  // Keep the draft as the user moves between steps.
  const [projectState, setProjectState] = useState<TemplateProjectState>(() => {
    return createInitialProjectState(template.id);
  });

  const isGaming = template.id === 'stream-reframe';
  const [currentStep, setCurrentStep] = useState<StepNumber>(initialStep);

  useEffect(() => {
    const url = projectState.sourceMediaUrl
    return () => { if (url.startsWith('blob:')) URL.revokeObjectURL(url) }
  }, [projectState.sourceMediaUrl])

  // Sync step changes with URL hash
  const updateStep = useCallback((step: StepNumber) => {
    setCurrentStep(step);
    window.location.hash = `#template/${template.id}/${step}`;
    window.scrollTo({ top: 0 });
  }, [template.id]);

  // Handle browser back/forward buttons
  useEffect(() => {
    const handleHashChange = () => {
      const match = window.location.hash.match(/^#template\/([^/]+)\/([1-5])$/);
      if (match && match[1] === template.id) {
        const stepNum = parseInt(match[2], 10) as StepNumber;
        setCurrentStep(stepNum);
      }
    };

    window.addEventListener('hashchange', handleHashChange);
    return () => window.removeEventListener('hashchange', handleHashChange);
  }, [template.id]);

  const handleUpdateProjectState = (updates: Partial<TemplateProjectState>) => {
    setProjectState((prev) => ({
      ...prev,
      ...updates,
    }));
  };

  const stepsList: { num: StepNumber; label: string }[] = [
    { num: 1, label: 'Overview' },
    { num: 2, label: 'Source' },
    { num: 3, label: 'Setup' },
    { num: 4, label: 'Review' },
    { num: 5, label: 'Export' },
  ];

  return (
    <div className="template-shell-root media-gallery-theme">
      <header className="shell-top-navbar">
        <div className="shell-header-left">
          <button className="btn-brand-link" onClick={onNavigateToCatalog}>
            ideogen<span className="dot">.</span>
            <span className="shell-badge">{template.shortTitle}</span>
          </button>
        </div>

        <nav className="shell-stepper-nav" aria-label="Editing steps">
          {(isGaming ? stepsList.slice(0, 2) : stepsList).map((step) => (
            <button
              key={step.num}
              className={`stepper-item ${currentStep === step.num ? 'active' : ''}`}
              onClick={() => updateStep(step.num)}
              aria-current={currentStep === step.num ? 'step' : undefined}
            >
              <span className="step-circle">{step.num}</span>
              <span className="step-text-desktop">{step.label}</span>
            </button>
          ))}
        </nav>

        <div className="shell-mobile-step-pill" aria-current="step">
          <span className="step-circle">{currentStep}</span>
          <span>{stepsList[currentStep - 1].label}</span>
        </div>

        <div className="shell-header-right">
          <button className="btn-catalog-back" onClick={onNavigateToCatalog} title="Browse formats">
            Formats
          </button>
          <button className="btn-exit-studio" onClick={onReturnToStudio} title="Back to workspace">
            Exit
          </button>
        </div>
      </header>

      <main className="shell-main-canvas">
        {!isGaming && <p className="template-demo-notice">Template demo · Export downloads an existing example video.</p>}
        {currentStep === 1 && (
          <Step1Overview
            template={template}
            onNext={() => updateStep(2)}
            onBackToCatalog={onNavigateToCatalog}
          />
        )}

        {currentStep === 2 && (
          <Step2Source
            template={template}
            state={projectState}
            onUpdateState={handleUpdateProjectState}
            onNext={() => updateStep(3)}
            onBack={() => updateStep(1)}
          />
        )}

        {currentStep === 3 && (
          <Step3Setup
            template={template}
            state={projectState}
            onUpdateState={handleUpdateProjectState}
            onNext={() => updateStep(4)}
            onBack={() => updateStep(2)}
          />
        )}

        {currentStep === 4 && (
          <Step4ReviewEdit
            template={template}
            state={projectState}
            onUpdateState={handleUpdateProjectState}
            onNext={() => updateStep(5)}
            onBack={() => updateStep(3)}
          />
        )}

        {currentStep === 5 && (
          <Step5Export
            template={template}
            state={projectState}
            onUpdateState={handleUpdateProjectState}
            onBack={() => updateStep(4)}
            onBackToCatalog={onNavigateToCatalog}
          />
        )}
      </main>
    </div>
  );
};
export default TemplateShell;
