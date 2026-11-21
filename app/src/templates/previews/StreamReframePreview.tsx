// src/templates/previews/StreamReframePreview.tsx
import React, { useRef, useState } from 'react';
import type { StreamReframeSettings } from '../types';

interface Props {
  videoUrl: string;
  sourceUrl?: string;
  settings: StreamReframeSettings;
  showComparison?: boolean;
  onToggleComparison?: () => void;
  showDetails?: boolean;
}

export const StreamReframePreview: React.FC<Props> = ({
  videoUrl,
  sourceUrl = '/showcase-media/stream_raw_16x9.mp4',
  settings,
  showComparison = false,
  showDetails = false,
}) => {
  const [isPlaying, setIsPlaying] = useState(true);
  const [isMuted, setIsMuted] = useState(true);
  const videoRef = useRef<HTMLVideoElement>(null);

  const [currentTime, setCurrentTime] = useState(14.2);
  const [duration, setDuration] = useState(38.0);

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
      if (videoRef.current.duration) setDuration(videoRef.current.duration);
    }
  };

  const handleScrub = (e: React.MouseEvent<HTMLDivElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const pos = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
    if (videoRef.current && duration) {
      videoRef.current.currentTime = pos * duration;
      setCurrentTime(pos * duration);
    }
  };

  const formatTime = (sec: number) => {
    const m = Math.floor(sec / 60);
    const s = Math.floor(sec % 60);
    return `${m}:${s < 10 ? '0' : ''}${s}`;
  };

  return (
    <div className="preview-container">
      {/* Optional 16:9 Expandable Source Comparison */}
      {showComparison && (
        <div className="source-comparison-panel">
          <div className="comparison-header">
            <span className="comparison-title">Transmisie Originală 16:9 (Raw Source)</span>
            <span className="comparison-tag">AI Crop Bounds</span>
          </div>
          <div className="comparison-video-wrap">
            <video src={sourceUrl} autoPlay loop muted playsInline />
            {/* Visual Crop Boxes */}
            <div
              className={`crop-box facecam-crop ${settings.facecamPlacement === 'top' ? 'pos-top' : settings.facecamPlacement === 'bottom' ? 'pos-bottom' : 'pos-pip'}`}
            >
              <span className="crop-label">[A] Cameră Streamer (99.4%)</span>
            </div>
            <div className={`crop-box gameplay-crop crop-${settings.gameplayCrop}`}>
              <span className="crop-label">[B] Cadru Acțiune ({settings.gameplayCrop})</span>
            </div>
          </div>
        </div>
      )}

      {/* Main 9:16 Vertical Phone Viewport */}
      <div className="phone-mockup-wrapper">
        <div className="phone-device-frame">
          <div className="phone-dynamic-island">
            <span className="camera-lens"></span>
            <span className="sensor-dot"></span>
          </div>

          <div className="phone-screen-viewport">
            {/* Split layout simulation */}
            {settings.facecamPlacement === 'split-50' ? (
              <div className="split-screen-layout">
                <div className="split-half split-top">
                  <video src={videoUrl} autoPlay loop muted={isMuted} playsInline />
                  <div className="split-label">Facecam AI Top</div>
                </div>
                <div className="split-half split-bottom">
                  <video src={sourceUrl} autoPlay loop muted playsInline />
                  <div className="split-label">Gameplay Feed</div>
                </div>
              </div>
            ) : (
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
            )}

            {/* Overlays */}
            <div className="phone-overlay-layer">
              <div className="overlay-top-row">
                <div className="virality-badge" style={{ background: 'rgba(0,0,0,0.7)', border: '1px solid #333', color: '#EDEDED' }}>
                  <span style={{ fontSize: '11px', fontWeight: 600 }}>Dual AI Split</span>
                </div>
              </div>

              {settings.showKillfeed && (
                <div className="killfeed-pill">
                  <span className="kill-icon">🎯</span>
                  <span>TRIPLE KILL + ACE (1v4)</span>
                </div>
              )}

              {/* Subtitle bar */}
              <div className="captions-container">
                <div className="caption-bubble hormozi-style">
                  <span className="word active">INSANE</span> HEADSHOT COMBO!
                </div>
                {settings.showVuMeter && (
                  <div className="audio-vu-meter" aria-hidden="true">
                    <span className="vu-bar bar-1"></span>
                    <span className="vu-bar bar-2"></span>
                    <span className="vu-bar bar-3"></span>
                    <span className="vu-bar bar-4"></span>
                    <span className="vu-bar bar-5"></span>
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>

        {/* Dedicated Transport & Scrubbing Bar Directly Below 9:16 Video */}
        <div className="preview-transport-bar">
          <button
            type="button"
            className="transport-btn play-pause-btn"
            onClick={togglePlay}
            aria-label={isPlaying ? 'Pauză' : 'Redare'}
          >
            {isPlaying ? '⏸' : '▶'}
          </button>
          <span className="transport-time">{formatTime(currentTime)}</span>
          <div className="transport-scrubber-track" onClick={handleScrub}>
            <div className="scrubber-progress" style={{ width: `${(currentTime / (duration || 1)) * 100}%` }} />
          </div>
          <span className="transport-time">{formatTime(duration)}</span>
          <button
            type="button"
            className="transport-btn mute-btn"
            onClick={toggleMute}
            aria-label={isMuted ? 'Activează sunetul' : 'Dezactivează sunetul'}
          >
            {isMuted ? '🔇' : '🔊'}
          </button>
          <span className="transport-ratio-tag">9:16</span>
        </div>
      </div>

      {/* Optional Details Drawer */}
      {showDetails && (
        <div className="engine-details-card">
          <div className="details-header">Informații Detecție AI (Opțional)</div>
          <div className="details-grid">
            <div className="detail-item">
              <span className="detail-key">Cameră Streamer</span>
              <span className="detail-val accent">99.4% Încredere</span>
            </div>
            <div className="detail-item">
              <span className="detail-key">Poziție Cameră</span>
              <span className="detail-val">{settings.facecamPlacement.toUpperCase()}</span>
            </div>
            <div className="detail-item">
              <span className="detail-key">Decupare Gameplay</span>
              <span className="detail-val">{settings.gameplayCrop}</span>
            </div>
            <div className="detail-item">
              <span className="detail-key">Raport Split</span>
              <span className="detail-val">{settings.splitRatio}% / {100 - settings.splitRatio}%</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
