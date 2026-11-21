export const redesignedUI = import.meta.env.VITE_IDEOGEN_REDESIGN === '1'

export const designCopy = {
  performance: 'Performance',
  advanced: 'Advanced',
  sourceLibrary: 'Source Library',
  available: 'Available',
  preview: 'Preview',
  mediaUnavailable: 'Preview unavailable',
} as const

export function safeUserMessage(value: string | null | undefined, fallback: string) {
  const message = value?.trim()
  if (!message || message.length > 220 || /(?:[a-z]:[\\/]|(?:^|[\s"'(])\/(?:\S+)|traceback|https?:\/\/)/i.test(message)) return fallback
  return message
}
