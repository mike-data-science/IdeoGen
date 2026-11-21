import type { GenerationConfig } from './types'
import { centeredCrop, CROP_RATIOS } from './sourceCrop'

export const FORMATS = ['9:16', '1:1', '3:4', '4:3', '16:9'] as const
export type Format = (typeof FORMATS)[number]
const supported = (value: unknown): value is Format => FORMATS.includes(value as Format)

export function formatForConfig(config: GenerationConfig): Format {
  const overrides = config.user_overrides as Record<string, any> | undefined
  const crop = config.source_crop
  if (crop && supported(crop.preset) && overrides?.manual_choices?.crop !== false && !overrides?.source_crop_pending) return crop.preset
  const layout = config.layout as Record<string, unknown> | undefined
  const candidates = [layout?.frame_aspect_ratio, layout?.media_ratio, (config as GenerationConfig & {media_ratio?:string}).media_ratio, layout?.content_aspect_ratio, layout?.target_aspect_ratio]
  return candidates.find(supported) || '9:16'
}

export function selectFormat(config: GenerationConfig, format: Format, width?: number, height?: number): GenerationConfig {
  const overrides = config.user_overrides as Record<string, any> | undefined
  return {
    ...config,
    source_crop: centeredCrop(width || 1920, height || 1080, format),
    layout: { ...config.layout, frame_aspect_ratio: format, fit_mode: 'contain' },
    user_overrides: { ...overrides, media_fit: 'fit', source_crop_pending: !(width && height), manual_choices: { ...overrides?.manual_choices, layout: true, crop: false } },
  }
}

export function normalizeFormat(config: GenerationConfig, width?: number, height?: number): GenerationConfig {
  let format = formatForConfig(config)
  const overrides = config.user_overrides as Record<string, any> | undefined
  const crop = config.source_crop
  if (crop && ((overrides?.source_crop_pending && width && height) || (overrides?.manual_choices?.crop === false && crop.preset !== format))) {
    const resolved = selectFormat(config, format, width, height)
    if (overrides?.style_owned_crop && !overrides?.manual_choices?.layout) resolved.user_overrides = { ...resolved.user_overrides, manual_choices: overrides.manual_choices }
    return resolved
  }
  if (crop?.preset === 'free' && width && height && overrides?.manual_choices?.crop !== false) {
    const aspect = crop.width * width / (crop.height * height)
    format = FORMATS.find(value => Math.abs(CROP_RATIOS[value] - aspect) < .001) || format
  }
  // Historical custom/free rectangles remain untouched until the user chooses a Format.
  return { ...config, layout: { ...config.layout, frame_aspect_ratio: format, fit_mode: 'contain' }, user_overrides: { ...overrides, media_fit: 'fit' } }
}
