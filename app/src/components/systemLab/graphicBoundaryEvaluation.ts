export const policyNames=['unmasked','current','eroded','expanded'] as const
export const glossary={
 'Pixel precision':'Of masked pixels with checked truth, how many belong to the graphic?',
 'Pixel recall':'Of human-marked graphic pixels, how many did the mask cover?',
 'IoU':'Shared mask area ÷ combined mask area. Unknown outside pixels prevent scoring.',
 'Over-mask':'Scene pixels removed by a mask that extends too far.',
 'Under-mask':'Graphic pixels left outside the mask.',
 'Descriptor footprint':'A keypoint is a center; its descriptor also uses surrounding pixels. The displayed disk is a nominal proxy.',
 'RANSAC inlier':'A matched point consistent with an estimated transform; it can still match branding.',
 'Abstention':'The evidence does not support a decision. UNKNOWN is a valid safety output.',
} as const
export function measure(value:number|null|undefined,percent=false){return value==null?'UNKNOWN':percent?`${(value*100).toFixed(1)}%`:String(value)}
export function failureFilter(flags:string[],filter:string){return filter==='All'||filter==='Correct case'&&flags.length===0||filter==='False mask'&&flags.includes('SCENE_PIXEL_DAMAGE')||filter==='Under-mask'&&flags.includes('BOUNDARY_TOO_SMALL')||filter==='Descriptor leak'&&flags.includes('DESCRIPTOR_FOOTPRINT_LEAK')||filter==='UNKNOWN'&&flags.includes('UNKNOWN_TRUTH')}
export const actions=[
 ['KEEP_CURRENT_EXPERIMENTAL','Keep current experimental mask'],['PROMOTE_ERODED','Promote eroded candidate'],
 ['INSUFFICIENT_EVIDENCE','Collect more compatible truth'],['REJECT_MASKING_APPROACH','Fix graphic localization'],
 ['RUN_RETRIEVAL_BENCHMARK_NEXT','Test retrieval embeddings next'],
] as const
