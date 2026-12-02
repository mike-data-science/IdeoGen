"""Build a read-only, evidence-linked teaching snapshot. Never import pipeline stages."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
P = 'pipeline/ideogen_pipeline/'
R = P + 'reverse_edit/'
V = P + 'video_intelligence/'


def read_json(root, path):
    file = root / path
    if file.stat().st_size > 2_000_000:
        raise ValueError(f'Not a bounded summary: {path}')
    return json.loads(file.read_bytes())


def evidence(root, path):
    file = root / path
    if not file.is_file() or file.resolve().is_relative_to(root.resolve()) is False:
        raise ValueError(f'Missing or unsafe evidence: {path}')
    raw = file.read_bytes()
    text = raw.decode('utf-8')
    version = re.search(r"^VERSION\s*=\s*['\"]([^'\"]+)", text, re.M)
    return {'path': path, 'sha256': hashlib.sha256(raw).hexdigest(), 'version': version.group(1) if version else None}


def stages(root, function):
    tree = ast.parse((root / 'backend/server.py').read_bytes())
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == function)
    result = next(n.value for n in ast.walk(fn) if isinstance(n, ast.Return))
    if isinstance(result, ast.List):
        return [n.func.id for n in result.elts]
    if isinstance(result, ast.Call) and isinstance(result.func, ast.Name):
        shared_tree = ast.parse((root / 'pipeline/ideogen_pipeline/stages.py').read_bytes())
        for node in shared_tree.body:
            if isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id == 'STAGE_CATALOG' for target in node.targets
            ):
                catalog = ast.literal_eval(node.value)
                if result.func.id == 'build_clipping_stages':
                    return [class_name for _, _, _, class_name, _ in catalog]
                if result.func.id == 'build_research_stages':
                    return [class_name for _, _, _, class_name, research in catalog if research]
        shared_fn = next(n for n in shared_tree.body if isinstance(n, ast.FunctionDef) and n.name == result.func.id)
        names = []
        for node in ast.walk(shared_fn):
            if isinstance(node, ast.List):
                names.extend(el.func.id for el in node.elts if isinstance(el, ast.Call) and isinstance(el.func, ast.Name))
            elif (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == 'append'
                and node.args
                and isinstance(node.args[0], ast.Call)
                and isinstance(node.args[0].func, ast.Name)
            ):
                names.append(node.args[0].func.id)
        return names
    raise ValueError(f'Unsupported stage factory AST in {function}')


# Explanations are editorial; implementation paths and versions are checked at build time.
NODE_SEEDS = [
 ('media','Media & acquisition','Input','LIVE','ingest/stage.py','Bring a video into the system.', 'The ingest stage resolves media and prepares local assets. Authenticated acquisition stays in the existing local-worker boundary.', ['URL or local media'],['media path','media hash'],['FFmpeg','yt-dlp'], 'Media may still require an authenticated local session.'),
 ('asr','Speech to words','Speech','LIVE','asr/stage.py','Turn speech into words with timestamps.', 'WhisperX reuses faster-whisper recognition and forced alignment. Silero handles voice activity; cached ASR is reused.', ['media audio'],['timed words','transcript'],['WhisperX','faster-whisper','Silero VAD'], 'Recognition errors remain possible; timestamps are evidence, not perfect ground truth.'),
 ('story','Story context','Speech','LIVE','source_analysis/story.py','Describe how the speech develops into a story.', 'Transcript-backed semantic units identify hooks, setup, explanation and payoff. Cheap clipping evidence uses deterministic rules; source analysis may use a configured semantic LLM with an explicit fallback.', ['timed transcript','speaker turns'],['semantic units','story roles'],[], 'A predicted hook or payoff remains evidence, not a guaranteed editorial truth.'),
 ('speakers','Who is speaking?','Speech','LIVE','diarize/stage.py','Group speech by speaker.', 'CAM++ embeddings on speech windows are clustered and mapped back to word-level speaker labels.', ['audio','timed words'],['speaker turns','speaker embeddings'],['CAM++'], 'Speaker IDs are local labels, not real-world identity.'),
 ('audio','Audio evidence','Audio','LIVE','events/stage.py','Describe what can be heard beyond words.', 'The events stage combines signal features and PANNs AudioSet evidence. Probabilities are not automatically verified sound identities.', ['audio'],['audio curves','class probabilities'],['PANNs','librosa'], 'A loud consonant or drum can resemble an effect.'),
 ('scenes','Shots & scene boundaries','Vision','LIVE','candidates/stage.py','Find where the picture changes.', 'Scene boundaries support candidate generation and sparse visual sampling. Source analysis reuses cached scenes when available.', ['video frames'],['scene boundaries'],['PySceneDetect'], 'A cut does not prove a new location or inserted footage.'),
 ('text','Text & captions','Vision','LIVE','source_analysis/stage.py','Find visible text and its placement.', 'RapidOCR observations are grouped into tracks with geometry and role evidence. Caption ownership can remain uncertain.', ['sampled frames'],['OCR boxes','text tracks'],['RapidOCR','OpenCV'], 'Broadcast lower-thirds may look like editor captions.'),
 ('layout','Frame & layout','Vision','IMPLEMENTED','source_analysis/core.py','Describe how the screen is arranged.', 'Normalized geometry and visual observations support layout signatures. A split layout does not itself establish visual provenance.', ['frames','face boxes','text boxes'],['layout observations'],['OpenCV'], 'Weak seams and end cards can confuse split detection.'),
 ('motion','Motion intelligence','Vision','EXPERIMENTAL','reverse_edit/motion_intelligence_v1.py','Separate punches, zooms and reframes from cuts.', 'Robust feature transforms and temporal trajectories describe scale, translation and subject tracking. Cuts remain transitions.', ['sampled frames','geometry'],['motion events','transforms'],['OpenCV'], 'Source-native versus editorial origin requires trustworthy comparison.'),
 ('sound','Sound design','Audio','EXPERIMENTAL','reverse_edit/sound_design_v1.py','Describe music beds and meaningful sound accents.', 'Transient shape, spectral features and existing class evidence support bounded sound candidates, kept separate from continuous beds.', ['audio curves','class probabilities'],['music beds','sound events'],['librosa'], 'Fine SFX subtype and audio origin may remain unknown.'),
 ('matching','Source matching','Evidence','LIVE','video_intelligence/automated/matching_v2.py','Find the original passage behind an edited clip.', 'ASR-first retrieval chooses bounded source windows before word, vocal, raw-audio and selective visual verification. Text alone cannot establish EXACT.', ['timed words','source signatures'],['candidate windows','pair evidence'],[], 'PROBABLE is not a verified EXACT pair; incomplete catalogs limit conclusions.'),
 ('identity','Regional visual identity','Evidence','FAILED','reverse_edit/regional_source_provenance_v1.py','Test which visible region comes from the source.', 'An experimental local cascade uses perceptual signatures and ORB/RANSAC near aligned source times. It is not promoted into canonical production.', ['aligned frames','panel regions'],['experimental provenance tracks'],['OpenCV','ORB','RANSAC'], 'The held-out experiment abstained on all 19 reviewed cases. This path failed its adoption gate.'),
 ('multimodal','Multimodal evidence','Evidence','IMPLEMENTED','reverse_edit/multimodal_v2.py','Put observations from different senses on one timeline.', 'Incremental Analyzer v2 combines cached transcript, audio, visual and source evidence into ReferenceDNA v2 and a MultimodalEditingTimeline. This existing descriptive DNA is not the future Editing DNA learning layer.', ['cached transcript','audio evidence','visual grammar','source evidence'],['ReferenceDNA v2','multimodal timeline'],[], 'Coverage and UNKNOWN remain explicit; this is not a new detector or an automatic learning decision.'),
 ('fusion','Temporal fusion','Evidence','IMPLEMENTED','reverse_edit/temporal_fusion.py','Combine small observations into meaningful regions.', 'Evidence continuity combines related detections while retaining child evidence and uncertainty. Temporal proximity alone is insufficient.', ['layout','text','audio','motion'],['editing regions'],[], 'Fusion cannot repair missing visual evidence by guessing.'),
 ('canonical','Canonical timeline','Evidence','IMPLEMENTED','reverse_edit/human_timeline_calibration_v1.py','Keep one coherent account of the edit.', 'Canonical v1.1 keeps layout, provenance, captions, audio, motion and narrative operations as independent coexisting dimensions.', ['fused regions','calibration rules'],['canonical states'],[], 'Visual-evidence candidates failed independent promotion; v1.1 remains the safe baseline.'),
 ('reverse','Reverse engineering','Evidence','LIVE','reverse_edit/reference_video.py','Explain what the editor retained, removed or moved.', 'Verified source/edit alignment supports narrative span operations, independently of any inserted visual overlays.', ['source alignment','reference evidence'],['KEEP / REMOVE / MOVE'],[], 'Unknown gaps must not become verified source removals.'),
 ('review','Teach IDEOGEN','Learning','IMPLEMENTED','video_intelligence/calibration.py','Let a person check what the system understood.', 'Append-only observation reviews preserve prediction hashes and versioned identities. Correct, partial, wrong and unverifiable remain distinct.', ['frozen observations'],['human reviews','quality reports'],[], 'An aggregate review does not independently verify every subfield.'),
 ('profiles','Validated style profiles','Learning','EXPERIMENTAL','video_intelligence/style_learning.py','Turn supported observations into conservative style preferences.', 'Population-scoped profiles and learned template contracts retain confirmation states. Unreviewed geometry is preview-only, not a hard CREATE instruction.', ['confirmed observations','source facts'],['style profile','template preferences'],[], 'Broad Editing DNA has not started. Learned CREATE styles require confirmation.'),
 ('planning','Clip & edit planning','Editing','LIVE','retention_edit_production.py','Choose an edit structure while protecting the story.', 'Existing candidate, scoring, retention and speech-cleanup stages feed safe execution; this is separate from observational analysis.', ['candidates','transcript','story evidence'],['safe edit plan'],[], 'Planning has its own safety gates; experiments cannot bypass them.'),
 ('timeline','EditTimeline','Editing','IMPLEMENTED','edit_timeline.py','Describe what should be rendered in a structured timeline.', 'Renderer-neutral timeline contracts carry edit decisions and geometry. This executable plan differs from the observational canonical timeline.', ['edit plan','presentation settings'],['EditTimeline'],[], 'A descriptive detected operation is not automatically an executable instruction.'),
 ('camera','Face-aware framing','Editing','LIVE','camera/stage.py','Keep the intended subject in frame.', 'The camera stage produces framing decisions using existing tracking evidence for the output viewport.', ['source frames','speaker evidence'],['camera track'],['OpenCV'], 'Weak or occluded faces require conservative fallbacks.'),
 ('render','Renderer','Editing','LIVE','render/stage.py','Turn approved instructions into a video.', 'The existing rendering stage executes the current edit/framing/caption pipeline. System Lab never invokes it.', ['safe instructions','media','camera track'],['rendered clips'],['FFmpeg'], 'Rendering costs time and storage; no render is launched from this workspace.'),
 ('registry','Persistent evidence','Storage','IMPLEMENTED','dataset_factory/registry.py','Keep evidence, reviews and references portable.', 'The Dataset Registry persists canonical metadata and references to artifacts. Content hashes separate identity from a provider URL.', ['metadata','artifact references'],['persistent records'],[], 'A registered file still needs integrity verification; existence is not enough.'),
]

EDGE_SEEDS = [
 ('media','asr','Audio → words',['audio path','media hash'],'Audio → timed transcript'),
 ('asr','story','Transcript context',['timed segments','word evidence'],'Story roles build on existing words without another ASR model'),
 ('story','planning','Semantic units',['story role','time span','evidence'],'Clipping evidence and cached source semantics inform the existing planner'),
 ('text','multimodal','Visual observations',['text geometry','role evidence'],'Existing Analyzer v2 consumes cached observational evidence'),
 ('audio','multimodal','Audio observations',['curves','audio regions'],'Sound evidence can coexist with speech and visuals'),
 ('multimodal','fusion','Versioned observational tracks',['ReferenceDNA v2','multimodal timeline'],'Fusion works above cached predictions without overwriting them'),
 ('asr','speakers','Timed speech',['word','start_ms','end_ms'],'Speaker labels attach to recognized words'),
 ('media','audio','Audio signal',['samples','sample_rate'],'The same media can be analyzed without transcribing again'),
 ('media','scenes','Frames',['media path','duration'],'Sparse visual sampling starts from known media'),
 ('scenes','text','Representative frames',['timestamp_ms','frame identity'],'Text detection works on selected frames'),
 ('scenes','layout','Frame structure',['timestamp_ms','content bbox'],'Layout describes arrangement, not origin'),
 ('scenes','motion','Temporal visual evidence',['frame pair','scene boundaries'],'Motion estimation needs continuity, not pixel differences alone'),
 ('asr','matching','Timed transcript',['word','start_ms','end_ms'],'Cheap transcript retrieval narrows expensive verification'),
 ('audio','matching','Audio signatures',['spectral signature','time_ms'],'Independent audio can corroborate text'),
 ('matching','identity','Aligned source window',['source_id','start_ms','end_ms'],'Experimental regional checks use local source timing'),
 ('text','fusion','Text tracks',['bbox','role','observed intervals'],'Phrases can become one caption style track'),
 ('layout','fusion','Layout observations',['layout','confidence','evidence_refs'],'Independent visual layout evidence enters fusion'),
 ('motion','fusion','Semantic motion',['type','start_ms','end_ms'],'Cuts remain separate from camera/editorial motion'),
 ('audio','sound','Acoustic evidence',['RMS','spectral flux','class evidence'],'A sound needs acoustic evidence before visual correlation'),
 ('sound','fusion','Audio regions & events',['type','start_ms','end_ms'],'Continuous music beds coexist with discrete SFX'),
 ('fusion','canonical','Fused evidence',['regions','child evidence','uncertainty'],'Canonical states reconcile meaningful dimensions'),
 ('matching','reverse','Source alignment',['source spans','reference spans','verification'],'Narrative operations need verified alignment'),
 ('reverse','canonical','Narrative operations',['KEEP','REMOVE','MOVE'],'Retained speech can coexist with replaced visuals'),
 ('canonical','review','Frozen observations',['observation_id','prediction hash','time range'],'A human reviews semantic decisions, not every raw sample'),
 ('review','profiles','Validated evidence',['verdict','correction','review lineage'],'Only confirmed/supportable evidence may become preferences'),
 ('asr','planning','Story evidence',['transcript','timing'],'CREATE planning reuses speech evidence'),
 ('planning','timeline','Execution structure',['source spans','join boundaries','preferences'],'Plans must stay within the canonical execution contract'),
 ('timeline','render','Render instructions',['canvas','tracks','timing'],'Conceptual contract connection; adapters preserve existing execution'),
 ('camera','render','Viewport trajectory',['time_ms','crop bbox'],'Framing is applied by the existing renderer'),
 ('canonical','registry','Artifact references',['artifact hash','schema version'],'Analysis evidence persists independently of this explorer'),
 ('review','registry','Append-only reviews',['review_id','observation_id','verdict'],'Original predictions and review history survive'),
]

PIPELINE_SEEDS = [
 ('speech','Speech to transcript','From sound to words you can locate in time.',['media','asr','speakers'],['Audio enters as a continuous signal.','Speech recognition produces words; alignment anchors them to time.','Speaker embeddings group turns without identifying a real person.'],['Waveform','Chunks','Timed words','Speaker turns']),
 ('vision','Text & visual structure','From sampled frames to understandable visual evidence.',['media','scenes','text','layout','fusion'],['Known media supplies frames, not a new download.','Shot boundaries guide sparse sampling.','OCR finds text regions and geometry.','Layout describes how visual regions share the screen.','Fusion keeps coherent tracks and child evidence.'],['Frames','Regions','Text boxes','Text tracks']),
 ('motion','Motion, explained','Why a zoom is different from a cut.',['scenes','motion','fusion','canonical'],['Choose neighboring frames around meaningful visual events.','Feature correspondences estimate scale and translation.','Temporal fusion retains semantic events instead of every transform.','The canonical timeline keeps motion independent from layout.'],['Sample','Feature points','Transform','Motion event']),
 ('matching','Find the original source','Retrieval first. Independent verification second.',['asr','matching','reverse','canonical'],['Reuse the reference transcript and source transcripts.','Search cheap source windows, then verify a bounded shortlist with words and audio.','Verified alignment supports retained, removed and moved passages.','Visual replacement is a separate dimension; a source pair does not prove every pixel is original.'],['Reference words','Top windows','Alignment','Verified evidence']),
 ('audio','Understand the soundtrack','Continuous beds and individual accents are different things.',['media','audio','sound','fusion'],['Reuse audio from the cached media.','Measure energy, spectral change and existing class probabilities.','Distinguish music beds from transient sound candidates.','Join supported continuity; preserve discrete effects.'],['Waveform','Spectrum','Candidates','Bed + events']),
 ('create','From decisions to a video','An observation is not a renderer command.',['planning','timeline','camera','render'],['Existing planning protects the story and safe source spans.','Structured instructions express an edit without copying a reference asset.','Framing follows the intended subject using available evidence.','The existing renderer executes approved instructions. This explainer launches nothing.'],['Decisions','Timeline','Viewport','Render']),
]

FEATURE_SEEDS = [
 ('words','Word timestamps','asr','matching','intervals','Each recognized word has a place in time.','Timed token intervals support retrieval and alignment.','word: hello · 120–480 ms'),
 ('speakers','Speaker embeddings','speakers','planning','embedding','A compact voice description helps group speakers.','A vector used for speaker similarity, not a person identity.','Vector dimensions hidden'),
 ('scenes','Scene boundaries','scenes','fusion','events','Times where a shot may change.','Boundary candidates are evidence, not semantic scene truth.','Cut candidate at 8.20 s'),
 ('boxes','OCR boxes','text','fusion','bbox','Where visible text sits on the picture.','Normalized x, y, width and height independent of resolution.','[0.18, 0.62, 0.64, 0.09]'),
 ('flow','Optical flow','motion','fusion','vectors','How image points move between frames.','Sparse trajectories support temporal geometric estimates.','Illustrative point displacements'),
 ('scale','Scale delta','motion','fusion','series','How much the same visual content grows or shrinks.','A robust transform scale trajectory supports punch/zoom evidence.','1.00 → 1.14'),
 ('translation','Translation delta','motion','fusion','series','How far the frame shifts sideways or vertically.','Normalized transform translation does not by itself prove editorial motion.','x +0.08'),
 ('flux','Spectral flux','audio','sound','series','How quickly the sound spectrum changes.','Positive spectral change helps find acoustic onsets.','Relative feature units'),
 ('rms','RMS energy','audio','sound','series','A short-time measure of signal strength.','Root mean square amplitude; loudness alone does not establish an impact.','Normalized curve'),
 ('music','Music probability','audio','sound','series','Model evidence that a sound window includes music.','A class probability is not calibrated detector correctness.','Probability in [0, 1]'),
 ('similarity','Source similarity','identity','fusion','scalar','Evidence that a region resembles known source footage.','Similarity needs geometric and temporal support before provenance attribution.','UNKNOWN is a valid result'),
 ('visual','Visual fingerprint','identity','fusion','embedding','A compact visual signature for comparing pictures.','Perceptual/copy evidence differs from general semantic embeddings.','Signature, not a stored frame'),
 ('faces','Face positions','layout','camera','bbox','Where a detected face appears in the frame.','Normalized face boxes support framing; not face recognition.','[0.40, 0.18, 0.20, 0.24]'),
 ('layout','Layout state','layout','canonical','intervals','How panels share the screen over time.','Structural layout is independent from provenance and semantic role.','Top/bottom split'),
 ('provenance','Visual provenance','identity','canonical','intervals','Where the visible pixels came from.','SOURCE_MATCH, INSERTED_VISUAL or UNKNOWN in experimental evidence.','Panel attribution'),
 ('confidence','Observation confidence','fusion','review','scalar','How strongly a method supports its own observation.','Confidence is method-specific and must be checked against human judgments.','Not a universal accuracy score'),
 ('hash','Content hash','media','registry','scalar','A stable identity for exact file bytes.','SHA-256 detects content changes; it is not perceptual similarity.','64 hexadecimal characters'),
 ('source-spans','Source alignment spans','matching','reverse','intervals','Where an edited passage sits in the original.','Reference-time to source-time correspondence can be non-contiguous.','Edit 0–5 s → source 120–125 s'),
 ('inliers','RANSAC inlier ratio','identity','fusion','scalar','How many feature matches agree on one transformation.','Geometric consistency is useful but cannot alone resolve all provenance.','Inliers / candidate correspondences'),
 ('beats','Editorial beat timing','sound','fusion','events','How a sound accent lines up with an edit.','Temporal associations preserve individual event IDs and deltas.','Impact +18 ms from cut'),
]

GLOSSARY = [
 ('provenance','Provenance','Where visible or audible content came from.','Attribution of a region or segment to a source.','Separates source-native footage from candidate inserts.'),
 ('canonical','Canonical','The shared representation other parts can rely on.','A versioned authoritative projection with defined invariants.','The canonical timeline keeps independent evidence dimensions coherent.'),
 ('embedding','Embedding','A compact list of numbers describing something.','A learned vector whose distance represents model-specific similarity.','Speaker embeddings group voices; semantic similarity is not copy proof.'),
 ('faiss','FAISS','A tool for finding nearby vectors quickly.','An approximate/exact vector similarity search library.','A research option for stronger retrieval, not an active regional-provenance implementation.'),
 ('orb','ORB','A fast way to find repeatable visual points.','Oriented FAST keypoints with rotated BRIEF descriptors.','Local features test crop/scale-tolerant source similarity.'),
 ('ransac','RANSAC','Find the agreement hidden among noisy matches.','Robust model estimation using random samples and inlier consensus.','Checks whether feature points support one plausible transform.'),
 ('temporal-alignment','Temporal alignment','Line up moments that belong together.','Estimate correspondence between two time axes.','Connects edited words/audio to source passages.'),
 ('temporal-segment-matching','Temporal segment matching','Match short stretches rather than whole videos.','Retrieve and verify bounded temporal windows.','ASR-first matching avoids aligning every full source.'),
 ('source-attribution','Source attribution','Identify the original behind an edit.','Evidence-supported association to source media.','EXACT and PROBABLE are deliberately different.'),
 ('split-screen-source-attribution','Split-screen source attribution','Check where each panel came from.','Regional rather than whole-canvas provenance estimation.','Two source-native panels must not automatically become B-roll.'),
 ('holdout','Holdout','Examples kept aside until a method is fixed.','Evaluation data excluded from current calibration.','Regional provenance reports held-out results and historical exposure limitations.'),
 ('precision','Precision','Of accepted predictions, how many were right?','True positives divided by predicted positives under a defined labeling policy.','Review correctness excludes unverifiable labels; denominators matter.'),
 ('recall','Recall','How many real cases did the method find?','True positives divided by all labeled positives.','No recall is claimed without sufficient ground truth.'),
 ('false-positive','False positive','A confident detection that should not have happened.','A predicted positive on a labeled negative.','False inserted visuals are more dangerous than an honest UNKNOWN.'),
 ('confidence','Confidence','How strongly this method supports a result.','A method-specific score, not necessarily a calibrated probability.','Human review checks whether high confidence actually means correctness.'),
 ('feature','Feature','A measurable clue.','A scalar, vector, region or temporal observation consumed by a method.','Scale, spectral flux and OCR geometry are different kinds of clues.'),
 ('model','Model','A learned mapping from inputs to predictions.','Parameterized inference learned from training data.','Whisper recognition differs from deterministic geometry rules.'),
 ('inference','Inference','Using a model to make a prediction.','Forward execution with fixed learned parameters.','System Lab performs no model inference.'),
 ('asr','ASR','Turn speech into text.','Automatic speech recognition.','Existing WhisperX artifacts supply words and timing.'),
 ('ocr','OCR','Read text visible in an image.','Optical character recognition.','RapidOCR gives text and geometry; ownership needs extra evidence.'),
 ('optical-flow','Optical flow','How visual points move over time.','Apparent image motion between neighboring frames.','Motion evidence uses trajectories rather than raw pixel difference alone.'),
 ('homography','Homography','A geometric map between two views of a plane.','A projective transformation represented by a 3×3 matrix.','Local source verification may use robust geometric correspondence.'),
 ('scene-boundary','Scene boundary','A moment where a shot may change.','A temporal boundary detected from visual differences.','Internal cuts do not necessarily end an inserted-visual region.'),
 ('b-roll','B-roll','Supporting visuals shown alongside the main story.','A semantic role independent from screen layout and provenance.','A mismatch alone cannot prove B-roll.'),
 ('motion','Motion','How the frame or its contents change position or size.','Temporal geometry supporting zoom, pan, reframe or tracking.','CUT is a transition, not camera/editorial motion.'),
 ('artifact','Artifact','A saved result that can be reused.','A versioned evidence payload referenced by identity/hash.','Cached analysis prevents unnecessary expensive recomputation.'),
 ('pipeline','Pipeline','A series of steps passing results forward.','A dependency graph of stages and typed contracts.','Source analysis and CREATE are related but distinct paths.'),
 ('edit-timeline','EditTimeline','The structured instructions for an edit.','A renderer-neutral execution timeline.','Different from the observational canonical editing timeline.'),
 ('reverse-engineering','Reverse engineering','Explain what a professional editor changed.','Recover supported operations from source/edit correspondence.','KEEP, REMOVE and MOVE remain verification-aware.'),
 ('editing-dna','Editing DNA','Validated recurring editing behavior.','A future evidence-grounded learning layer, not raw detector averages.','Not started; visual evidence reliability remains a gate.'),
 ('source-native','Source-native','Already present in the original source.','Content or motion attributable to the matched original.','An alternate source camera angle is not automatically an insert.'),
 ('inserted-visual','Inserted visual','Picture content added from somewhere else.','A region not derived from the aligned source with sufficient evidence.','Experimental attribution can abstain instead of guessing.'),
 ('diarization','Diarization','Work out who spoke when.','Cluster speech windows and assign local speaker labels.','CAM++ supplies reusable voice embeddings.'),
 ('spectral-flux','Spectral flux','How quickly the sound changes in frequency content.','A measure of positive change across spectral bins.','Supports sound onset detection; not an exact SFX classifier.'),
 ('hysteresis','Hysteresis','Do not change state because of one noisy sample.','Different evidence requirements for entering and retaining a temporal state.','Layout and provenance tracks need sustained support.'),
 ('unknown','UNKNOWN','There is not enough evidence to say.','Explicit abstention instead of an unsupported positive or negative.','Unavailable evidence must never be presented as zero events.'),
 ('human-review','Human review','Check what IDEOGEN understood.','Append-only labels attached to immutable predictions.','Confirmed observations can support later learning; old reviews remain intact.'),
 ('reference-dna','ReferenceDNA','A structured description of one analyzed reference.', 'A versioned observational artifact referencing cached multimodal evidence.', 'ReferenceDNA v2 already exists. It is distinct from the future Editing DNA pattern-learning stage.'),
 ('fingerprint','Fingerprint','A small signature for comparing media.','A content/version-addressed perceptual or acoustic representation.','Cheap comparisons precede local feature verification.'),
]


def build(root=ROOT):
    workspace = read_json(root, 'docs/system_lab_experiment_workspace_v1.json')
    nodes = []
    for id, name, category, status, path, simple, technical, inputs, outputs, tech, limit in NODE_SEEDS:
        proof = evidence(root, P + path)
        nodes.append(dict(id=id, name=name, category=category, status=status, implemented=True,
            production=status == 'LIVE', description_simple=simple, description_technical=technical,
            version=proof['version'] or 'File hash pinned; no module version declared', implementation_files=[proof],
            inputs=inputs, outputs=outputs, technologies=tech, limitations=[limit],
            implementation_id=f'ideogen.{id}', compatible_input_contract=inputs, compatible_output_contract=outputs,
            consumers=[], features=[], experiment_refs=[], glossary_refs=[]))
    ids = {n['id'] for n in nodes}
    edges = []
    for a,b,name,fields,explanation in EDGE_SEEDS:
        assert a in ids and b in ids
        edges.append(dict(id=f'{a}-{b}',source=a,target=b,name=name,fields=fields,explanation=explanation,
            relationship='experimental' if 'identity' in (a,b) else 'data_contract',
            evidence=[next(n['implementation_files'][0] for n in nodes if n['id']==b)]))
    features = [dict(id=id,name=name,produced_by=producer,used_by=[consumer],shape=shape,
        description_simple=simple,description_technical=technical,example=example,
        example_kind='Illustration, not live telemetry',status='EXPERIMENTAL' if producer=='identity' else next(n['status'] for n in nodes if n['id']==producer),
        evidence=next(n['implementation_files'] for n in nodes if n['id']==producer))
        for id,name,producer,consumer,shape,simple,technical,example in FEATURE_SEEDS]
    for n in nodes:
        n['consumers']=[e['target'] for e in edges if e['source']==n['id']]
        n['features']=[f['id'] for f in features if f['produced_by']==n['id'] or n['id'] in f['used_by']]
        n['glossary_refs']=[g[0] for g in GLOSSARY if g[0] in (n['id'],n['name'].lower().replace(' ','-'))][:3]
    technologies=[]
    tech_seeds=[
        ('WhisperX','Speech','LIVE','asr/stage.py','whisperx','Forced alignment and recognition wrapper','CPU / GPU'),
        ('faster-whisper','Speech','IMPLEMENTED','models/specs.py','faster-whisper','Recognition backend through WhisperX','CPU / GPU'),
        ('Silero VAD','Speech','IMPLEMENTED','asr/stage.py','silero','Voice activity for ASR','CPU'),
        ('CAM++','Speech','LIVE','diarize/stage.py','CAMPPLUS','Speaker embeddings and clustering','CPU / GPU'),
        ('PANNs','Audio','LIVE','events/panns_channel.py','panns','AudioSet class evidence','CPU / GPU'),
        ('librosa','Audio','IMPLEMENTED','events/dsp.py','librosa','Signal features for sound analysis','CPU'),
        ('OpenCV','Vision','IMPLEMENTED','reverse_edit/visual_alignment.py','cv2','Visual descriptors and robust transforms','CPU'),
        ('ORB','Vision','EXPERIMENTAL','reverse_edit/visual_alignment.py','ORB','Local visual feature correspondence','CPU'),
        ('RANSAC','Vision','EXPERIMENTAL','reverse_edit/visual_alignment.py','RANSAC','Geometric verification of correspondences','CPU'),
        ('RapidOCR','Vision','LIVE','source_analysis/stage.py','RapidOCR','Text detection and recognition using ONNX','CPU / GPU'),
        ('PySceneDetect','Vision','LIVE','candidates/stage.py','scenedetect','Shot boundary detection','CPU'),
        ('FFmpeg','Media','LIVE','render/stage.py','ffmpeg','Media decoding and rendering','CPU / optional hardware'),
        ('yt-dlp','Acquisition','IMPLEMENTED','ingest/ytdlp.py','yt-dlp','Media acquisition; authentication remains local when needed','CPU / network'),
    ]
    for name,cat,status,path,needle,purpose,cost in tech_seeds:
        proof=evidence(root,P+path)
        text=(root/P/path).read_text(encoding='utf-8')
        proof['line']=next(i+1 for i,line in enumerate(text.splitlines()) if needle.lower() in line.lower())
        technologies.append(dict(id=name.lower().replace(' ','-').replace('+','plus'),name=name,category=cat,status=status,
            purpose=purpose,use=purpose,cost=cost,evidence=[proof],notes='Code-backed use. Availability of weights/hardware is not tested by this snapshot.',competitor='See related technologies; no automatic replacement.',could_help=purpose))
    old=read_json(root,'docs/technology_registry_v1.json')
    for t in old['technologies']:
        technologies.append(dict(id=t['id'],name=t['name'],category=', '.join(t['category']),
            status='REJECTED' if t['status'].startswith('reject') else 'RESEARCH',purpose=t['purpose'],use='Recorded research recommendation; not proof of production integration.',
            cost=t.get('gpu_requirements',{}).get('level','Unknown'),evidence=[evidence(root,'docs/technology_registry_v1.json')],
            notes=' '.join(t.get('decision_notes',[])[:2]),competitor=', '.join(t.get('do_not_reuse',[])[:1]) or 'Not established',could_help=', '.join(t.get('reuse',[])[:3]),recommendation=t['status']))
    research_doc='docs/ideogen_research_synthesis_audit_v1.md'
    text=(root/research_doc).read_text(encoding='utf-8')
    for name in ['Demucs','TransNetV2','AutoShot','PaddleOCR','docTR','Qwen','Gemini','FAISS','DINOv2','CLIP','SigLIP','LightGlue','LoFTR','YOLO','Qdrant','SSCD','Chromaprint','PDQ']:
        matches=[]
        for path in [research_doc,'docs/analyzer_multimodal_v2.md','docs/regional_source_provenance_v1.md','docs/media_fingerprint_temporal_fusion_v1.md']:
            if (root/path).exists() and name.lower() in (root/path).read_text(encoding='utf-8').lower(): matches.append(evidence(root,path))
        if matches:
            technologies.append(dict(id=name.lower(),name=name,category='Research',status='RESEARCH',purpose='Alternative method discussed in saved research.',use='Research mention only; not certified as an active pipeline dependency.',cost='Not benchmarked here',evidence=matches[:2],notes='Inspect the referenced audit before adoption. A mention is not integration.',competitor='Not established',could_help='Candidate for a controlled benchmark, not node swapping.'))
    experiments=[]
    special={
        'regional_source_provenance_v1':('FAILED','Regional source provenance','Attribute source versus inserted pixels with a cheap local cascade.','pHash, ORB, RANSAC, bounded source timing','Reviewed Double Coverage + Gold holdout','0/19 held-out agreement; 19 abstentions. No material improvement.','Stay experimental. Better visual retrieval is needed before canonical integration.'),
        'visual_evidence_repair_v1':('FAILED','Visual evidence repair','Repair layout, caption continuity and provenance without new models.','Cached evidence, temporal rules, independent revalidation','Frozen reviewed calibration and holdout references','Promotion gate failed; caption placement and provenance regressed.','Canonical v1.1 remains in place; do not stack more heuristics.'),
        'source_matching_v2':('ADOPTED','ASR-first source matching','Reduce expensive verification using transcript windows.','Lexical retrieval, ordered words, vocal/audio cascade','Double Coverage, 32 source catalog','Historical snapshot: 9 EXACT, 139 PROBABLE, 31 NO_MATCH.','Existing engine imports matching_v2; PROBABLE is not EXACT.'),
        'human_validation_calibration_v1':('ADOPTED','Human calibration → canonical v1.1','Use saved judgments for conservative projection fixes.','Append-only labels, modality metrics, deterministic projection','12 frozen professional references','157 canonical observations reviewed in the saved report.','Keep uncertainty; visual categories remain weaker than source edits/music.'),
        'reference_style_learning_v1':('PARKED','Reference style → CREATE bridge','Transfer supported presentation grammar to new clips.','Population profiles, normalized geometry, template contracts','Double Coverage and regression references','Normal CREATE activation remains review-gated.','Do not turn unreviewed geometry into hard instructions.'),
        'canonical_editing_timeline_v1':('SUPERSEDED','Canonical editing timeline v1.0','Separate independent layout/provenance/semantic dimensions.','Deterministic track reconciliation','Bounded cached reference set','v1.1 human calibration is the current safe projection.','Original observations and reviews remain readable.'),
    }
    summary_names=('benchmark.json','holdout_results.json','independent_revalidation.json','runtime.json','technology_audit.json','live_after.json')
    # Explicit registration avoids self-referential validation logs and incidental artifact folders.
    for experiment_id in sorted(workspace['registered_legacy_experiments']):
        folder = root/'artifacts'/experiment_id
        sources=[evidence(root,str(p.relative_to(root))) for name in summary_names if (p:=folder/name).is_file() and p.stat().st_size<2_000_000]
        doc=f'docs/{folder.name}.md'
        if (root/doc).is_file(): sources.append(evidence(root,doc))
        if not sources:
            if folder.name in workspace.get('historical_only', {}):
                historical=dict(workspace['historical_only'][folder.name])
                historical.update(evidence=[evidence(root,'docs/system_lab_experiment_workspace_v1.json')],
                    lesson='Historical registry entry; no stable current benchmark artifact normalized. '+historical['lesson'])
                experiments.append(historical)
            continue
        status,name,goal,methods,dataset,result,lesson=special.get(folder.name,('EXPERIMENTAL',folder.name.replace('_',' ').capitalize(),'Inspect the saved experiment evidence and bounded benchmarks.','See linked implementation/audit; not inferred from a folder name.','Not normalized in this snapshot','Evidence available; adoption decision not established.','A successful test file alone does not prove production adoption.'))
        metrics=[]
        if folder.name=='regional_source_provenance_v1':
            r=read_json(root,str((folder/'holdout_results.json').relative_to(root)))['metrics']
            metrics=[dict(label='Held-out agreement',value=f"{r['agreement']['numerator']}/{r['agreement']['denominator']}"),dict(label='Abstentions',value=str(r['abstentions'])),dict(label='False inserted',value=f"{r['false_inserted_visual_rate']['numerator']}/{r['false_inserted_visual_rate']['denominator']}")]
        if folder.name=='source_matching_v2':
            r=read_json(root,str((folder/'live_after.json').relative_to(root)))
            metrics=[dict(label=k.replace('_SOURCE',''),value=str(v)) for k,v in r['counts'].items()]
        experiments.append(dict(id=folder.name,name=name,version=folder.name.rsplit('_',1)[-1],status=status,goal=goal,methods=methods,dataset=dataset,result=result,lesson=lesson,metrics=metrics,evidence=sources,runtime='See the pinned runtime artifact; not live telemetry.'))
    for n in nodes:
        refs={'identity':['regional_source_provenance_v1'],'matching':['source_matching_v2'],'canonical':['canonical_editing_timeline_v1','human_validation_calibration_v1'],'review':['human_validation_calibration_v1'],'profiles':['reference_style_learning_v1'],'motion':['motion_sound_design_intelligence_v1'],'sound':['motion_sound_design_intelligence_v1'],'fusion':['media_fingerprint_temporal_fusion_v1'],'multimodal':['analyzer_multimodal_v2']}.get(n['id'],[])
        n['experiment_refs']=[r for r in refs if any(e['id']==r for e in experiments)]
    glossary=[dict(id=id,name=name,simple=simple,technical=technical,use=use) for id,name,simple,technical,use in GLOSSARY]
    pipelines=[dict(id=id,name=name,description=desc,nodes=path,steps=steps,visual_steps=visual) for id,name,desc,path,steps,visual in PIPELINE_SEEDS]
    experiments.extend(provenance_experiments(root, workspace))
    for tech in technologies:
        tech['learning'] = workspace['learning'].get(tech['id'])
        if tech['id'] == 'sscd':
            tech.update(status='RESEARCH', purpose='Copy-oriented visual descriptors; proposed regional source retrieval.', use='Research candidate only. E2 recorded NOT_RUN; no weights or inference added.')
    result = dict(schema_version='system_lab_v1',source_git_head=None,
        snapshot_kind='Repository evidence, not live pipeline telemetry',nodes=nodes,edges=edges,pipelines=pipelines,
        technologies=technologies,experiments=experiments,features=features,glossary=glossary,
        stage_registration={'clipping':stages(root,'_stages'),'research':stages(root,'_research_stages'),'evidence':evidence(root,'backend/server.py')},
        research_crosswalk=workspace['research_crosswalk'],
        evolution=[dict(name='Editing DNA',status='PLANNED',description='Blocked on trustworthy visual evidence and validation. No learning run starts here.'),dict(name='Long-form intelligence',status='RESEARCH',description='A future extension of current media/evidence contracts, not a shipped product path.'),dict(name='Sports intelligence',status='RESEARCH',description='Player/ball tracking, scoreboard OCR, replay detection and sports graphics need separate datasets and benchmarks.')])
    # Identity belongs to the actual content, not an unrelated commit at HEAD.
    result['source_content_sha256'] = hashlib.sha256(json.dumps(result, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    return result


def provenance_experiments(root, workspace):
    base='artifacts/regional_visual_provenance_v1/'
    metrics=read_json(root,base+'metrics.json')['methods']['C_prior_orb_ransac']['overall']
    runtime=read_json(root,base+'runtime.json')
    proofs=[evidence(root,base+n) for n in ['metrics.json','runtime.json','benchmark_manifest.json','model_audit.json']]
    candidate=workspace['research_candidate']
    shared=dict(version='v1', metrics=[], runtime='UNKNOWN', evidence=proofs,
        baseline=candidate['baseline'], candidate=candidate['candidate'], verifier=candidate['verifier'],
        truth_version='E2 historical controls: 5 source labels / 40 queries; not independent regional truth',
        coverage='40 queries · 5 labeled · 35 unlabeled',
        measurements={'Top-1 retrieval recall':None,'Top-5 retrieval recall':None,'Verified precision':metrics['source_attribution_precision']['value'],
            'Verified recall':metrics['source_attribution_recall'],'Abstention':metrics['abstention_rate']['value'],
            'Runtime ms/query':runtime['methods']['C_prior_orb_ransac']['mean_query_ms'],'VRAM':None},
        flow=['Edited region','Temporal prior','ORB retrieval','RANSAC verification','Regional hypothesis'],
        explanation='Retrieval proposes candidates. Local/geometric verification proves correspondence.',
        limitation='Only recorded support is attributable; whole-region and inserted provenance can remain UNKNOWN.')
    baseline=dict(shared,id='regional_visual_provenance_v1',name='Regional Visual Provenance E2',status='EXPERIMENTAL',
        goal='Compare cheap retrieval and geometry on frozen regional queries.',methods='Temporal prior → ORB → RANSAC',
        dataset='E2 · 40 regional queries / 6 references',result='CONTINUE_EXPERIMENT · insufficient truth for false-source safety.',
        lesson='Do not promote; unknown precision/recall is not zero and not a demonstrated gain.')
    proposal=dict(shared,id=candidate['id'],name=candidate['name'],status='NOT_TESTED',goal=candidate['goal'],
        methods='SSCD embedding → FAISS top-K → ORB / RANSAC',dataset=candidate['dataset'],truth_version=candidate['truth_version'],
        coverage='UNKNOWN · no benchmark execution',result='NOT TESTED',lesson='Freeze scoped truth before testing. No download, inference or promotion.',
        measurements={k:None for k in shared['measurements']},flow=candidate['flow'],
        evidence=[evidence(root,'docs/system_lab_experiment_workspace_v1.json'),*proofs[-1:]], limitation=candidate['limitation'])
    return [baseline,proposal]


def write_snapshot(root=ROOT):
    result=build(root)
    out=root/'artifacts/system_lab_v1';out.mkdir(parents=True,exist_ok=True)
    targets={'architecture_snapshot.json':{k:result[k] for k in ['schema_version','source_git_head','source_content_sha256','nodes','edges','pipelines','stage_registration','evolution']},**{f'{k}_snapshot.json':result[k] for k in ['technologies','experiments','features','glossary']}}
    targets['../../app/src/generated/systemLabRegistry.json']=result
    for path,value in targets.items():
        file = out / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.parse_args()
    result=write_snapshot()
    print(json.dumps({k:len(result[k]) for k in ['nodes','edges','pipelines','technologies','experiments','features','glossary']}))
