// src/templates/previews/CharacterStoryPreview.tsx
import React, { useRef, useState } from 'react';
import type { CharacterStorySettings } from '../types';

interface Props {
  videoUrl: string;
  sourceUrl?: string;
  settings: CharacterStorySettings;
  showComparison?: boolean;
  onToggleComparison?: () => void;
  showDetails?: boolean;
}

export const CharacterStoryPreview: React.FC<Props> = ({
  videoUrl,
  settings,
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
      <div className="phone-mockup-wrapper">
        <div className="phone-device-frame">
          <div className="phone-dynamic-island">
            <span className="camera-lens"></span>
            <span className="sensor-dot"></span>
          </div>

          <div className="phone-screen-viewport">
            {/* Layer 1: Background Gameplay Video */}
            <div className="story-gameplay-layer">
              <video
                ref={videoRef}
                src={videoUrl}
                autoPlay
                loop
                muted={isMuted}
                playsInline
                className="main-preview-video"
              />
              <div className="gameplay-tag-pill">
                🎮 {settings.gameplayBackground === 'subway' ? 'Subway Surfers HD' : settings.gameplayBackground === 'minecraft' ? 'Minecraft Parkour' : 'GTA V Mega Ramp'}
              </div>
            </div>

            {/* Layer 2: Character Cutout on Top Half */}
            <div className="story-character-layer">
              {settings.selectedCharacter === 'peter' && (
                <div className="character-avatar peter-griffin-anim">
                  <svg viewBox="0 0 160 160" className="character-svg">
                    {/* Stylized Peter Griffin Head */}
                    <circle cx="80" cy="75" r="50" fill="#fcd5b5" stroke="#222" strokeWidth="4" />
                    {/* Glasses */}
                    <circle cx="65" cy="70" r="14" fill="#fff" stroke="#222" strokeWidth="3" />
                    <circle cx="95" cy="70" r="14" fill="#fff" stroke="#222" strokeWidth="3" />
                    <line x1="79" y1="70" x2="81" y2="70" stroke="#222" strokeWidth="3" />
                    <circle cx="67" cy="70" r="4" fill="#222" />
                    <circle cx="97" cy="70" r="4" fill="#222" />
                    {/* Chin Balls (Peter's iconic chin) */}
                    <path d="M 70 115 Q 80 128 80 120 Q 80 128 90 115" fill="#fcd5b5" stroke="#222" strokeWidth="3" />
                    {/* Mouth Animated */}
                    <ellipse cx="80" cy="98" rx="12" ry="7" fill="#800" className="talking-mouth" />
                    {/* White Shirt Collar */}
                    <path d="M 45 130 L 115 130 L 125 160 L 35 160 Z" fill="#ffffff" stroke="#222" strokeWidth="3" />
                    <path d="M 70 130 L 80 145 L 90 130" fill="#222" />
                  </svg>
                  <div className="character-label-badge">Peter Griffin (Voce AI)</div>
                </div>
              )}

              {settings.selectedCharacter === 'rick' && (
                <div className="character-avatar rick-sanchez-anim">
                  <svg viewBox="0 0 160 160" className="character-svg">
                    {/* Rick Spiky Blue Hair */}
                    <polygon points="80,10 95,35 125,25 115,55 145,65 125,85 135,115 110,105 80,110 50,105 25,115 35,85 15,65 45,55 35,25 65,35" fill="#9fe2fa" stroke="#222" strokeWidth="3" />
                    {/* Face */}
                    <ellipse cx="80" cy="85" rx="35" ry="40" fill="#e8eae6" stroke="#222" strokeWidth="3" />
                    {/* Unibrow */}
                    <path d="M 52 65 Q 80 58 108 65" stroke="#9fe2fa" strokeWidth="5" fill="none" strokeLinecap="round" />
                    {/* Eyes */}
                    <circle cx="64" cy="78" r="10" fill="#fff" stroke="#222" strokeWidth="2.5" />
                    <circle cx="96" cy="78" r="10" fill="#fff" stroke="#222" strokeWidth="2.5" />
                    <circle cx="64" cy="78" r="3" fill="#222" />
                    <circle cx="96" cy="78" r="3" fill="#222" />
                    {/* Saliva Drool */}
                    <circle cx="86" cy="115" r="4" fill="#a4f48b" />
                    {/* Talking Mouth */}
                    <path d="M 68 108 Q 80 120 92 108" stroke="#222" strokeWidth="3" fill="#600" className="talking-mouth" />
                  </svg>
                  <div className="character-label-badge">Rick Sanchez (Mad Genius)</div>
                </div>
              )}

              {settings.selectedCharacter === 'ai-host' && (
                <div className="character-avatar ai-narrator-anim">
                  <svg viewBox="0 0 160 160" className="character-svg">
                    <circle cx="80" cy="80" r="45" fill="#4585ff" stroke="#fff" strokeWidth="3" />
                    <circle cx="80" cy="80" r="35" fill="#131313" />
                    {/* Robotic HUD eyes */}
                    <rect x="58" y="72" width="16" height="8" rx="3" fill="#00e599" />
                    <rect x="86" y="72" width="16" height="8" rx="3" fill="#00e599" />
                    {/* Waveform Mouth */}
                    <line x1="65" y1="96" x2="95" y2="96" stroke="#00e599" strokeWidth="3" className="waveform-line" />
                  </svg>
                  <div className="character-label-badge">IDEOGEN Narrator AI</div>
                </div>
              )}
            </div>

            {/* Layer 3: Overlay Captions & Controls */}
            <div className="phone-overlay-layer">
              <div className="overlay-top-row">
                <div className="virality-badge">
                  <span className="fire-icon">🔥</span>
                  <span className="score-num">95</span>
                  <span className="score-label">Story Virality</span>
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

              {/* Subtitle / Script Box */}
              <div className="captions-container">
                <div className="story-subtitle-box">
                  <span className="script-token active">HEI,</span>{' '}
                  <span className="script-token">SUNTEM</span>{' '}
                  <span className="script-token highlight" style={{ color: '#ffe600' }}>
                    {settings.selectedCharacter === 'peter' ? 'PETER' : settings.selectedCharacter === 'rick' ? 'RICK' : 'AI'}
                  </span>{' '}
                  <span className="script-token">ȘI</span>{' '}
                  <span className="script-token">AZI</span>{' AFLI TOTUL!'}
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {showDetails && (
        <div className="engine-details-card">
          <div className="details-header">Stratificare Poveste (Layers)</div>
          <div className="details-grid">
            <div className="detail-item">
              <span className="detail-key">Personaj Activ</span>
              <span className="detail-val accent">{settings.selectedCharacter.toUpperCase()}</span>
            </div>
            <div className="detail-item">
              <span className="detail-key">Fundal Gameplay</span>
              <span className="detail-val green">{settings.gameplayBackground}</span>
            </div>
            <div className="detail-item">
              <span className="detail-key">Stil Voce</span>
              <span className="detail-val">{settings.voiceStyle}</span>
            </div>
            <div className="detail-item">
              <span className="detail-key">Preset Subtitrări</span>
              <span className="detail-val amber">{settings.captionPreset}</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
