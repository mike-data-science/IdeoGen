"""Four cached final references; model-free visual observations and debug sheets."""
import json
import time
from pathlib import Path

from PIL import Image, ImageDraw

from ideogen_pipeline.edit_receipt import sha256
from ideogen_pipeline.reverse_edit.visual_grammar import analyze_visual_grammar, apply_visual_grammar

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'artifacts/reference_reverse_engineering_v1'
OUT=ROOT/'artifacts/reference_visual_grammar_v1'
CASES=[('anton','Antonv1','manual','manual_short_02'),('boxer','Boxerv1','manual','manual_short_01'),
       ('lacy','Lacyv1','manual','manual_short_03'),('final_only','Antonv1','submagic','7')]


def read(path):return json.loads(Path(path).read_text())
def write(path,data):Path(path).write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')


def contact_sheet(name,grammar,frames):
    width,height=220,440
    board=Image.new('RGB',(width*4,height*3+80),'#202020');draw=ImageDraw.Draw(board)
    selected=sorted({0,*[min(len(frames)-1,round(c/grammar['coverage']['sample_interval_ms'])) for c in grammar['cuts_ms']],len(frames)-1})
    if len(selected)>12:selected=[selected[round(i*(len(selected)-1)/11)] for i in range(12)]
    for tile,index in enumerate(selected):
        x,y=(tile%4)*width,(tile//4)*height
        state=grammar['sampled_states'][index]
        frame=Image.fromarray(frames[index][:,:,::-1]);frame.thumbnail((width-12,height-65))
        board.paste(frame,(x+6,y+40))
        draw.text((x+6,y+5),f"{state['start_ms']/1000:.2f}s  {state['layout']}",fill='white')
        draw.text((x+6,y+20),f"faces: {state['face_count']}  text: {','.join(state['text_zones'])}",fill='white')
        def box(b,color):
            x1=x+6+b['x']*frame.width;y1=y+40+b['y']*frame.height
            draw.rectangle((x1,y1,x1+b['width']*frame.width,y1+b['height']*frame.height),outline=color,width=2)
        box(state['content_bbox'],'#70b5ff')
        for text in state['text_regions']:box(text['bbox'],'#ffce65')
    draw.text((8,height*3+10),'Blue: media bounds | Yellow: text geometry candidates | Face counts use cached evidence only',fill='white')
    draw.text((8,height*3+30),f"layout unknown {grammar['coverage']['layout_unknown_pct']}% | transform unknown {grammar['coverage']['transform_unknown_pct']}%",fill='white')
    board.save(OUT/(name+'.contact_sheet.jpg'))


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    protected={Path(p):h for p,h in read(BASE/'validation.json')['protected_sha256'].items()}
    rows=[]
    for name,directory,folder,short_id in CASES:
        started=time.perf_counter()
        base_path=BASE/(name+'.reference_dna_v1.json');dna=read(base_path);protected[base_path]=sha256(base_path)
        reverse_path=ROOT/'gold'/directory/'results'/folder/(short_id+'.reverse_edit_v1.json')
        reverse=read(reverse_path);prep=reverse['preparation']
        final_path=Path(prep['short_observations_artifact']);final=read(final_path)['analysis']
        asr_path=Path(prep['short_asr_artifact']);asr=read(asr_path)['data']
        protected[final_path]=sha256(final_path);protected[asr_path]=sha256(asr_path)
        media=Path(dna['provenance']['evidence_refs'][0]['uri'])
        assert sha256(media)==dna['provenance']['evidence_refs'][0]['sha256']
        # Cached ASR is read only to establish ongoing final-video speech.
        speech=[(round(s['start']*1000),round(s['end']*1000)) for s in asr['segments']]
        cuts=[r['start_ms'] for r in dna['motion']['observations'] if r['type']=='cut']
        grammar,frames=analyze_visual_grammar(media,reference_id=short_id,
            duration_ms=round(dna['edit']['final_duration_s']*1000),cached_analysis=final,cached_cuts=cuts,speech_spans=speech)
        enriched=apply_visual_grammar(dna,grammar)
        write(OUT/(name+'.visual_grammar_v1.json'),grammar)
        write(OUT/(name+'.reference_dna_v1.json'),enriched)
        write(OUT/(name+'.reference_timeline_v1.json'),enriched['reference_timeline'])
        contact_sheet(name,grammar,frames)
        row={'case':name,'duration_s':grammar['duration_ms']/1000,'cuts':len(cuts),
            'layout_changes':sum(r['type']=='layout_change' for r in grammar['pattern_interrupts']),
            'motion_events':len(grammar['motion_observations']),
            'text_intervals':len(grammar['text_observations']),
            'caption_intervals':sum(t['role']=='caption_candidate' for t in grammar['text_observations']),
            'headline_intervals':sum(t['role']=='headline_candidate' for t in grammar['text_observations']),
            'candidate_broll_intervals':len(grammar['broll_observations']),
            'timeline_segments':len(enriched['reference_timeline']['segments']),
            'cadence':grammar['attention'],'coverage':grammar['coverage'],'runtime_ms':grammar['runtime_ms'],
            'end_to_end_ms':round((time.perf_counter()-started)*1000,3)}
        rows.append(row);print(json.dumps(row),flush=True)
        lines=[f'# {name}: Visual editing grammar', '',
            f"{row['duration_s']}s | {row['cuts']} cuts | {row['motion_events']} motion candidates | {row['layout_changes']} layout changes", '',
            f"Text intervals: {row['text_intervals']} (caption candidates {row['caption_intervals']}, headline candidates {row['headline_intervals']}). B-roll candidates: {row['candidate_broll_intervals']}.",
            f"Unknown layout: {row['coverage']['layout_unknown_pct']}%; unknown transform: {row['coverage']['transform_unknown_pct']}%.",
            f"Runtime: {row['runtime_ms']['total_ms']/1000:.3f}s. End-to-end including artifact/debug output: {row['end_to_end_ms']/1000:.3f}s.", '',
            '![Observed states]('+name+'.contact_sheet.jpg)', '', '## Cadence', '', '```json',json.dumps(row['cadence'],indent=2),'```', '',
            '## Meaningful timeline', '', '| Time | Layout | Motion | Text zones |', '| --- | --- | --- | --- |']
        lines += [f"| {s['start_ms']/1000:.3f}–{s['end_ms']/1000:.3f}s | {s['layout']} | {', '.join(s['motion']) or '—'} | {', '.join(s['text_zones']) or 'unknown'} |" for s in enriched['reference_timeline']['segments']]
        lines += ['', '## Uncertainty', '',
            'Model calls: 0. Cached face/OCR evidence only; no face detector or OCR engine was invoked. Bright-glyph geometry is a candidate detector, not transcription. Motion may be physical camera/subject movement. Final-only B-roll is not a source-origin fact. Unknown states and learning eligibility are preserved.', '']
        (OUT/(name+'.md')).write_text('\n'.join(lines))
    assert all(sha256(path)==h for path,h in protected.items()),'Protected input changed'
    write(OUT/'benchmark.json',{'schema_version':'reference_visual_grammar_benchmark_v1','cases':rows,
        'protected_files_unchanged':len(protected),'protected_sha256':{str(p):h for p,h in protected.items()},
        'model_calls':0,'source_asr_runs':0,'source_analysis_runs':0})


if __name__=='__main__':main()
