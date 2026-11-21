// src/templates/previews/KineticReelPreview.tsx
import React, { useRef, useState } from 'react';
import type { KineticSettings } from '../types';

interface Props {
  videoUrl: string;
  sourceUrl?: string;
  settings: KineticSettings;
  showComparison?: boolean;
  onToggleComparison?: () => void;
  showDetails?: boolean;
}

export const KineticReelPreview: React.FC<Props> = ({
  videoUrl,
  settings,
  showDetails = false,
}) => {
  const [isPlaying, setIsPlaying] = useState(true);
  const [isMuted, setIsMuted] = useState(true);
  const [currentTime, setCurrentTime] = useState(4.2);
  const duration = 28.0;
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

  const handleTimeUpdate = () => {
    if (videoRef.current) {
      setCurrentTime(videoRef.current.currentTime);
    }
  };

  const handleSeek = (e: React.ChangeEvent<HTMLInputElement>) => {
    const time = parseFloat(e.target.value);
    setCurrentTime(time);
    if (videoRef.current) {
      videoRef.current.currentTime = time;
    }
  };

  // Determine which text phrase is active based on time
  const isHookActive = currentTime < 8.0;
  const isBodyActive = currentTime >= 8.0 && currentTime < 20.0;
  const isCtaActive = currentTime >= 20.0;

  return (
    <div className="preview-container">
      {/* Remotion-style Player Bar */}
      <div className="remotion-hud-bar">
        <div className="hud-title-wrap">
          <span className="remotion-logo">⚛ Remotion Preview</span>
          <span className="composition-id">Composition: 1080×1920 @ 60fps</span>
        </div>
        <div className="hud-time-readout">
          {currentTime.toFixed(2)}s / {duration.toFixed(2)}s · Cadru {Math.floor(currentTime * 60)} / {Math.floor(duration * 60)}
        </div>
      </div>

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
              onTimeUpdate={handleTimeUpdate}
              className="main-preview-video"
            />

            <div className="phone-overlay-layer">
              <div className="overlay-top-row">
                <div className="virality-badge">
                  <span className="fire-icon">🚀</span>
                  <span className="score-num">97</span>
                  <span className="score-label">Kinetic Score</span>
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

              {/* Remotion-style Kinetic Text Overlay */}
              <div className="kinetic-text-stage">
                {isHookActive && (
                  <div className={`kinetic-phrase preset-${settings.animationPreset}`}>
                    <span className="phrase-badge">HOOK INTRO</span>
                    <h2 className="kinetic-hook-title">
                      {settings.hookText.split(' ').map((word, i) => (
                        <span
                          key={i}
                          className="kinetic-word"
                          style={{
                            color: i % 2 === 0 ? settings.highlightWordColor : '#ffffff',
                            animationDelay: `${i * 0.12}s`,
                          }}
                        >
                          {word}{' '}
                        </span>
                      ))}
                    </h2>
                  </div>
                )}

                {isBodyActive && (
                  <div className={`kinetic-phrase preset-${settings.animationPreset}`}>
                    <span className="phrase-badge">CLIMAX SCENE</span>
                    <h3 className="kinetic-body-text">
                      {settings.bodyText.split(' ').map((word, i) => (
                        <span
                          key={i}
                          className="kinetic-word"
                          style={{
                            color: i === 1 ? settings.highlightWordColor : '#ffffff',
                            animationDelay: `${i * 0.1}s`,
                          }}
                        >
                          {word}{' '}
                        </span>
                      ))}
                    </h3>
                  </div>
                )}

                {isCtaActive && (
                  <div className={`kinetic-phrase preset-${settings.animationPreset}`}>
                    <span className="phrase-badge">CALL TO ACTION</span>
                    <div className="kinetic-cta-box" style={{ borderColor: settings.highlightWordColor }}>
                      {settings.ctaText}
                    </div>
                  </div>
                )}
              </div>

              {/* Progress bar on bottom */}
              {settings.showProgressBar && (
                <div className="video-progress-line">
                  <div
                    className="progress-fill"
                    style={{
                      width: `${(currentTime / duration) * 100}%`,
                      backgroundColor: settings.highlightWordColor,
                    }}
                  ></div>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Timecode Scrubber for Scrubbing */}
        <div className="timeline-scrubber-bar">
          <button className="scrub-play-btn" onClick={togglePlay}>
            {isPlaying ? '⏸' : '▶'}
          </button>
          <input
            type="range"
            min="0"
            max={duration}
            step="0.05"
            value={currentTime}
            onChange={handleSeek}
            className="remotion-scrubber"
            aria-label="Timp derulare"
          />
          <span className="scrub-time">{currentTime.toFixed(1)}s</span>
        </div>
      </div>

      {showDetails && (
        <div className="engine-details-card">
          <div className="details-header">Proprietăți Randare Remotion</div>
          <div className="details-grid">
            <div className="detail-item">
              <span className="detail-key">Preset Animație</span>
              <span className="detail-val accent">{settings.animationPreset}</span>
            </div>
            <div className="detail-item">
              <span className="detail-key">Ritm Citire (WPM)</span>
              <span className="detail-val green">{settings.wpmSpeed} WPM (Alert)</span>
            </div>
            <div className="detail-item">
              <span className="detail-key">Culoare Accent</span>
              <span className="detail-val" style={{ color: settings.highlightWordColor }}>
                ● {settings.highlightWordColor}
              </span>
            </div>
            <div className="detail-item">
              <span className="detail-key">Scene Active</span>
              <span className="detail-val">3 Scene (Hook, Corp, CTA)</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
