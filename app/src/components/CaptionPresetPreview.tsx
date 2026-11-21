import type { CSSProperties } from 'react'
import { CAPTION_PRESETS } from '../creativePresets'
import { previewCaption } from '../captionPreview'

export default function CaptionPresetPreview({ style }: { style: (typeof CAPTION_PRESETS)[number]['style'] }) {
  const words = style.preview_words.join(' ').split(' ')
  const sample = previewCaption(words, style.font_family, style.font_size, 1080 * .82 - 2 * style.outline.width, style.max_lines, style.emphasis_per_group, style.uppercase)
  const lines = sample.lines
  let wordIndex = 0
  const wordStyle: CSSProperties = {
    fontFamily: style.font_family,
    fontWeight: style.font_weight,
    fontSize: Math.max(9, Math.min(19, sample.size / 5)),
    letterSpacing: ('letter_spacing' in style ? Number(style.letter_spacing) : 0) / 5,
    textTransform: style.uppercase ? 'uppercase' : 'none',
    WebkitTextStroke: style.outline.width / 5 + 'px ' + style.outline.color,
    textShadow: style.shadow.depth ? `${style.shadow.depth / 5}px ${style.shadow.depth / 4}px 1px ${style.shadow.color}` : 'none',
    background: style.background_style === 'none' ? 'transparent' : style.background_color + Math.round(style.background_opacity * 255).toString(16).padStart(2, '0'),
    color: style.base_color,
    padding: style.background_style === 'none' ? 0 : '3px 5px',
    lineHeight: 1.15,
  }
  return <span className="cs-preset-preview" data-animation={style.animation_style}>
    <span className="cs-caption-sample" style={wordStyle}>
      {lines.map((text, line) => <span key={line} style={{ display: 'block' }}>
        {text.map((word, index) => {
          const emphasized = sample.emphasized.includes(wordIndex++)
          return <span key={index} style={{ color: emphasized ? style.emphasis_color : style.base_color }}>{word}{' '}</span>
        })}
      </span>)}
    </span>
  </span>
}
