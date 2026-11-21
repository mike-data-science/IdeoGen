import { useEffect, useRef, useState } from 'react';
import { adjustCrop, centeredCrop, type SourceCrop } from '../sourceCrop';
type Props = {
    src: string;
    video: boolean;
    width: number;
    height: number;
    value?: SourceCrop;
    sample: boolean;
    lockedPreset: string;
    onClose: () => void;
    onConfirm: (crop: SourceCrop) => void;
};
export default function SourceCropDialog({ src, video, width, height, value, sample, lockedPreset, onClose, onConfirm }: Props) {
    const [crop, setCrop] = useState(value || centeredCrop(width, height, lockedPreset));
    const stage = useRef<HTMLDivElement>(null);
    const dialog = useRef<HTMLDialogElement>(null);
    const drag = useRef<{
        crop: SourceCrop;
        handle: string;
        x: number;
        y: number;
    } | null>(null);
    useEffect(() => { const node = dialog.current; const previous = document.activeElement as HTMLElement | null; node?.showModal(); return () => { node?.close(); previous?.focus(); }; }, []);
    const begin = (handle: string, event: React.PointerEvent) => { event.preventDefault(); event.stopPropagation(); drag.current = { crop, handle, x: event.clientX, y: event.clientY }; event.currentTarget.setPointerCapture(event.pointerId); };
    const move = (event: React.PointerEvent) => { if (!drag.current || !stage.current)
        return; const r = stage.current.getBoundingClientRect(), d = drag.current; setCrop(adjustCrop(d.crop, d.handle, (event.clientX - d.x) / r.width, (event.clientY - d.y) / r.height, width / height)); };
    const key = (event: React.KeyboardEvent) => { const step = event.shiftKey ? .02 : .005; let dx = 0, dy = 0; if (event.key === 'ArrowLeft')
        dx = -step; if (event.key === 'ArrowRight')
        dx = step; if (event.key === 'ArrowUp')
        dy = -step; if (event.key === 'ArrowDown')
        dy = step; if (dx || dy) {
        event.preventDefault();
        setCrop(adjustCrop(crop, 'move', dx, dy, width / height));
    } };
    return <dialog ref={dialog} className="cs-crop-dialog" aria-labelledby="crop-title" onCancel={onClose}><header><div><h2 id="crop-title">Adjust crop</h2><p>{sample ? 'Sample only · upload media or use a cached source before confirming' : 'Original source · drag the rectangle or its handles'}</p></div><button onClick={onClose} aria-label="Close crop">×</button></header><div className="cs-crop-stage" ref={stage} style={{ aspectRatio: width / height, width: `min(100%, ${55 * width / height}vh)` }} onPointerMove={move} onPointerUp={() => { drag.current = null; }} onPointerCancel={() => { drag.current = null; }}>{video ? <video src={src} muted playsInline preload="metadata"/> : <img src={src} alt="Original source frame"/>}<div role="group" aria-label="Selected source crop" tabIndex={0} onKeyDown={key} onPointerDown={e => begin('move', e)} className="cs-crop-rectangle" style={{ left: `${crop.x * 100}%`, top: `${crop.y * 100}%`, width: `${crop.width * 100}%`, height: `${crop.height * 100}%` }}>{['n', 's', 'e', 'w', 'nw', 'ne', 'sw', 'se'].map(handle => <button key={handle} className={'cs-crop-handle ' + handle} aria-label={'Resize crop ' + handle} onPointerDown={e => begin(handle, e)}/>)}</div></div><div className="cs-crop-ratios">Format {lockedPreset} · ratio locked</div><footer><button onClick={() => setCrop(centeredCrop(width, height, lockedPreset))}>Reset</button><span>Source geometry only · canvas remains 9:16</span><button className="cs-save" disabled={sample} onClick={() => onConfirm(crop)}>Confirm crop</button></footer></dialog>;
}
