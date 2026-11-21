// src/templates/previews/PodcastPreview.tsx
import React, { useRef, useState } from 'react';
import type { PodcastSettings } from '../types';

interface Props {
  videoUrl: string;
  sourceUrl?: string;
  settings: PodcastSettings;
  showComparison?: boolean;
  onToggleComparison?: () => void;
  showDetails?: boolean;
}

export const PodcastPreview: React.FC<Props> = ({
  videoUrl,
  sourceUrl = '/showcase-media/opus_clip_1.mp4',
  settings,
  showComparison = false,
  onToggleComparison,
  showDetails = false,
}) => {
  const [isPlaying, setIsPlaying] = useState(true);
  const [isMuted, setIsMuted] = useState(true);
  const videoRef = useRef<HTMLVideoElement>(null);

  const togglePlay = () => {
    if (videoRef.current) {
      if (isPlaying) videoRef.current.pause();
      else videoRef.current.play();
      setIsPlaying(!isPlaying);
    }
  };

  const toggleMute = () => {
    if (videoRef.current) {
      videoRef.current.muted = !isMuted;
      setIsMuted(!isMuted);
    }
  };

  return (
    <div className="preview-container">
      {showComparison && (
        <div className="source-comparison-panel">
          <div className="comparison-header">
            <span className="comparison-title">Sursă Interviu Stereo (16:9 Widescreen)</span>
            <span className="comparison-tag">Spectru Vocal Diarization</span>
          </div>
          <div className="comparison-video-wrap">
            <video src={sourceUrl} autoPlay loop muted playsInline />
            <div className="active-speaker-box">
              <span className="speaker-indicator active">● Vorbitor 1 (Invitat · Activ 74%)</span>
            </div>
          </div>
        </div>
      )}

      <div className="phone-mockup-wrapper">
        <div className="phone-device-frame">
          <div className="phone-dynamic-island">
            <span className="camera-lens"></span>
            <span className="sensor-dot"></span>
          </div>

          <div className="phone-screen-viewport">
            <video
              ref={videoRef}
              src={videoUrl}
              autoPlay
              loop
              muted={isMuted}
              playsInline
              className={`main-preview-video ${settings.speakerMode === 'split' ? 'split-framing' : 'auto-zoom-framing'}`}
            />

            <div className="phone-overlay-layer">
              <div className="overlay-top-row">
                <div className="virality-badge">
                  <span className="fire-icon">🔥</span>
                  <span className="score-num">99</span>
                  <span className="score-label">Scor Detecție</span>
                </div>
                <div className="controls-group">
                  <button className="control-icon-btn" onClick={toggleMute}>
                    {isMuted ? '🔇' : '🔊'}
                  </button>
                  <button className="control-icon-btn" onClick={togglePlay}>
                    {isPlaying ? '⏸' : '▶'}
                  </button>
                </div>
              </div>

              {/* Active Speaker Tag */}
              <div className="speaker-active-tag">
                <span className="speaker-pulse-dot"></span>
                <span>
                  {settings.speakerMode === 'auto'
                    ? 'AI Auto-Zoom: Invitat (Speaker 1)'
                    : settings.speakerMode === 'speaker1'
                    ? 'Fixat: Invitat'
                    : settings.speakerMode === 'speaker2'
                    ? 'Fixat: Gazdă'
                    : 'Split Dublu Co-Host'}
                </span>
              </div>

              {/* Dynamic Captions */}
              <div className="captions-container">
                <div className={`caption-bubble style-${settings.captionStyle}`}>
                  THE <span style={{ color: settings.highlightColor }}>HARDEST</span> PART IS CONSISTENCY
                </div>
              </div>
            </div>
          </div>
        </div>

        {onToggleComparison && (
          <button className="compare-toggle-btn" onClick={onToggleComparison}>
            {showComparison ? 'Ascunde Originalul 16:9' : '◫ Compară cu Originalul 16:9'}
          </button>
        )}
      </div>

      {showDetails && (
        <div className="engine-details-card">
          <div className="details-header">Statistici Diarizare Voce</div>
          <div className="details-grid">
            <div className="detail-item">
              <span className="detail-key">Pauze Silențioase</span>
              <span className="detail-val green">-{settings.trimSilenceThreshold}s Eliminate</span>
            </div>
            <div className="detail-item">
              <span className="detail-key">Comutare Vorbitor</span>
              <span className="detail-val accent">{settings.speakerMode}</span>
            </div>
            <div className="detail-item">
              <span className="detail-key">Hook Reținere</span>
              <span className="detail-val amber">Primele 2.1 secunde</span>
            </div>
            <div className="detail-item">
              <span className="detail-key">Stil Subtitrare</span>
              <span className="detail-val">{settings.captionStyle}</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
