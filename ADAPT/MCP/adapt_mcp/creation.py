"""One operator-pinned creation attempt per launch; no durable approval ledger.

Trust is the existing protected operator launch configuration, not human identity
authentication. MCP arguments cannot supply authorization or replacement inputs.
"""
import json
from pathlib import Path
import re
import threading

from .access import AccessError, canonical_path, read_exact, strict_object
from . import scaffold

CREATE_SCHEMA = {'type': 'object', 'properties': {
    'previewIdentity': {'type': 'string', 'minLength': 64, 'maxLength': 64, 'pattern': '^[a-f0-9]{64}$'}},
    'required': ['previewIdentity'], 'additionalProperties': False}


class CreationAuthorization:
    def __init__(self, preview_path, preview_bytes, plan):
        self._preview_path = preview_path
        self._artifact_hash = scaffold.sha(preview_bytes)
        self._plan_bytes = scaffold.encoded(plan)
        self._state = 'READY'
        self._lock = threading.Lock()

    def info(self):
        plan = json.loads(self._plan_bytes)
        return {'operation': 'SCAFFOLD_CREATE', 'previewIdentity': plan['planSha256'],
                'parameters': plan['parameters'], 'frameworkVersion': plan['frameworkVersion'],
                'templateIdentity': plan['templateIdentity'],
                'expectedBeforeStateSha256': scaffold.sha(scaffold.encoded(plan['before'])),
                'attemptState': self._state, 'attemptAvailable': self._state == 'READY', 'maxAttemptsPerLaunch': 1,
                'durableReplayProtection': False, 'freshOperatorReviewRequiredForRelaunch': True}

    def execute(self, binding, arguments):
        # Non-blocking acquisition rejects concurrent calls rather than queueing a retry.
        if not self._lock.acquire(blocking=False):
            raise AccessError('A creation attempt is already running')
        try:
            if self._state != 'READY':
                raise AccessError('Creation attempt was already consumed; fresh operator review and relaunch required')
            # The first create call with a valid tool-call envelope consumes the
            # opportunity even if arguments/preflight are invalid. Never auto retry.
            self._state = 'ATTEMPTING'
            try:
                plan = json.loads(self._plan_bytes)
                if (type(arguments) is not dict or set(arguments) != {'previewIdentity'} or
                        type(arguments['previewIdentity']) is not str or
                        arguments['previewIdentity'] != plan['planSha256']):
                    raise AccessError('Creation invocation does not match operator authorization')
                path = canonical_path(str(self._preview_path))
                if scaffold.sha(read_exact(path, scaffold.MAX_PREVIEW_BYTES)) != self._artifact_hash:
                    raise AccessError('Operator preview artifact changed since launch')
                binding.validate()
                engine = scaffold.engine_for(binding.selection)
                current = engine.preview(plan['parameters'])
                binding.validate()
                if current != plan or current['canProceed'] is not True:
                    raise AccessError('Approved preview is stale or conflicts with current state')
                # This is an MCP output bound, checked before any mutation.
                from .preparation import MAX_PLAN_FILES, bounded
                if len(current['inventory']) > MAX_PLAN_FILES:
                    raise AccessError('Creation inventory exceeds MCP limit')
                # The sole engine acquires exclusive target/OWNER ownership and
                # preserves the existing interruption and manual-recovery behavior.
                validation = engine.create(current, plan['parameters'])
                final_validation = engine.validate(plan['parameters'])
                if validation != final_validation or final_validation['mechanicalValidation'] != 'PASS':
                    raise AccessError('Final created instance validation failed')
                binding.validate()
                result = bounded({'status': 'CREATED_VALIDATED', 'previewIdentity': plan['planSha256'],
                    'frameworkVersion': plan['frameworkVersion'], 'target': plan['parameters']['target'],
                    'validation': final_validation, 'attemptState': 'SUCCEEDED',
                    'pendingResponsibilities': scaffold.pending_responsibilities(plan['parameters']['deploymentMode']),
                    'relaunchForState': binding.instance is None})
                self._state = 'SUCCEEDED'
                return result
            except BaseException:
                self._state = 'FAILED'
                raise
        finally:
            self._lock.release()


def load_creation(specification, binding):
    if (type(specification) is not dict or
            set(specification) != {'operation', 'previewFile', 'previewIdentity'} or
            specification['operation'] != 'SCAFFOLD_CREATE' or
            not isinstance(specification['previewIdentity'], str) or
            not re.fullmatch('[a-f0-9]{64}', specification['previewIdentity'])):
        raise AccessError('Invalid operator creation authorization')
    path = canonical_path(specification['previewFile'])
    if any(path.is_relative_to(Path(binding.paths[key])) for key in ['workspace', 'target', 'projectDirectory']):
        raise AccessError('Operator preview must be outside all bound roots')
    raw = read_exact(path, scaffold.MAX_PREVIEW_BYTES)
    plan = json.loads(raw, object_pairs_hook=strict_object)
    if type(plan) is not dict or plan.get('planSha256') != specification['previewIdentity']:
        raise AccessError('Operator preview identity mismatch')
    engine = scaffold.engine_for(binding.selection)
    params = engine.parameters(plan['parameters'])
    if any(params[key] != binding.paths[key] for key in scaffold.PATH_PARAMETERS):
        raise AccessError('Operator preview does not match the single launch binding')
    binding.validate()
    current = engine.preview(params)
    binding.validate()
    if current != plan or plan.get('canProceed') is not True:
        raise AccessError('Operator preview is stale, modified or conflicting')
    return CreationAuthorization(path, raw, plan)
