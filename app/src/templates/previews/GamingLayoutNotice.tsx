import React from 'react';
import type { TemplateProjectState } from '../types';

export const GamingLayoutNotice: React.FC<{ state: TemplateProjectState }> = ({ state }) => (
  <div className="gaming-layout-notice">
    {state.sourceType === 'upload' && state.sourceMediaUrl ? (
      <video src={state.sourceMediaUrl} controls playsInline aria-label="Uploaded gaming source" />
    ) : (
      <img src="/showcase-media/frames/gaming-source.webp" alt="Gaming video reference thumbnail" />
    )}
    <div>
      <span className="gallery-kicker">Source view</span>
      <strong>Gaming split preview needs a render</strong>
      <p>The uploaded recording is shown above. Facecam and gameplay crops are not generated in this template demo yet.</p>
    </div>
  </div>
);
