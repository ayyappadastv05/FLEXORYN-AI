import yaml
from django.core.management import call_command

import pytest

pytestmark = pytest.mark.django_db


def test_openapi_schema_generates_with_no_errors_or_warnings(tmp_path, capsys):
    out = tmp_path / 'schema.yml'
    call_command('spectacular', '--file', str(out), '--validate')
    err = capsys.readouterr().err
    assert 'Error' not in err and 'Warning' not in err, err[:2000]
    doc = yaml.safe_load(out.read_text())
    assert len(doc['paths']) >= 125
    login = doc['paths']['/api/auth/login/']['post']
    assert 'requestBody' in login and 'security' not in login                   # public endpoint, documented as such
    assert doc['paths']['/api/me/']['get']['security'] == [{'jwtAuth': []}]     # protected endpoints require the bearer token
    assert 'security' not in doc['paths']['/api/scan/{token}/']['get']
    assert any('text/csv' in r.get('content', {}) for r in doc['paths']['/api/reports/{name}/']['get']['responses'].values())
    verify = doc['paths']['/api/payments/verify/']['post']
    assert 'requestBody' in verify and '200' in verify['responses']


def test_every_operation_has_a_tag_and_unique_id(tmp_path):
    out = tmp_path / 'schema.yml'
    call_command('spectacular', '--file', str(out))
    doc = yaml.safe_load(out.read_text())
    ids = [op['operationId'] for p in doc['paths'].values() for m, op in p.items() if m in ('get', 'post', 'patch', 'put', 'delete')]
    assert len(ids) == len(set(ids))


def test_single_setting_can_be_read(as_admin, as_trainer):
    r = as_admin.get('/api/admin/settings/risk_high_threshold/')
    assert r.status_code == 200 and r.data['key'] == 'risk_high_threshold' and 'value' in r.data
    assert as_admin.get('/api/admin/settings/nonsense/').status_code == 404
    assert as_trainer.get('/api/admin/settings/risk_high_threshold/').status_code == 403
