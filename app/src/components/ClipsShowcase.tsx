import { useState } from 'react'

interface ShowcaseVideo {
  id: string
  title: string
  subtitle: string
  duration: string
  filename: string
  mediaUrl: string
  fullPath: string
  category: 'delivered' | 'reference'
  tags: string[]
  description: string
  highlight?: string
}

const SHOWCASE_VIDEOS: ShowcaseVideo[] = [
  {
    id: 'lacy-retention',
    title: 'Lacy – Best Chef in the World',
    subtitle: 'Dialogic Reactions · Riser + Punch Hit · White Inter · Apple Emoji',
    duration: '22.0s',
    filename: 'lacy_best_chef_retention.mp4',
    mediaUrl: '/media/ideagen/lacy_best_chef_retention.mp4',
    fullPath: '/data/ideagen/lacy_best_chef_retention.mp4',
    category: 'delivered',
    highlight: 'Master 1:1 Edit',
    tags: ['Declaration Riser + Hit', 'Shock Reaction "You What?"', 'Humor Coda "Concerning"', 'Apple Emoji 👨‍🍳', '22.0s'],
    description: 'Master cut with synchronized hook declaration riser & impact hit at "chef", dialogue reaction turn ("You do what?"), and emotional closing punchline ("That\'s slightly concerning" -> "Yeah").'
  },
  {
    id: 'canes-01-heavy',
    title: "Cane's #1: Wait, How Heavy? (3,156 lbs)",
    subtitle: "Raising Cane's Campaign · Guinness World Record Jack-O'-Lantern",
    duration: '14.8s',
    filename: 'canes_pumpkin_01_wait_how_heavy_3156lbs.mp4',
    mediaUrl: '/media/ideagen/canes_pumpkin_01_wait_how_heavy_3156lbs.mp4',
    fullPath: '/data/ideagen/canes_pumpkin_01_wait_how_heavy_3156lbs.mp4',
    category: 'delivered',
    highlight: '3,156 lbs World Record',
    tags: ['Owner & Founder Todd Graves', '3,156 lbs', 'Guinness World Record', '#caniacambassador', '#ad'],
    description: "Wild news hook leading with Todd Graves and the 3,156-pound world record heaviest jack-o'-lantern. Never calls Todd CEO; strictly follows all Cane's rules."
  },
  {
    id: 'canes-02-history',
    title: "Cane's #2: Todd Made Halloween History",
    subtitle: "Hero Story · Todd Carving Footage & Official Certificate",
    duration: '20.2s',
    filename: 'canes_pumpkin_02_todd_made_halloween_history.mp4',
    mediaUrl: '/media/ideagen/canes_pumpkin_02_todd_made_halloween_history.mp4',
    fullPath: '/data/ideagen/canes_pumpkin_02_todd_made_halloween_history.mp4',
    category: 'delivered',
    highlight: 'Todd Helped Carve',
    tags: ['Hero Angle', 'Todd Graves', 'Guinness Certificate', 'Salem Common', 'Organic Creator Style'],
    description: "Highlights Owner & Founder Todd Graves helping carve the record-setting pumpkin, transitioning into the nighttime Salem Common spectacle and the official Guinness certificate."
  },
  {
    id: 'canes-03-salem',
    title: "Cane's #3: Salem Has A New World Record",
    subtitle: "Salem + Halloween Angle · Nighttime Glow & Chicken Fingers",
    duration: '16.0s',
    filename: 'canes_pumpkin_03_salem_new_world_record.mp4',
    mediaUrl: '/media/ideagen/canes_pumpkin_03_salem_new_world_record.mp4',
    fullPath: '/data/ideagen/canes_pumpkin_03_salem_new_world_record.mp4',
    category: 'delivered',
    highlight: 'Salem Spooky Glow',
    tags: ['Salem Massachusetts', 'Spooky Glow', 'Chicken Fingers Only', '@raisingcanes'],
    description: "Spooky and celebratory Halloween weekend vibe in Salem Common, transitioning from daytime scale shots to the massive glowing 3,156 lb jack-o'-lantern."
  },
  // Reference shorts
  {
    id: 'ref-anton-01',
    title: 'Anton Osika: 300k Dogs / AI',
    subtitle: 'ConquertheAI Reference Short',
    duration: '22s',
    filename: 'anton_01_300k_dogs_Prmo0b64fYI.mp4',
    mediaUrl: '/media/ideagen/conquertheai_shorts/anton_01_300k_dogs_Prmo0b64fYI.mp4',
    fullPath: '/data/ideagen/conquertheai_shorts/anton_01_300k_dogs_Prmo0b64fYI.mp4',
    category: 'reference',
    tags: ['Hand-Made Ref', 'Anton Osika', 'High Retention'],
    description: 'ConquertheAI hand-edited short analyzing hook structure and sound design.'
  },
  {
    id: 'ref-anton-02',
    title: 'Anton Osika: How to make 300k',
    subtitle: 'ConquertheAI Reference Short',
    duration: '27s',
    filename: 'anton_02_how_to_make_300k_abTP8OobRYg.mp4',
    mediaUrl: '/media/ideagen/conquertheai_shorts/anton_02_how_to_make_300k_abTP8OobRYg.mp4',
    fullPath: '/data/ideagen/conquertheai_shorts/anton_02_how_to_make_300k_abTP8OobRYg.mp4',
    category: 'reference',
    tags: ['Hand-Made Ref', 'Anton Osika', 'Retention Pacing'],
    description: 'ConquertheAI reference short demonstrating pacing without speech pauses.'
  },
  {
    id: 'ref-anton-03',
    title: 'Anton Osika: 300M People Visit',
    subtitle: 'ConquertheAI Reference Short',
    duration: '45s',
    filename: 'anton_03_300m_people_visit_DD7PDH3A9R0.mp4',
    mediaUrl: '/media/ideagen/conquertheai_shorts/anton_03_300m_people_visit_DD7PDH3A9R0.mp4',
    fullPath: '/data/ideagen/conquertheai_shorts/anton_03_300m_people_visit_DD7PDH3A9R0.mp4',
    category: 'reference',
    tags: ['Hand-Made Ref', 'Anton Osika', 'B-roll at 1.47s'],
    description: 'Gold reference short featuring B-roll cut at 1.47s and high WPM density.'
  },
  {
    id: 'ref-anton-04',
    title: 'Anton Osika: AI Printing 300k',
    subtitle: 'ConquertheAI Reference Short',
    duration: '52s',
    filename: 'anton_04_ai_printing_300k_3XTJd4ACe2A.mp4',
    mediaUrl: '/media/ideagen/conquertheai_shorts/anton_04_ai_printing_300k_3XTJd4ACe2A.mp4',
    fullPath: '/data/ideagen/conquertheai_shorts/anton_04_ai_printing_300k_3XTJd4ACe2A.mp4',
    category: 'reference',
    tags: ['Hand-Made Ref', 'Anton Osika'],
    description: 'ConquertheAI hand-edited short.'
  },
  {
    id: 'ref-lacy-01',
    title: 'Lacy: Scammed $4000',
    subtitle: 'ConquertheAI Reference Short',
    duration: '38s',
    filename: 'lacy_01_scammed_4000_g63zlpqQ0LY.mp4',
    mediaUrl: '/media/ideagen/conquertheai_shorts/lacy_01_scammed_4000_g63zlpqQ0LY.mp4',
    fullPath: '/data/ideagen/conquertheai_shorts/lacy_01_scammed_4000_g63zlpqQ0LY.mp4',
    category: 'reference',
    tags: ['Hand-Made Ref', 'Lacy', 'Tension Hook'],
    description: 'ConquertheAI hand-edited short featuring high emotional tension.'
  },
  {
    id: 'ref-lacy-02',
    title: 'Lacy: Followed Girls',
    subtitle: 'ConquertheAI Reference Short',
    duration: '31s',
    filename: 'lacy_02_followed_girls_TuUpiQ9XMgY.mp4',
    mediaUrl: '/media/ideagen/conquertheai_shorts/lacy_02_followed_girls_TuUpiQ9XMgY.mp4',
    fullPath: '/data/ideagen/conquertheai_shorts/lacy_02_followed_girls_TuUpiQ9XMgY.mp4',
    category: 'reference',
    tags: ['Hand-Made Ref', 'Lacy'],
    description: 'ConquertheAI hand-edited reference.'
  },
  {
    id: 'ref-lacy-03',
    title: 'Lacy: Best Chef (Original Reference)',
    subtitle: 'ConquertheAI Reference Short',
    duration: '35s',
    filename: 'lacy_03_best_chef_K74DVH9DpPI.mp4',
    mediaUrl: '/media/ideagen/conquertheai_shorts/lacy_03_best_chef_K74DVH9DpPI.mp4',
    fullPath: '/data/ideagen/conquertheai_shorts/lacy_03_best_chef_K74DVH9DpPI.mp4',
    category: 'reference',
    tags: ['Hand-Made Ref', 'Lacy', 'Original Best Chef'],
    description: 'Original hand-made ConquertheAI short used as reference benchmark.'
  },
  {
    id: 'ref-lacy-04',
    title: 'Lacy: Skipped Thanksgiving',
    subtitle: 'ConquertheAI Reference Short',
    duration: '42s',
    filename: 'lacy_04_skipped_thanksgiving_dHXuRjs_-Xg.mp4',
    mediaUrl: '/media/ideagen/conquertheai_shorts/lacy_04_skipped_thanksgiving_dHXuRjs_-Xg.mp4',
    fullPath: '/data/ideagen/conquertheai_shorts/lacy_04_skipped_thanksgiving_dHXuRjs_-Xg.mp4',
    category: 'reference',
    tags: ['Hand-Made Ref', 'Lacy'],
    description: 'ConquertheAI hand-edited short.'
  },
  {
    id: 'ref-lacy-05',
    title: 'Lacy: Scammed $4000 Leak',
    subtitle: 'ConquertheAI Reference Short',
    duration: '48s',
    filename: 'lacy_05_scammed_4000_leak_8N3nV0yNb4k.mp4',
    mediaUrl: '/media/ideagen/conquertheai_shorts/lacy_05_scammed_4000_leak_8N3nV0yNb4k.mp4',
    fullPath: '/data/ideagen/conquertheai_shorts/lacy_05_scammed_4000_leak_8N3nV0yNb4k.mp4',
    category: 'reference',
    tags: ['Hand-Made Ref', 'Lacy'],
    description: 'ConquertheAI hand-edited short.'
  },
  {
    id: 'ref-lacy-06',
    title: 'Lacy: Superhuman Athlete',
    subtitle: 'ConquertheAI Reference Short',
    duration: '54s',
    filename: 'lacy_06_superhuman_athlete_D-hoGsfsGWs.mp4',
    mediaUrl: '/media/ideagen/conquertheai_shorts/lacy_06_superhuman_athlete_D-hoGsfsGWs.mp4',
    fullPath: '/data/ideagen/conquertheai_shorts/lacy_06_superhuman_athlete_D-hoGsfsGWs.mp4',
    category: 'reference',
    tags: ['Hand-Made Ref', 'Lacy'],
    description: 'ConquertheAI hand-edited short.'
  },
  {
    id: 'ref-lacy-07',
    title: 'Lacy: Saved a Kid',
    subtitle: 'ConquertheAI Reference Short',
    duration: '58s',
    filename: 'lacy_07_saved_a_kid_Ibc6KjU2EWM.mp4',
    mediaUrl: '/media/ideagen/conquertheai_shorts/lacy_07_saved_a_kid_Ibc6KjU2EWM.mp4',
    fullPath: '/data/ideagen/conquertheai_shorts/lacy_07_saved_a_kid_Ibc6KjU2EWM.mp4',
    category: 'reference',
    tags: ['Hand-Made Ref', 'Lacy'],
    description: 'ConquertheAI hand-edited short.'
  }
]

export default function ClipsShowcase() {
  const [activeCategory, setActiveCategory] = useState<'delivered' | 'reference'>('delivered')
  const [copiedId, setCopiedId] = useState<string | null>(null)

  const copyPath = (path: string, id: string) => {
    navigator.clipboard?.writeText(path)
    setCopiedId(id)
    setTimeout(() => setCopiedId(null), 2200)
  }

  const filtered = SHOWCASE_VIDEOS.filter(v => v.category === activeCategory)
  const deliveredCount = SHOWCASE_VIDEOS.filter(v => v.category === 'delivered').length
  const referenceCount = SHOWCASE_VIDEOS.filter(v => v.category === 'reference').length

  return (
    <div style={{ marginBottom: '36px' }}>
      {/* Banner */}
      <div style={{
        background: 'linear-gradient(180deg, #151515, #0d0d0d)',
        border: '1px solid #282828',
        borderRadius: '20px',
        padding: '24px 28px',
        color: '#EDEDED',
        boxShadow: 'inset 0 1px 0 rgba(255,255,255,0.06), inset 0 -1px 0 rgba(0,0,0,0.4), 0 8px 24px rgba(0,0,0,0.24)',
        marginBottom: '24px'
      }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '12px' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '8px' }}>
              <span style={{
                background: '#1F1F1F',
                border: '1px solid #333333',
                color: '#EDEDED',
                fontSize: '11px',
                fontWeight: 700,
                letterSpacing: '0.06em',
                padding: '3px 8px',
                borderRadius: '6px',
                textTransform: 'uppercase'
              }}>
                Temporary Clips Showcase
              </span>
              <span style={{ fontSize: '13px', color: '#8E8E93' }}>
                All videos saved in <code style={{ color: '#EDEDED', background: '#080808', border: '1px solid #242424', padding: '2px 6px', borderRadius: '4px' }}>/data/ideagen</code>
              </span>
            </div>
            <h2 style={{ margin: '0 0 6px', fontSize: '24px', letterSpacing: '-0.02em', color: '#EDEDED' }}>
              Direct Web Video Player & Downloads
            </h2>
            <p style={{ margin: 0, fontSize: '14px', color: '#8E8E93', maxWidth: '780px', lineHeight: 1.5 }}>
              Play any of the newly rendered retention clips (Lacy Dylan 1:1, Raising Cane's 3,156 lbs pumpkin videos) and reference shorts directly in your browser. All MP4s are stored in <b>/data/ideagen</b> for rapid access.
            </p>
          </div>
          <div style={{ display: 'flex', gap: '8px' }}>
            <button
              type="button"
              onClick={() => copyPath('/data/ideagen', 'root-folder')}
              style={{
                border: '1px solid #333333',
                background: copiedId === 'root-folder' ? '#10b981' : '#141414',
                color: '#EDEDED',
                padding: '9px 15px',
                borderRadius: '8px',
                fontSize: '12px',
                fontWeight: 600,
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                gap: '6px',
                transition: 'all 0.15s ease'
              }}
            >
              <span>{copiedId === 'root-folder' ? '✓ Path Copied' : '📁 Copy /data/ideagen Path'}</span>
            </button>
          </div>
        </div>

        {/* Category switcher */}
        <div className="showcase-tabs" style={{ display: 'flex', gap: '10px', marginTop: '20px', borderTop: '1px solid #242424', paddingTop: '16px' }}>
          <button
            type="button"
            onClick={() => setActiveCategory('delivered')}
            style={{
              border: activeCategory === 'delivered' ? '1px solid #E4E4E7' : '1px solid #242424',
              borderBottom: activeCategory === 'delivered' ? '2px solid #A1A1AA' : '1px solid #242424',
              background: activeCategory === 'delivered' ? '#FFFFFF' : '#141414',
              color: activeCategory === 'delivered' ? '#000000' : '#8E8E93',
              padding: '8px 16px',
              borderRadius: '9999px',
              fontSize: '13px',
              fontWeight: 700,
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '8px'
            }}
          >
            <span>✨ Delivered Clips ({deliveredCount})</span>
            <span style={{ fontSize: '11px', background: activeCategory === 'delivered' ? 'rgba(0,0,0,0.1)' : 'rgba(255,255,255,0.08)', padding: '1px 6px', borderRadius: '10px' }}>Lacy & Cane's</span>
          </button>
          <button
            type="button"
            onClick={() => setActiveCategory('reference')}
            style={{
              border: activeCategory === 'reference' ? '1px solid #E4E4E7' : '1px solid #242424',
              borderBottom: activeCategory === 'reference' ? '2px solid #A1A1AA' : '1px solid #242424',
              background: activeCategory === 'reference' ? '#FFFFFF' : '#141414',
              color: activeCategory === 'reference' ? '#000000' : '#8E8E93',
              padding: '8px 16px',
              borderRadius: '9999px',
              fontSize: '13px',
              fontWeight: 700,
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              gap: '8px'
            }}
          >
            <span>🎬 Reference Hand-Made Shorts ({referenceCount})</span>
            <span style={{ fontSize: '11px', background: activeCategory === 'reference' ? 'rgba(0,0,0,0.1)' : 'rgba(255,255,255,0.08)', padding: '1px 6px', borderRadius: '10px' }}>ConquertheAI</span>
          </button>
        </div>
      </div>

      {/* Grid of video players */}
      <div style={{
        display: 'grid',
        gridTemplateColumns: activeCategory === 'delivered' ? 'repeat(auto-fit, minmax(280px, 1fr))' : 'repeat(auto-fit, minmax(260px, 1fr))',
        gap: '20px'
      }}>
        {filtered.map(video => (
          <div
            key={video.id}
            style={{
              background: '#101010',
              borderRadius: '16px',
              border: '1px solid #242424',
              overflow: 'hidden',
              display: 'flex',
              flexDirection: 'column',
              boxShadow: '0 4px 14px rgba(0,0,0,0.4)',
              transition: 'transform 0.15s, box-shadow 0.15s'
            }}
          >
            {/* Direct Video Player */}
            <div style={{
              background: '#080808',
              position: 'relative',
              width: '100%',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              padding: '6px',
              boxShadow: 'inset 0 1px 3px rgba(0,0,0,0.6)'
            }}>
              <video
                src={video.mediaUrl}
                controls
                playsInline
                preload="metadata"
                style={{
                  width: '100%',
                  maxHeight: '380px',
                  borderRadius: '10px',
                  backgroundColor: '#000',
                  objectFit: 'contain'
                }}
              />
              <span style={{
                position: 'absolute',
                top: '12px',
                right: '12px',
                background: 'rgba(0,0,0,0.75)',
                color: '#EDEDED',
                fontSize: '11px',
                fontWeight: 700,
                padding: '2px 7px',
                borderRadius: '5px',
                backdropFilter: 'blur(4px)',
                border: '1px solid #333'
              }}>
                {video.duration}
              </span>
              {video.highlight && (
                <span style={{
                  position: 'absolute',
                  top: '12px',
                  left: '12px',
                  background: 'rgba(255, 255, 255, 0.92)',
                  color: '#000000',
                  fontSize: '10px',
                  fontWeight: 800,
                  padding: '2px 8px',
                  borderRadius: '5px',
                  letterSpacing: '0.03em',
                  backdropFilter: 'blur(4px)'
                }}>
                  {video.highlight}
                </span>
              )}
            </div>

            {/* Video Meta & Controls */}
            <div style={{ padding: '16px', display: 'flex', flexDirection: 'column', flex: 1, justifyContent: 'space-between' }}>
              <div>
                <h3 style={{ margin: '0 0 4px', fontSize: '15px', fontWeight: 700, color: '#EDEDED', lineHeight: 1.3 }}>
                  {video.title}
                </h3>
                <p style={{ margin: '0 0 10px', fontSize: '12px', color: '#A1A1AA', fontWeight: 600 }}>
                  {video.subtitle}
                </p>
                <p style={{ margin: '0 0 12px', fontSize: '12px', color: '#8E8E93', lineHeight: 1.45 }}>
                  {video.description}
                </p>

                {/* Tags */}
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '5px', marginBottom: '14px' }}>
                  {video.tags.map(t => (
                    <span
                      key={t}
                      style={{
                        fontSize: '10px',
                        fontWeight: 600,
                        background: '#181818',
                        color: '#D4D4D8',
                        border: '1px solid #27272A',
                        padding: '2px 7px',
                        borderRadius: '4px'
                      }}
                    >
                      {t}
                    </span>
                  ))}
                </div>
              </div>

              {/* Action row */}
              <div style={{ borderTop: '1px solid #1F1F1F', paddingTop: '12px', display: 'flex', flexDirection: 'column', gap: '8px' }}>
                <div style={{ display: 'flex', gap: '8px' }}>
                  <a
                    href={video.mediaUrl}
                    download={video.filename}
                    style={{
                      flex: 1,
                      textDecoration: 'none',
                      textAlign: 'center',
                      background: '#FFFFFF',
                      color: '#000000',
                      border: '1px solid #E4E4E7',
                      borderBottom: '2px solid #A1A1AA',
                      fontSize: '12px',
                      fontWeight: 700,
                      padding: '8px 12px',
                      borderRadius: '9999px',
                      display: 'inline-flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      gap: '5px'
                    }}
                  >
                    ⬇ Download MP4
                  </a>
                  <a
                    href={video.mediaUrl}
                    target="_blank"
                    rel="noreferrer"
                    style={{
                      textDecoration: 'none',
                      textAlign: 'center',
                      background: '#161616',
                      border: '1px solid #282828',
                      color: '#EDEDED',
                      fontSize: '12px',
                      fontWeight: 600,
                      padding: '8px 12px',
                      borderRadius: '9999px',
                      display: 'inline-flex',
                      alignItems: 'center',
                      justifyContent: 'center'
                    }}
                    title="Open in new window"
                  >
                    ↗ Open
                  </a>
                </div>

                <button
                  type="button"
                  onClick={() => copyPath(video.fullPath, video.id)}
                  style={{
                    border: '1px solid #242424',
                    background: copiedId === video.id ? '#10b981' : '#080808',
                    color: copiedId === video.id ? '#FFFFFF' : '#8E8E93',
                    fontSize: '11px',
                    fontWeight: 500,
                    padding: '6px 10px',
                    borderRadius: '6px',
                    cursor: 'pointer',
                    overflow: 'hidden',
                    textOverflow: 'ellipsis',
                    whiteSpace: 'nowrap',
                    textAlign: 'left'
                  }}
                  title="Click to copy full file path"
                >
                  {copiedId === video.id ? '✓ Copied path to clipboard!' : `📄 ${video.fullPath}`}
                </button>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
