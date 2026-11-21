"""Isolated backup execution: no Azure transfer, analysis or live Dataset writes."""
import hashlib
import json
from pathlib import Path
import sqlite3

import pytest
from test_portability_v1 import workspace

from ideogen_pipeline.dataset_factory import backup_v2 as b
from ideogen_pipeline.dataset_factory import portability as p
from ideogen_pipeline.dataset_factory.object_store import LocalObjectStore, azure_configuration, artifact_key
from ideogen_pipeline.dataset_factory.contracts import ArtifactRef


@pytest.fixture
def prepared(workspace, tmp_path, monkeypatch):
    repo, home = workspace
    for name in ('IDEOGEN_DATASET_STORAGE_ACCOUNT','IDEOGEN_DATASET_CONTAINER','IDEOGEN_DATASET_ALLOW_UI_BACKUP','AZURE_STORAGE_ACCOUNT','AZURE_STORAGE_ACCOUNT_NAME','AZURE_STORAGE_CONTAINER','AZURE_STORAGE_CONTAINER_NAME','AZURE_BLOB_CONTAINER'):
        monkeypatch.delenv(name,raising=False)
    monkeypatch.setenv('IDEOGEN_HOME',str(home))
    root=repo/'data/dataset_registry/ideogen_dataset';old=json.loads((root/'reference_datasets/gold_v1.json').read_text())['datasets'][0]['assets'][0]['artifact_ref']['sha256']
    short=b'short fixture';digest=hashlib.sha256(short).hexdigest();path=root/'objects'/digest[:2]/digest;path.parent.mkdir(exist_ok=True);path.write_bytes(short)
    archive={'datasets':[{'dataset_id':'fixture_gold','assets':[{'role':'gold_source','original_path':'gold/source/source.mp4','artifact_ref':{'sha256':old}}, {'role':'gold_reference','original_path':'gold/manual/ref.mp4','artifact_ref':{'sha256':digest}}]}]}
    (root/'reference_datasets/gold_v1.json').write_text(json.dumps(archive))
    (home/'backup_azure_v2.json').write_text(json.dumps({'local_export_root':str(tmp_path/'ssd'),'allow_ui':True}))
    inv=p.scan({'repo':repo,'home':home},repo);m=p.prepare(inv,tmp_path/'snapshot',bundle=False)
    service=b.BackupService(repo,home)
    return service,tmp_path/'snapshot/manifest.json',m


def test_end_to_end_preview_upload_remote_verify_bounded_restore_and_history(prepared):
    service,path,original=prepared;db=service.home/'db.sqlite3';before=db.read_bytes()
    run=service.new('local',path);service.work(run['backup_id'])
    preview=service.load(run['backup_id']);assert preview['requires_upload_approval'] and preview['status']=='VALIDATING'
    assert not service.store('local').root.exists()
    result=service.work(run['backup_id'],upload=True)
    assert result['status']=='VERIFIED',result['errors']
    assert result['remote_verification']['status']=='PASSED'
    assert result['restore_verification']['status']=='PASSED' and result['restore_verification']['gold_pair']
    assert result['restore_verification']['bytes_restored']<b.MAX_RESTORE_BYTES
    assert result['restore_verification']['collections'][0]['status']=='RUNNING'
    assert db.read_bytes()==before
    restarted=b.BackupService(service.repo,service.home)
    assert restarted.projection()['latest_verified']['backup_id']==run['backup_id']
    assert restarted.projection()['history'][0]['restore_verified']
    assert b.latest_verified(service.store('local'))['backup_id']==run['backup_id']


def test_identical_remote_objects_are_reused(prepared):
    service,path,_=prepared
    first=service.new('local',path);one=service.work(first['backup_id'],upload=True);assert one['status']=='VERIFIED'
    second=service.new('local',path);two=service.work(second['backup_id'],upload=True)
    assert two['status']=='VERIFIED' and two['uploaded_objects']==0
    assert two['reused_objects']==one['object_count'] and two['reused_bytes']==one['total_bytes']


def test_restore_failure_cannot_mark_backup_verified(prepared,monkeypatch):
    service,path,_=prepared
    monkeypatch.setattr(b,'bounded_restore',lambda *args:(_ for _ in ()).throw(ValueError('secret sig=do-not-log')))
    run=service.new('local',path);result=service.work(run['backup_id'],upload=True)
    assert result['status']=='FAILED' and result['remote_verification']['status']=='PASSED'
    assert service.projection()['latest_verified'] is None
    assert 'do-not-log' not in json.dumps(result) and 'sig=' not in json.dumps(result)


def test_remote_hash_mismatch_is_rejected(prepared):
    service,path,_=prepared
    run=service.new('local',path);result=service.work(run['backup_id'],upload=True);assert result['status']=='VERIFIED'
    m=json.loads(Path(result['manifest_path']).read_text());row=m['entries'][0]
    service.store('local')._path(row['storage_key']).write_bytes(b'corrupt')
    next_run=service.new('local',path);failed=service.work(next_run['backup_id'],upload=True)
    assert failed['status']=='FAILED'


def test_zero_byte_canonical_artifact_is_not_uploaded(prepared):
    _,_,original=prepared;m=json.loads(json.dumps(original));digest='b'*64
    m['entries'].append({'root':'repo','path':'data/dataset_registry/ideogen_dataset/objects/bb/'+digest,'category':'ANALYSIS_ARTIFACT','priority':'MUST_BACKUP','sha256':hashlib.sha256(b'').hexdigest(),'size':0,'local_path':'/missing','storage_key':artifact_key(hashlib.sha256(b'').hexdigest())})
    b.reidentify(m);filtered=b.prepare_payload(m)
    assert not any(r['path'].endswith(digest) for r in filtered['entries'])
    assert filtered['problems'] and filtered['exclusions'][0]['classification']=='CANONICAL'


def test_derived_corruption_requires_retained_nonempty_media(prepared):
    service,path,m=prepared;database=service.home/'db.sqlite3';digest='c'*64
    source=next(r for r in m['entries'] if r['path'].endswith('sources_v1.jsonl'))
    media=json.loads(Path(source['local_path']).read_text())['media']
    with sqlite3.connect(database) as db:
        item={'role':'reference','state':'FAILED','media':media,'analysis_job_id':'job','artifact_refs':{'asr':ArtifactRef('artifact:sha256:'+digest,digest,'asr_v1').to_dict()}}
        db.execute('UPDATE analysis_collection_items_v1 SET document=?',(json.dumps(item),))
    primary=next(r for r in m['entries'] if r['category']=='REGISTRY_DB');p.database_snapshot(database,Path(primary['local_path']))
    primary.update(sha256=p.sha256_file(primary['local_path']),size=Path(primary['local_path']).stat().st_size);primary['storage_key']=artifact_key(primary['sha256'])
    m['problems']=[{'problem':'MISSING_REFERENCED_OBJECT','sha256':digest}];b.reidentify(m)
    good=b.prepare_payload(m);assert not good['problems'] and good['exclusions'][0]['classification']=='REGENERABLE'
    m['entries']=[r for r in m['entries'] if r['sha256']!=media['sha256']];b.reidentify(m)
    assert b.prepare_payload(m)['problems']


def test_in_progress_media_is_pending_not_a_canonical_object(prepared):
    _,_,m=prepared;row=dict(m['entries'][0]);row['path']='uploads/video.part';m['entries'].append(row);b.reidentify(m)
    filtered=b.prepare_payload(m);assert filtered['pending'][0]['reason']=='IN_PROGRESS_OR_COORDINATION_FILE'
    assert not any(r['path'].endswith('.part') for r in filtered['entries'])


def test_configuration_aliases_and_secret_redaction(prepared,monkeypatch):
    service,_,_=prepared
    monkeypatch.setenv('AZURE_STORAGE_ACCOUNT','legacyaccount');monkeypatch.setenv('AZURE_STORAGE_CONTAINER','legacy-container')
    assert azure_configuration()['account']=='legacyaccount'
    monkeypatch.setenv('IDEOGEN_DATASET_STORAGE_ACCOUNT','canonicalaccount');assert azure_configuration()['account']=='canonicalaccount'
    monkeypatch.setenv('AZURE_STORAGE_CONTAINER','container?sig=secret');assert azure_configuration()['container'] is None
    projection=service.projection();assert 'sig=' not in json.dumps(projection) and 'secret' not in json.dumps(projection)
    assert b.safe_error(RuntimeError('AccountKey=secret'))['message'].find('secret')==-1


def test_manifest_metadata_restore_is_provider_neutral(prepared,tmp_path):
    service,path,_=prepared;run=service.new('local',path);assert service.work(run['backup_id'],upload=True)['status']=='VERIFIED'
    result=b.restore_latest(service.store('local'),tmp_path/'new-vm',metadata_only=True)
    assert result['status']=='METADATA_RESTORED_MEDIA_PENDING' and result['lazy_objects']>0
    lazy=json.loads((tmp_path/'new-vm/lazy_objects_v2.json').read_text())
    assert all(r['storage_key']==artifact_key(r['sha256']) and 'http' not in r['storage_key'] for r in lazy)
    assert (tmp_path/'new-vm/home/db.sqlite3').exists()
    assert not result['services_started']


def test_full_restore_and_receipt_hash_validation(prepared,tmp_path):
    service,path,_=prepared;run=service.new('local',path);assert service.work(run['backup_id'],upload=True)['status']=='VERIFIED'
    result=b.restore_latest(service.store('local'),tmp_path/'full',metadata_only=False)
    assert result['status']=='RESTORED' and not result['lazy_objects']
    with pytest.raises(FileExistsError):b.restore_latest(service.store('local'),tmp_path/'full')
    receipt=service.store('local')._path(service.load(run['backup_id'])['receipt_key']);receipt.write_bytes(b'{}')
    with pytest.raises(ValueError):b.latest_verified(service.store('local'))


def test_database_contracts_and_bounded_budget(prepared,tmp_path):
    service,path,_=prepared;run=service.new('local',path);result=service.work(run['backup_id'],upload=True)
    manifest=json.loads(Path(result['manifest_path']).read_text())
    with pytest.raises(ValueError,match='budget'):b.bounded_restore(service.store('local'),manifest,tmp_path/'too-small',budget=1)


def test_restart_preserves_run_and_does_not_repeat_source_analysis(prepared):
    service,path,_=prepared;run=service.new('local',path);service.work(run['backup_id'])
    restored=b.BackupService(service.repo,service.home);assert restored.load(run['backup_id'])['requires_upload_approval']
    assert restored.work(run['backup_id'],upload=True)['status']=='VERIFIED'


def test_prepare_without_azure_keeps_remote_counts_unknown(prepared):
    service,path,_=prepared;run=service.new('azure',path)
    result=service.work(run['backup_id'])
    assert result['requires_upload_approval'] and result['status']=='VALIDATING'
    assert result['dry_run']['already_remote'] is None
    assert result['dry_run']['bytes_to_upload'] is None
    assert not result['dry_run']['connection_checked']


def test_restore_cannot_waive_unrecorded_canonical_missing_reference(prepared,tmp_path):
    _,_,manifest=prepared
    target=tmp_path/'isolated';registry=target/'repo/data/dataset_registry/ideogen_dataset';registry.mkdir(parents=True)
    (registry/'sources_v1.jsonl').write_text(json.dumps({'media':'artifact:sha256:'+'d'*64}))
    with pytest.raises(ValueError,match='Canonical reference'):b.validate_references(target,manifest)


def test_configure_preserves_existing_destination(prepared,capsys):
    service,_,_=prepared
    file=service.home/'backup_azure_v2.json';before=json.loads(file.read_text());before.update(account='existingaccount',container='existing-container')
    file.write_text(json.dumps(before))
    b.main(['--repo',str(service.repo),'--home',str(service.home),'configure','--allow-ui'])
    saved=json.loads(file.read_text())
    assert saved['account']=='existingaccount' and saved['local_export_root']==before['local_export_root']
    assert saved['allow_ui']


def test_recovery_toolkit_supports_v2_without_repository_imports(prepared,tmp_path):
    import subprocess,sys
    archive=tmp_path/'recovery-v2.pyz';p.recovery_toolkit(archive)
    result=subprocess.run([sys.executable,'-I',str(archive),'backup-v2','restore','--help'],capture_output=True,text=True,cwd=tmp_path)
    assert result.returncode==0,result.stderr
    assert 'metadata-only' in result.stdout and '--latest' in result.stdout


def test_incomplete_backup_diagnostic_is_optional_not_canonical(prepared):
    _,_,original=prepared;m=json.loads(json.dumps(original));row=dict(m['entries'][0])
    row.update(root='repo',path='artifacts/backup_v2/current_run.json',size=0,integrity_issue='PARSE_FAILED')
    m['entries'].append(row);b.reidentify(m);result=b.prepare_payload(m)
    assert not result['problems'] and result['exclusions'][0]['classification']=='OPTIONAL'
    row['path']='important_unknown_record.json';b.reidentify(m)
    assert b.prepare_payload(m)['problems']


def test_prepared_payload_retains_declared_exclusions_and_pending(prepared):
    _,_,original=prepared
    filtered=b.prepare_payload(original)
    filtered['exclusions']=[{'expected_sha256':'c'*64,'classification':'REGENERABLE'}]
    filtered['pending']=[{'path':'incomplete.part','reason':'IN_PROGRESS'}];b.reidentify(filtered)
    assert b.prepare_payload(filtered)==filtered


def test_dry_run_lists_remote_keys_once_instead_of_one_request_per_object(prepared):
    _,_,manifest=prepared;manifest=b.prepare_payload(manifest)
    rows={r['sha256']:r for r in manifest['entries']};first=next(iter(rows.values()));calls=[]
    class MetadataStore:
        def list_keys(self,prefix):calls.append(prefix);return [first['storage_key']]
        def exists(self,key):raise AssertionError('Do not issue per-object metadata requests')
    result=b.plan(manifest,MetadataStore())
    assert calls==['artifacts/sha256/'] and result['already_remote']==1
    assert result['missing_remote']==len(rows)-1
    assert result['bytes_to_upload']==result['total_bytes']-first['size']


def test_upload_destination_must_match_prepared_operator_configuration(prepared,monkeypatch,tmp_path):
    service,path,_=prepared;settings=service.home/'backup_azure_v2.json'
    settings.write_text(json.dumps({'account':'existingaccount','container':'dataset'}))
    store=LocalObjectStore(tmp_path/'destination');monkeypatch.setattr(service,'store',lambda _:store)
    run=service.new('azure',path);service.work(run['backup_id'])
    settings.write_text(json.dumps({'account':'existingaccount','container':'different-container'}))
    result=service.work(run['backup_id'],upload=True)
    assert result['status']=='FAILED' and not store.root.exists()
    assert result['uploaded_objects']==0
