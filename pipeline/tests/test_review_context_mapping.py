"""Metadata-only review context; never opens media or runs the renderer."""
import json

from ideogen_pipeline.edit_timeline import save_timeline
from ideogen_pipeline.edits.render_clip import context_for_clip
from ideogen_pipeline.edits import store


def test_context_exposes_exact_saved_cuts_after_vm_relocation(tmp_path):
    stages = {
        'ingest': {'media_path':r'C:\old\jobs\source\source.mp4', 'probe':{'duration_sec':30,'width':1920,'height':1080}},
        'diarize': {'segments':[{'words':[{'word':'hello','start':0,'end':1}]}]},
        'score': {'clips':[{'start':0,'end':20}]},
        'events': {'timeline':[], 'curves_path':str(tmp_path/'curves.json')},
        'render': {'outputs':[{'clip':0,'edit_timeline':'/old/vm/jobs/source/clips/clip_00.edit_timeline_v1.json'}]},
    }
    for name, data in stages.items():
        (tmp_path/f'{name}.json').write_text(json.dumps({'data':data}),encoding='utf-8')
    (tmp_path/'curves.json').write_text(json.dumps({'grid_sec':1,'rms':[0.1]*30}),encoding='utf-8')
    (tmp_path/'source.mp4').write_bytes(b'metadata sentinel')
    clips=tmp_path/'clips'; clips.mkdir()
    decisions={'retained_ranges_ms':[[0,5000],[10000,20000]],'removed_ranges':[{'start_ms':5000,'end_ms':10000}]}
    (clips/'clip_00.edit_timeline_v1.json').write_text(json.dumps({'duration_ms':15000,'edit_decisions':decisions,'tracks':{}}),encoding='utf-8')
    correction={'start':0,'end':1,'original':'hello','replacement':'Hello'}
    store.merge_patch(tmp_path,{'0':{'start':0,'end':20,'caption_corrections':[correction]}})
    before = {p:p.read_bytes() for p in tmp_path.rglob('*.json')}
    context=context_for_clip(tmp_path,0)
    assert context['media_path']==str((tmp_path/'source.mp4').resolve())
    assert context['edit_timeline']['edit_decisions']==decisions
    assert context['edit_timeline']['duration_ms']==15000
    assert context['edit']['caption_corrections']==[correction]
    assert context['words'][0]['word']=='hello'
    assert context['caption_correction_audit']['applied']==[correction]
    assert all(p.read_bytes()==data for p,data in before.items())
    store.path_for(tmp_path).unlink()  # No manual edits: default must inherit the rendered plan.
    inherited_context = context_for_clip(tmp_path, 0)
    inherited = inherited_context['edit']
    assert inherited['cut_policy']=='inherit'
    assert inherited['retained_ranges']==[[0.,5.],[10.,20.]]
    assert inherited_context['pause_preview']['ranges'] == [(0, 5), (10, 20)]
    assert [(cut['start'], cut['end']) for cut in inherited_context['pause_preview']['cuts']] == [(5, 10)]


def test_review_uses_published_bounds_and_corrections_instead_of_newer_draft(tmp_path):
    old={'start':0,'end':1,'original':'Micheal','replacement':'Mihăilă 🎬'}
    draft={'start':200,'end':201,'original':'Draft','replacement':'New draft'}
    stages={
        'ingest':{'media_path':str(tmp_path/'source.mp4'),'probe':{'duration_sec':300,'width':1920,'height':1080}},
        'score':{'clips':[{'start':50,'end':70}]},
        'diarize':{'segments':[{'words':[{'word':'Micheal','start':0,'end':1},{'word':'Removed','start':6,'end':7},{'word':'Answer','start':11,'end':12},{'word':'Draft','start':200,'end':201}]}]},
        'events':{'timeline':[],'curves_path':str(tmp_path/'curves.json')},
        'render':{'outputs':[{'clip':0,'edit_timeline':str(tmp_path/'clips'/'published.json')}]},
    }
    for name,data in stages.items():
        (tmp_path/f'{name}.json').write_text(json.dumps({'data':data}),encoding='utf-8')
    (tmp_path/'curves.json').write_text(json.dumps({'grid_sec':1,'rms':[.1]*300}))
    (tmp_path/'clips').mkdir()
    published=tmp_path/'clips'/'published.json'
    save_timeline({'duration_ms':15000,'edit_decisions':{'retained_ranges_ms':[[0,5000],[10000,20000]]},'tracks':{},'caption_corrections':{'applied':[old],'unapplied':[]}},published)
    assert 'Mihăilă 🎬' in published.read_text(encoding='utf-8')
    store.merge_patch(tmp_path,{'0':{'start':200,'end':220,'caption_corrections':[draft]}})
    context=context_for_clip(tmp_path,0)
    assert [word['word'] for word in context['words']]==['Draft']
    assert context['edit']['caption_corrections']==[draft]
    assert context['rendered_review']['start']==0
    assert context['rendered_review']['end']==20
    assert [word['word'] for word in context['rendered_review']['words']]==['Micheal','Removed','Answer']
    assert context['edit_timeline']['caption_corrections']['applied']==[old]
    published.write_text('[]',encoding='utf-8')
    assert context_for_clip(tmp_path,0)['edit_timeline'] is None
