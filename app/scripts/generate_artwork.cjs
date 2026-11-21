const { chromium } = require('playwright');
const fs = require('fs');

function toBase64(filePath, mime = 'image/jpeg') {
  if (!fs.existsSync(filePath)) return '';
  const buf = fs.readFileSync(filePath);
  return `data:${mime};base64,${buf.toString('base64')}`;
}

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 640, height: 360 } });

  const footballBg = toBase64('/data/IDEOGEN/app/public/showcase-media/spotlight.jpg');
  const creatorFace = toBase64('/data/IDEOGEN/app/src/assets/demo/creator-frame.jpg');
  const podcastBg = toBase64('/data/IDEOGEN/app/src/assets/demo/podcast-landscape.jpg');
  const ronaldoPic = toBase64('/data/sportsedit/research/edit-preview/ronaldo-frames.jpg');

  // 1. Football Spotlight: Real broadcast with visible tracked-player ring and spotlight cone
  const footballHtml = `
  <!DOCTYPE html>
  <html>
  <head>
    <style>
      * { margin: 0; padding: 0; box-sizing: border-box; }
      body { width: 640px; height: 360px; overflow: hidden; background: #000; font-family: Inter, -apple-system, sans-serif; position: relative; }
      .bg { width: 100%; height: 100%; object-fit: cover; filter: brightness(0.85); }
      .spotlight-cone {
        position: absolute;
        top: 0;
        left: 455px;
        width: 135px;
        height: 360px;
        background: linear-gradient(180deg, rgba(255,255,255,0.6) 0%, rgba(255,255,255,0.18) 65%, transparent 100%);
        clip-path: polygon(46% 0%, 54% 0%, 100% 100%, 0% 100%);
        pointer-events: none;
      }
      .ring {
        position: absolute;
        top: 65px;
        left: 480px;
        width: 50px;
        height: 24px;
        border: 3px solid #facc15;
        border-radius: 50%;
        box-shadow: 0 0 16px #facc15, inset 0 0 8px #facc15;
        transform: rotate(-10deg);
      }
      .player-tag {
        position: absolute;
        top: 25px;
        left: 460px;
        background: #000000;
        border: 1px solid #facc15;
        color: #facc15;
        font-size: 11px;
        font-weight: 800;
        padding: 3px 8px;
        border-radius: 4px;
        letter-spacing: 0.5px;
      }
      .badge-overlay {
        position: absolute;
        bottom: 12px;
        left: 12px;
        background: rgba(0,0,0,0.85);
        backdrop-filter: blur(8px);
        border: 1px solid #242424;
        color: #EDEDED;
        font-size: 11px;
        font-weight: 600;
        padding: 5px 10px;
        border-radius: 6px;
        display: flex;
        align-items: center;
        gap: 6px;
      }
      .badge-overlay span.dot { width: 7px; height: 7px; border-radius: 50%; background: #22c55e; }
    </style>
  </head>
  <body>
    <img src="${footballBg}" class="bg" />
    <div class="spotlight-cone"></div>
    <div class="ring"></div>
    <div class="player-tag">● BELLINGHAM #5</div>
    <div class="badge-overlay"><span class="dot"></span> Football Spotlight · Tracked Player</div>
  </body>
  </html>
  `;
  await page.setContent(footballHtml);
  await page.screenshot({ path: '/data/IDEOGEN/app/public/showcase-media/art_football_spotlight.jpg' });

  // 2. Stream Reframe: Facecam top + gameplay bottom split
  const streamHtml = `
  <!DOCTYPE html>
  <html>
  <head>
    <style>
      * { margin: 0; padding: 0; box-sizing: border-box; }
      body { width: 640px; height: 360px; overflow: hidden; background: #000; font-family: Inter, -apple-system, sans-serif; display: flex; flex-direction: column; position: relative; }
      .facecam {
        height: 180px;
        width: 100%;
        position: relative;
        overflow: hidden;
        background: #111;
      }
      .facecam img { width: 100%; height: 100%; object-fit: cover; object-position: center 12%; filter: brightness(0.95); }
      .cam-tag {
        position: absolute;
        top: 10px;
        left: 12px;
        background: rgba(220, 38, 38, 0.9);
        color: #fff;
        font-size: 10px;
        font-weight: 800;
        padding: 2px 8px;
        border-radius: 4px;
        letter-spacing: 0.5px;
      }
      .split-bar {
        height: 3px;
        width: 100%;
        background: #FFFFFF;
        box-shadow: 0 0 8px rgba(255,255,255,0.6);
        z-index: 10;
      }
      .gameplay {
        flex: 1;
        width: 100%;
        background: linear-gradient(135deg, #09090b 0%, #1e1b4b 100%);
        position: relative;
        overflow: hidden;
        display: flex;
        align-items: center;
        justify-content: center;
      }
      .gameplay-grid {
        position: absolute;
        inset: 0;
        background-image: radial-gradient(rgba(255,255,255,0.07) 1px, transparent 1px);
        background-size: 20px 20px;
      }
      .crosshair {
        width: 32px;
        height: 32px;
        border: 2px solid rgba(34, 197, 94, 0.95);
        border-radius: 50%;
        position: absolute;
      }
      .crosshair::before { content: ""; position: absolute; top: 14px; left: -10px; right: -10px; height: 2px; background: rgba(34, 197, 94, 0.95); }
      .crosshair::after { content: ""; position: absolute; left: 14px; top: -10px; bottom: -10px; width: 2px; background: rgba(34, 197, 94, 0.95); }
      .killfeed {
        position: absolute;
        top: 10px;
        right: 12px;
        background: rgba(0,0,0,0.85);
        border: 1px solid #334155;
        border-radius: 4px;
        padding: 4px 10px;
        color: #f8fafc;
        font-size: 11px;
        font-weight: 800;
      }
      .badge-overlay {
        position: absolute;
        bottom: 12px;
        left: 12px;
        background: rgba(0,0,0,0.85);
        backdrop-filter: blur(8px);
        border: 1px solid #242424;
        color: #EDEDED;
        font-size: 11px;
        font-weight: 600;
        padding: 5px 10px;
        border-radius: 6px;
      }
    </style>
  </head>
  <body>
    <div class="facecam">
      <img src="${creatorFace}" />
      <div class="cam-tag">● FACECAM TRACKED</div>
    </div>
    <div class="split-bar"></div>
    <div class="gameplay">
      <div class="gameplay-grid"></div>
      <div class="crosshair"></div>
      <div class="killfeed">1v4 CLUTCH · GAMEPLAY CROP</div>
      <div class="badge-overlay">Stream Reframe · Dual Split (Facecam + Game)</div>
    </div>
  </body>
  </html>
  `;
  await page.setContent(streamHtml);
  await page.screenshot({ path: '/data/IDEOGEN/app/public/showcase-media/art_stream_reframe.jpg' });

  // 3. Character Story Studio: Cartoon Character over 3D Runner / Subway Background
  const storyHtml = `
  <!DOCTYPE html>
  <html>
  <head>
    <style>
      * { margin: 0; padding: 0; box-sizing: border-box; }
      body { width: 640px; height: 360px; overflow: hidden; background: #000; font-family: Inter, -apple-system, sans-serif; position: relative; }
      .runner-bg {
        width: 100%;
        height: 100%;
        background: linear-gradient(180deg, #18181b 0%, #27272a 45%, #09090b 100%);
        position: relative;
        overflow: hidden;
      }
      .rails {
        position: absolute;
        bottom: 0;
        left: 0;
        right: 0;
        height: 170px;
        background: linear-gradient(180deg, #3f3f46 0%, #18181b 100%);
        clip-path: polygon(32% 0%, 68% 0%, 100% 100%, 0% 100%);
        border-top: 3px solid #f59e0b;
      }
      .rail-line { position: absolute; top: 0; bottom: 0; width: 4px; background: #fbbf24; }
      .character-bubble {
        position: absolute;
        top: 22px;
        left: 36px;
        width: 120px;
        height: 120px;
        border-radius: 50%;
        background: #fef08a;
        border: 4px solid #ffffff;
        box-shadow: 0 12px 30px rgba(0,0,0,0.8);
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 64px;
      }
      .speech-bubble {
        position: absolute;
        top: 26px;
        left: 175px;
        right: 36px;
        background: rgba(13, 13, 13, 0.95);
        border: 1px solid #242424;
        border-radius: 12px;
        padding: 14px 18px;
        box-shadow: 0 8px 24px rgba(0,0,0,0.8);
      }
      .speech-bubble h4 { color: #facc15; font-size: 13px; font-weight: 800; margin-bottom: 4px; }
      .speech-bubble p { color: #EDEDED; font-size: 12px; line-height: 1.45; margin: 0; }
      .caption-bar {
        position: absolute;
        bottom: 40px;
        left: 0;
        right: 0;
        text-align: center;
        z-index: 10;
      }
      .caption-text {
        display: inline-block;
        background: #000;
        color: #facc15;
        font-size: 17px;
        font-weight: 900;
        padding: 6px 18px;
        border-radius: 8px;
        border: 2px solid #facc15;
        box-shadow: 0 4px 20px rgba(250, 204, 21, 0.4);
        text-transform: uppercase;
      }
      .badge-overlay {
        position: absolute;
        bottom: 12px;
        left: 12px;
        background: rgba(0,0,0,0.85);
        backdrop-filter: blur(8px);
        border: 1px solid #242424;
        color: #EDEDED;
        font-size: 11px;
        font-weight: 600;
        padding: 5px 10px;
        border-radius: 6px;
      }
    </style>
  </head>
  <body>
    <div class="runner-bg">
      <div class="rails">
        <div class="rail-line" style="left: 42%;"></div>
        <div class="rail-line" style="left: 58%;"></div>
      </div>
      <div class="character-bubble">🧑‍🎤</div>
      <div class="speech-bubble">
        <h4>Peter Griffin Story Studio</h4>
        <p>"Remember that time we accidentally hacked the international bank with a microwave?"</p>
      </div>
      <div class="caption-bar">
        <div class="caption-text">WAIT TILL YOU SEE PART 2 💀</div>
      </div>
    </div>
    <div class="badge-overlay">Character Stories · Narrative + Gameplay Split</div>
  </body>
  </html>
  `;
  await page.setContent(storyHtml);
  await page.screenshot({ path: '/data/IDEOGEN/app/public/showcase-media/art_character_story.jpg' });

  // 4. Kinetic Viral Reel: Bold animated typography
  const kineticHtml = `
  <!DOCTYPE html>
  <html>
  <head>
    <style>
      * { margin: 0; padding: 0; box-sizing: border-box; }
      body {
        width: 640px;
        height: 360px;
        overflow: hidden;
        background: #000000;
        font-family: Inter, -apple-system, sans-serif;
        display: flex;
        flex-direction: column;
        justify-content: center;
        align-items: center;
        position: relative;
      }
      .grid-lines {
        position: absolute;
        inset: 0;
        background-image: linear-gradient(rgba(255,255,255,0.05) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.05) 1px, transparent 1px);
        background-size: 32px 32px;
      }
      .kinetic-wrap {
        position: relative;
        z-index: 2;
        text-align: center;
        padding: 0 30px;
      }
      .k-tag {
        font-size: 12px;
        font-weight: 800;
        letter-spacing: 2px;
        color: #38bdf8;
        text-transform: uppercase;
        margin-bottom: 10px;
      }
      .k-head {
        font-size: 44px;
        font-weight: 900;
        line-height: 1.05;
        letter-spacing: -1.5px;
        color: #ffffff;
        text-transform: uppercase;
      }
      .k-head span.neon {
        color: #facc15;
        background: rgba(250, 204, 21, 0.15);
        padding: 0 10px;
        border-radius: 6px;
      }
      .k-wave {
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 5px;
        margin-top: 22px;
        height: 24px;
      }
      .bar { width: 5px; border-radius: 3px; background: #38bdf8; }
      .badge-overlay {
        position: absolute;
        bottom: 12px;
        left: 12px;
        background: rgba(0,0,0,0.85);
        backdrop-filter: blur(8px);
        border: 1px solid #242424;
        color: #EDEDED;
        font-size: 11px;
        font-weight: 600;
        padding: 5px 10px;
        border-radius: 6px;
      }
    </style>
  </head>
  <body>
    <div class="grid-lines"></div>
    <div class="kinetic-wrap">
      <div class="k-tag">⚡ REMOTION KINETIC ENGINE</div>
      <div class="k-head">HOW TO SCALE <span class="neon">10X FASTER</span></div>
      <div class="k-wave">
        <div class="bar" style="height: 10px;"></div>
        <div class="bar" style="height: 18px;"></div>
        <div class="bar" style="height: 26px; background: #facc15;"></div>
        <div class="bar" style="height: 14px;"></div>
        <div class="bar" style="height: 22px; background: #facc15;"></div>
        <div class="bar" style="height: 8px;"></div>
      </div>
    </div>
    <div class="badge-overlay">Kinetic Viral Reel · Animated Typography</div>
  </body>
  </html>
  `;
  await page.setContent(kineticHtml);
  await page.screenshot({ path: '/data/IDEOGEN/app/public/showcase-media/art_kinetic_reel.jpg' });

  // 5. Podcast Co-Host: Active speaker framing
  const podcastHtml = `
  <!DOCTYPE html>
  <html>
  <head>
    <style>
      * { margin: 0; padding: 0; box-sizing: border-box; }
      body { width: 640px; height: 360px; overflow: hidden; background: #000; font-family: Inter, -apple-system, sans-serif; position: relative; }
      .bg { width: 100%; height: 100%; object-fit: cover; filter: brightness(0.9); }
      .speaker-box {
        position: absolute;
        top: 24px;
        left: 200px;
        width: 250px;
        height: 270px;
        border: 2px solid #22c55e;
        border-radius: 10px;
        box-shadow: 0 0 20px rgba(34, 197, 94, 0.4);
      }
      .speaker-label {
        position: absolute;
        top: -12px;
        left: 14px;
        background: #22c55e;
        color: #000;
        font-size: 10px;
        font-weight: 800;
        padding: 2px 8px;
        border-radius: 4px;
        letter-spacing: 0.5px;
      }
      .badge-overlay {
        position: absolute;
        bottom: 12px;
        left: 12px;
        background: rgba(0,0,0,0.85);
        backdrop-filter: blur(8px);
        border: 1px solid #242424;
        color: #EDEDED;
        font-size: 11px;
        font-weight: 600;
        padding: 5px 10px;
        border-radius: 6px;
      }
    </style>
  </head>
  <body>
    <img src="${podcastBg}" class="bg" />
    <div class="speaker-box">
      <div class="speaker-label">ACTIVE SPEAKER · GUEST</div>
    </div>
    <div class="badge-overlay">Podcast Co-Host · Auto Speaker Switching</div>
  </body>
  </html>
  `;
  await page.setContent(podcastHtml);
  await page.screenshot({ path: '/data/IDEOGEN/app/public/showcase-media/art_podcast_cohost.jpg' });

  await browser.close();
  console.log("All representative 16:9 artwork regenerated!");
})();
