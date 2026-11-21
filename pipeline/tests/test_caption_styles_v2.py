import pytest

from ideogen_pipeline import edit_timeline, generation_config
from ideogen_pipeline.captions import ass
from ideogen_pipeline.captions.styles import STYLE_PRESETS, caption_placement, font_metrics, wrap_text


def style(name='creator'):
    return edit_timeline.resolve_caption_style({'captions': {'preset_id': name}})


def words(text, speaker='A'):
    return [ass.Word(token, i*.3, i*.3+.25, speaker=speaker) for i,token in enumerate(text.split())]


def test_caption_catalog_has_distinct_presets_and_real_fonts():
    assert list(STYLE_PRESETS)[:5] == ['clean', 'creator', 'punch', 'documentary', 'gaming']
    assert len(STYLE_PRESETS) == 13
    assert generation_config.system_default_config()['captions']['preset_id'] == 'dylan_base'
    assert len({(style(n)['font'],style(n)['size'],style(n)['display_mode'],style(n)['position']['y']) for n in STYLE_PRESETS}) == 13
    for n in STYLE_PRESETS:
        assert font_metrics(style(n)['font'],style(n)['size']).getlength('Readable captions') > 0


def test_base_dylan_style_replaces_retired_blue_while_template_font_stays_separate():
    config = generation_config.system_default_config()
    config['captions']['fill'] = 'cyan'
    config['user_overrides']['caption_settings'] = {'active': '#4585ff'}
    base = edit_timeline.resolve_caption_style(config)
    assert (base['font'], base['display_mode'], base['uppercase']) == ('Inter-Bold', 'one-word', True)
    assert base['stroke_width'] == 0
    assert base['base_color'] == base['active_color'] == base['emphasis_color'] == '#ffffff'
    assert style('gaming')['font'] == 'Anton'
    assert all(len(chunk.words) == 1 for chunk in ass.phrase_chunks(words('I do not know what this is'), base))


def test_phrases_preserve_function_word_context():
    s=style('clean');s['words_per_phrase']=3
    groups=ass.phrase_chunks(words('and I was building software today'),s)
    assert [w.text for w in groups[0].words] == ['and','I','was','building']
    assert len(groups) == 2


def test_pause_speaker_and_punctuation_breaks():
    w=words('Build this. Then ship')
    w[2].speaker='B'
    w[3].start=2;w[3].end=2.3
    groups=ass.phrase_chunks(w,style())
    assert [[x.text for x in c.words] for c in groups] == [['Build','this.'],['Then'],['ship']]


def test_timing_normalization_no_duplicate_or_lingering_caption():
    w=[ass.Word('one',-.1,.5),ass.Word('two',.3,1.2),ass.Word('two',.3,1.2),ass.Word('late',2,3)]
    s=style();s['duration_s']=1
    result=ass.phrase_chunks(w,s)
    flattened=[x for c in result for x in c.words]
    assert [x.text for x in flattened] == ['one','two']
    assert flattened[0].start==0 and flattened[0].end==flattened[1].start and flattened[-1].end==1


def test_measurement_wraps_without_clipping():
    wrapped,size=wrap_text('EXTRAORDINARILY LONG CAPTION ABOUT A SOFTWARE BUSINESS','Montserrat',100,885,2)
    assert len(wrapped.splitlines()) <= 2
    assert all(font_metrics('Montserrat',size).getlength(line) <= 886 for line in wrapped.splitlines())


def test_one_semantic_emphasis_per_group_not_alternating_words():
    s=style('clean')
    document=ass.build_ass(words('I made $300k today'),[],style=s,preset_name='clean')
    dialogue=[line for line in document.splitlines() if line.startswith('Dialogue:')]
    assert len(dialogue)==1
    assert dialogue[0].count(ass._ass_color(s['emphasis_color'])) == 1
    assert ass._ass_color(s['emphasis_color'])+'}$300k' in dialogue[0]


@pytest.mark.parametrize('name',list(STYLE_PRESETS))
def test_presets_timing_and_background_semantics(name):
    s=style(name);s['duration_s']=1.4
    document=ass.build_ass(words('You can build software today'),[],preset_name=name,style=s)
    lines=[line for line in document.splitlines() if line.startswith('Dialogue:')]
    assert lines and all('0:00:01.40' >= line.split(',')[2] for line in lines)
    fields=next(line for line in document.splitlines() if line.startswith('Style: Cap,')).split(',')
    assert fields[15] == ('3' if s['background_style']=='soft_box' else '1')
    assert ('\\t(' in document) == (s['animation_style']=='chunk_pop')


def test_face_evidence_moves_caption_away_from_mouth_and_records_provenance():
    s=style();original=s['position']['y']
    caption_placement(s,None,[{'timestamp':10.2,'faces':[{'bbox':{'x':.35,'y':.48,'width':.3,'height':.3}}]}],{'fps':25,'frames':[[0,0,1000,1000]]*25},1000,1000,10,[(10,11)],{'position':{'x':.5,'y':.5},'width':1,'height':1})
    assert s['position']['y'] != original
    assert s['placement_provenance']['recorded_face_count']==1
    assert not s['placement_provenance']['collision_unresolved']


def test_hook_reserved_band_and_caption_are_separate():
    timeline=edit_timeline.resolve_timeline(config=generation_config.system_default_config(),media_path='/fixture.mp4',clip_start=0,clip_end=2,retained_ranges=[(0,2)],words=words('Build a real software business'),events=[],trajectory={'fps':25,'frames':[[0,0,608,1080]]*50},source_job_id='fixture',generation_run_id='preview',clip_plan={'hook_text':'Build A Real Software Business'})
    cap=timeline['tracks']['captions'][0]['style'];head=timeline['tracks']['headline'][0]
    assert timeline['tracks']['video'][0]['viewport']['title_space_reserved']
    assert head['position']['y']==.16
    assert cap['position']['y'] > .5 and not cap['placement_provenance']['collision_unresolved']
    assert cap['placement_provenance']['recorded_face_count']==0


def test_manual_settings_override_only_the_chosen_fields():
    config={'captions':{'preset_id':'documentary'},'user_overrides':{'caption_settings':{'text':'#ff0000','autoPosition':False}}}
    s=edit_timeline.resolve_caption_style(config)
    assert s['base_color']=='#ff0000' and s['font']=='Inter'
    assert s['background_style']=='soft_box' and s['auto_position'] is False


def test_generation_defaults_do_not_override_preset_grouping():
    cfg=generation_config.system_default_config()
    for name in STYLE_PRESETS:
        cfg["captions"]["preset_id"]=name
        resolved=edit_timeline.resolve_caption_style(cfg)
        assert resolved["words_per_phrase"]==STYLE_PRESETS[name]["words_per_group"]


def test_manual_caption_near_edge_uses_remaining_safe_width():
    from ideogen_pipeline.captions.styles import caption_width
    s=style();s['position']['x']=.8
    wrapped,size=wrap_text('Do not crop this caption',s['font'],s['size'],caption_width(s),2)
    assert all(font_metrics(s['font'],size).getlength(line) <= caption_width(s)+1 for line in wrapped.splitlines())


def test_short_groups_keep_number_with_its_noun():
    groups=ass.phrase_chunks(words('You can one click publish it'),style('punch'))
    assert [w.text for w in groups[0].words] == ['You','can','one','click']


def test_curated_mvp_contract_and_legacy_ids_remain_readable():
    from ideogen_pipeline.captions.styles import STYLES
    assert STYLES['curated_presets']==['clean','punch','minimal_lower','boxed_minimal','karaoke_pop']
    assert [STYLE_PRESETS[n]['name'] for n in STYLES['curated_presets']]==['IDEOGEN Clean','IDEOGEN Punch','IDEOGEN Minimal','IDEOGEN Box','IDEOGEN Pop']
    assert all(style(n)['max_lines']==2 for n in STYLES['curated_presets'])
    assert style('creator')['preset_id']=='creator'


@pytest.mark.parametrize('name',['clean','punch','minimal_lower','boxed_minimal','karaoke_pop'])
def test_curated_captions_preserve_words_fit_two_lines_and_original_timing(name):
    from ideogen_pipeline.captions.styles import caption_width
    s=style(name)
    original=words('John Smith built a $300k software business today')
    groups=ass.phrase_chunks(original,s)
    assert [w.text for c in groups for w in c.words]==[w.text for w in original]
    assert not any(len(c.words)==1 for c in groups)
    assert any({'John','Smith'}<=set(w.text for w in c.words) for c in groups)
    assert any({'$300k','software'}<=set(w.text for w in c.words) for c in groups)
    for c in groups:
        text=' '.join(w.text.upper() if s['uppercase'] else w.text for w in c.words)
        wrapped,size=wrap_text(text,s['font'],s['size'],caption_width(s),s['max_lines'])
        assert len(wrapped.splitlines())<=2
        assert all(font_metrics(s['font'],size).getlength(line)<=caption_width(s)+1 for line in wrapped.splitlines())
    assert [(w.start,w.end) for c in groups for w in c.words]==[(w.start,w.end) for w in original]


@pytest.mark.parametrize('name',['punch','karaoke_pop'])
def test_current_word_emphasis_is_selective_not_every_word(name):
    s=style(name)
    doc=ass.build_ass(words('I made $300k today'),[],style=s,preset_name=name)
    dialogues=[l for l in doc.splitlines() if l.startswith('Dialogue:')]
    assert len(dialogues)==4
    color=ass._ass_color(s['emphasis_color'])
    assert color not in dialogues[0] and color not in dialogues[1]
    assert color+'}'+('$300K' if s['uppercase'] else '$300k') in dialogues[2]
    assert color not in dialogues[3]
    assert sum('\\t(' in line for line in dialogues)==(1 if name=='karaoke_pop' else 0)


def test_curated_manual_font_and_color_win():
    s=edit_timeline.resolve_caption_style({'captions':{'preset_id':'punch'},'user_overrides':{'caption_settings':{'font':'Inter','text':'#abcdef','active':'#123456','size':14}}})
    assert s['font']=='Inter' and s['base_color']=='#abcdef' and s['active_color']=='#123456' and s['size']==79
