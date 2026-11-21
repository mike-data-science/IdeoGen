// src/templates/previews/FootballSpotlightPreview.tsx
import React, { useRef, useState } from 'react';
import type { FootballSettings } from '../types';

interface Props {
  videoUrl: string;
  sourceUrl?: string;
  settings: FootballSettings;
  showComparison?: boolean;
  onToggleComparison?: () => void;
  showDetails?: boolean;
}

export const FootballSpotlightPreview: React.FC<Props> = ({
  videoUrl,
  sourceUrl = '/showcase-media/football_raw_16x9.mp4',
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

  const playerNames: Record<string, { name: string; number: number; team: string }> = {
    kane: { name: 'H. KANE', number: 9, team: 'BAYERN' },
    ronaldo: { name: 'CRISTIANO', number: 7, team: 'AL NASSR' },
    raphinha: { name: 'RAPHINHA', number: 11, team: 'BARCELONA' },
    messi: { name: 'L. MESSI', number: 10, team: 'MIAMI' },
  };

  const currentAthlete = playerNames[settings.selectedPlayer] || playerNames.kane;

  return (
    <div className="preview-container">
      {showComparison && (
        <div className="source-comparison-panel">
          <div className="comparison-header">
            <span className="comparison-title">Transmisie TV Champions League 16:9</span>
            <span className="comparison-tag">Keyframe Tracking Original</span>
          </div>
          <div className="comparison-video-wrap">
            <video src={sourceUrl} autoPlay loop muted playsInline />
            <div className="football-tracking-hud">
              <span className="hud-badge">LIV 2 - 1 MCI 88:42</span>
              <div className="football-bounding-box">
                <span className="box-tag">TINTĂ: {currentAthlete.name}</span>
              </div>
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
              className="main-preview-video"
            />

            {/* Interactive Sports Overlay Elements */}
            <div className="phone-overlay-layer">
              <div className="overlay-top-row">
                <div className="virality-badge">
                  <span className="fire-icon">⚡</span>
                  <span className="score-num">96</span>
                  <span className="score-label">SportsEdit FX</span>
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

              {/* Head Label with Player Name & Number */}
              {settings.showHeadLabel && (
                <div className="player-head-label animate-float">
                  <span className="player-num-circle">{currentAthlete.number}</span>
                  <span className="player-name-text">{currentAthlete.name}</span>
                </div>
              )}

              {/* Full-Body Spotlight Beam (reacts to intensity slider) */}
              <div
                className="spotlight-beam-layer"
                style={{
                  opacity: settings.spotlightIntensity / 100,
                  background: `radial-gradient(ellipse 55% 85% at 50% 55%, rgba(69, 133, 255, ${0.45 * (settings.spotlightIntensity / 100)}) 0%, transparent 75%)`,
                }}
              ></div>

              {/* Pulsing Ring at Feet / Ball */}
              {settings.showPulsingRing && (
                <div className="pulsing-ring-wrapper">
                  <svg viewBox="0 0 100 60" className="pulsing-ring-svg">
                    <ellipse cx="50" cy="30" rx="42" ry="18" className="ring-ellipse pulse-anim" />
                    <ellipse cx="50" cy="30" rx="30" ry="12" className="ring-ellipse-inner" />
                  </svg>
                </div>
              )}

              {/* Impact Slow-Mo Pill */}
              {settings.slowMotionImpact && (
                <div className="slowmo-impact-pill">
                  <span className="slowmo-icon">⏱</span>
                  <span>0.35x IMPACT SLOW-MO</span>
                </div>
              )}

              {/* Climax Captions */}
              <div className="captions-container">
                <div className="caption-bubble sports-style">
                  <span className="word active">UNSTOPPABLE</span> HEADER 89'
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
          <div className="details-header">Detalii Motor SportsEdit</div>
          <div className="details-grid">
            <div className="detail-item">
              <span className="detail-key">Jucător Selectat</span>
              <span className="detail-val accent">{currentAthlete.name} (#{currentAthlete.number})</span>
            </div>
            <div className="detail-item">
              <span className="detail-key">Intensitate Spotlight</span>
              <span className="detail-val green">{settings.spotlightIntensity}%</span>
            </div>
            <div className="detail-item">
              <span className="detail-key">Mod Traiectorie</span>
              <span className="detail-val">{settings.trackingTarget.toUpperCase()}</span>
            </div>
            <div className="detail-item">
              <span className="detail-key">Sunet Stadion</span>
              <span className="detail-val amber">+28 dB Climax Roar</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
