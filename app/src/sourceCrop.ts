export type SourceCrop = {
    crop_version: 1;
    preset: string;
    x: number;
    y: number;
    width: number;
    height: number;
    rotation_deg: 0;
};
export const CROP_RATIOS: Record<string, number> = { '1:1': 1, '3:4': 3 / 4, '4:3': 4 / 3, '9:16': 9 / 16, '16:9': 16 / 9, '4:5': 4 / 5 };
export const CROP_PRESETS = ['free', '1:1', '3:4', '4:3', '9:16'];
export function centeredCrop(sw: number, sh: number, preset = 'free'): SourceCrop {
    if (!(sw > 0 && sh > 0) || (preset !== 'free' && !CROP_RATIOS[preset]))
        throw new Error('Invalid source crop');
    let w = sw, h = sh;
    if (preset !== 'free') {
        w = Math.min(sw, sh * CROP_RATIOS[preset]);
        h = Math.min(sh, w / CROP_RATIOS[preset]);
    }
    return { crop_version: 1, preset, x: (sw - w) / 2 / sw, y: (sh - h) / 2 / sh, width: w / sw, height: h / sh, rotation_deg: 0 };
}
const clamp = (v: number, min: number, max: number) => Math.max(min, Math.min(max, v));
export function adjustCrop(c: SourceCrop, handle: string, dx: number, dy: number, sourceAspect: number): SourceCrop {
    if (handle === 'move')
        return { ...c, x: clamp(c.x + dx, 0, 1 - c.width), y: clamp(c.y + dy, 0, 1 - c.height) };
    let x = c.x, y = c.y, w = c.width, h = c.height;
    if (handle.includes('w')) {
        x = clamp(c.x + dx, 0, c.x + c.width - .04);
        w = c.x + c.width - x;
    }
    if (handle.includes('e'))
        w = clamp(c.width + dx, .04, 1 - x);
    if (handle.includes('n')) {
        y = clamp(c.y + dy, 0, c.y + c.height - .04);
        h = c.y + c.height - y;
    }
    if (handle.includes('s'))
        h = clamp(c.height + dy, .04, 1 - y);
    const ratio = CROP_RATIOS[c.preset] / sourceAspect;
    if (ratio) {
        if (handle === 'n' || handle === 's')
            w = h * ratio;
        else
            h = w / ratio;
        const anchorX = handle.includes('w') ? c.x + c.width : c.x, anchorY = handle.includes('n') ? c.y + c.height : c.y;
        w = Math.min(w, handle.includes('w') ? anchorX : 1 - anchorX);
        h = Math.min(h, handle.includes('n') ? anchorY : 1 - anchorY);
        w = Math.min(w, h * ratio);
        h = w / ratio;
        x = handle.includes('w') ? anchorX - w : anchorX;
        y = handle.includes('n') ? anchorY - h : anchorY;
    }
    return { ...c, x, y, width: w, height: h };
}
