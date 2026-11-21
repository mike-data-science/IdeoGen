"""Read-only native-ID navigation. Probable counterparts are never followed."""
from dataclasses import asdict, is_dataclass
from urllib.parse import quote, urlencode
from ..dataset_factory import batches


def source_route(identity, tab=None, short=None, pair=None):
    path = '#video-intelligence/source/' + quote(identity, safe='')
    if tab:
        path += '/' + tab
    if short:
        path += '/' + quote(short, safe='')
    return path + ('?' + urlencode(pair) if pair else '')


def batch_identity(batch, library):
    items = [asdict(row) if is_dataclass(row) else vars(row) if not isinstance(row, dict) else row for row in library]
    native = [row for row in items if batch['source_id'] in row.get('dataset_source_ids', [])]
    if len(native) > 1 or any(row.get('identity_state', row.get('identity_confidence')) == 'conflict' for row in native):
        return None
    owner = native[0]['identity_id'] if native else None
    explicit = batch.get('source_identity_id')
    if explicit:
        target = next((row for row in items if row['identity_id'] == explicit and row.get('identity_state', row.get('identity_confidence')) != 'conflict'), None)
        if target is None or owner and owner != explicit:
            return None
        return explicit
    return owner


def resolve_legacy(kind, record_id, library, reg, creators=(), *, context_id=None, a=None, b=None):
    items = [asdict(row) if is_dataclass(row) else row for row in library]
    unresolved = {'schema_version': 'legacy_route_resolution_v1', 'state': 'unresolved', 'destination': None,
                  'kind': kind, 'record_id': record_id,
                  'message': 'This legacy record could not be matched to a verified Video Intelligence source.'}
    def identity(field, value):
        matches = [row for row in items if value in row.get(field, [])]
        return matches[0]['identity_id'] if len(matches) == 1 and matches[0].get('identity_state', matches[0].get('identity_confidence')) != 'conflict' else None
    def resolved(destination):
        return {**unresolved, 'state': 'resolved', 'destination': destination, 'message': None}
    if kind == 'creator':
        return resolved('#video-intelligence/creator/' + quote(record_id, safe='')) if any(str(row['id']) == record_id for row in creators) else unresolved
    if kind == 'job':
        matches = [row for row in items if record_id in row.get('analyzer_job_ids', []) + row.get('source_job_ids', [])]
        owner = matches[0]['identity_id'] if len(matches) == 1 and matches[0].get('identity_state', matches[0].get('identity_confidence')) != 'conflict' else None
        return resolved(source_route(owner, 'analyze')) if owner else unresolved
    if kind == 'batch':
        try:
            batch = batches.load_batch(reg, record_id)
        except (ValueError, OSError):
            return unresolved
        owner = batch_identity(batch, items)
        return resolved(source_route(owner, 'learning', pair={'intake': record_id})) if owner else {
            **unresolved, 'state': 'unresolved_draft', 'destination': '#video-intelligence/intake/' + quote(record_id, safe=''),
            'message': 'Saved intake remains unresolved; no source was selected automatically.'}
    if kind == 'source':
        owner = identity('dataset_source_ids', record_id)
        return resolved(source_route(owner, 'learning')) if owner else unresolved
    shorts = {row['short_id']: row for row in reg.read('shorts')}
    if kind == 'short':
        row = shorts.get(record_id)
        if not row:
            return unresolved
        if context_id:
            try:
                context = batches.load_batch(reg, context_id)['source_id']
            except (ValueError, OSError):
                context = context_id
            if row['source_id'] != context:
                return {**unresolved, 'state': 'context_mismatch', 'message': 'This short does not belong to the requested source context.'}
        owner = identity('dataset_source_ids', row['source_id'])
        return resolved(source_route(owner, 'short', record_id)) if owner else unresolved
    if kind == 'compare':
        left, right = shorts.get(a), shorts.get(b)
        if not left or not right or left['source_id'] != right['source_id'] or a == b:
            return {**unresolved, 'state': 'context_mismatch', 'message': 'This pair has no verified shared source context.'}
        owner = identity('dataset_source_ids', left['source_id'])
        return resolved(source_route(owner, 'compare', pair={'a': a, 'b': b})) if owner else unresolved
    return unresolved
