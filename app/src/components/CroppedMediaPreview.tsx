import type { SourceCrop } from '../sourceCrop';
type Props = {
    src: string;
    video: boolean;
    crop?: SourceCrop;
    width: number;
    height: number;
    frameRatio: number;
    fit: 'contain' | 'cover';
    onDimensions: (w: number, h: number) => void;
};
export default function CroppedMediaPreview({ src, video, crop, width, height, frameRatio, fit, onDimensions }: Props) {
    const c = crop || { x: 0, y: 0, width: 1, height: 1 };
    const aspect = width * c.width / (height * c.height);
    const wide = aspect > frameRatio;
    const w = fit === 'contain' ? (wide ? 100 : aspect / frameRatio * 100) : (wide ? aspect / frameRatio * 100 : 100);
    const h = fit === 'contain' ? (wide ? frameRatio / aspect * 100 : 100) : (wide ? 100 : frameRatio / aspect * 100);
    const style = { position: 'absolute' as const, width: `${100 / c.width}%`, height: `${100 / c.height}%`, left: `${-c.x / c.width * 100}%`, top: `${-c.y / c.height * 100}%`, objectFit: 'fill' as const, objectPosition: 'center' };
    return <div className="cs-crop-result" style={{ position: 'absolute', left: '50%', top: '50%', width: `${w}%`, height: `${h}%`, transform: 'translate(-50%,-50%)', overflow: 'hidden' }}>{video ? <video src={src} muted autoPlay loop playsInline style={style} onLoadedMetadata={e => onDimensions(e.currentTarget.videoWidth, e.currentTarget.videoHeight)}/> : <img src={src} alt="Source preview" style={style} onLoad={e => onDimensions(e.currentTarget.naturalWidth, e.currentTarget.naturalHeight)}/>}</div>;
}
