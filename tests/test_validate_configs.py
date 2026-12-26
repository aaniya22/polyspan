import functools
import json

import pytest

import main
from services import outreach_service


@pytest.fixture
def setup(tmp_path, monkeypatch):
    """A fully valid configuration in a temporary folder."""
    for name in ('credentials.json', 'token.json', 'resume.pdf'):
        (tmp_path / name).write_text('x', encoding='utf-8')
    templates = tmp_path / 'templates'
    templates.mkdir()
    (templates / 'hr.txt').write_text('Hello', encoding='utf-8')
    (templates / 'hr_subject.txt').write_text('Hi', encoding='utf-8')
    mapping = tmp_path / 'tab_mapping.json'
    mapping.write_text(json.dumps({'tabs': {'01 - HR': {'template': 'hr'}}}), encoding='utf-8')

    monkeypatch.setattr(main, 'GOOGLE_SHEET_ID', 'sheet-id')
    monkeypatch.setattr(main, 'GOOGLE_CREDENTIALS_FILE', str(tmp_path / 'credentials.json'))
    monkeypatch.setattr(main, 'GMAIL_TOKEN_FILE', str(tmp_path / 'token.json'))
    monkeypatch.setattr(main, 'RESUME_PATH', str(tmp_path / 'resume.pdf'))
    monkeypatch.setattr(main, 'TEMPLATES_DIR', str(templates))
    monkeypatch.setattr(outreach_service, 'load_mapping',
                        functools.partial(outreach_service.load_mapping, str(mapping)))
    monkeypatch.delenv('TRACKING_ENABLED', raising=False)
    monkeypatch.delenv('TRACKING_BASE_URL', raising=False)
    return tmp_path


def test_valid_setup_has_no_errors_or_warnings(setup):
    assert main.validate_configs() == ([], [])


def test_missing_mapping_points_to_the_example(setup):
    (setup / 'tab_mapping.json').unlink()
    errors, _ = main.validate_configs()
    assert 'tab_mapping.example.json' in errors[0]


@pytest.mark.parametrize('content', ['{"tabs": {}}', '{not json'])
def test_empty_or_broken_mapping_is_an_error(setup, content):
    (setup / 'tab_mapping.json').write_text(content, encoding='utf-8')
    errors, _ = main.validate_configs()
    assert len(errors) == 1


@pytest.mark.parametrize('filename', ['hr.txt', 'hr_subject.txt'])
def test_missing_template_is_an_error(setup, filename):
    (setup / 'templates' / filename).unlink()
    errors, _ = main.validate_configs()
    assert filename in errors[0]


def test_sample_text_is_only_a_warning(setup):
    (setup / 'templates' / 'hr.txt').write_text('[Your Name]', encoding='utf-8')
    errors, warnings = main.validate_configs()
    assert errors == []
    assert 'hr.txt' in warnings[0]


def test_invalid_tracking_url_is_an_error(setup, monkeypatch):
    monkeypatch.setenv('TRACKING_ENABLED', 'true')
    monkeypatch.setenv('TRACKING_BASE_URL', 'not-a-url')
    errors, _ = main.validate_configs()
    assert 'TRACKING_BASE_URL' in errors[0]


def test_every_problem_is_listed_at_once(setup, monkeypatch):
    (setup / 'resume.pdf').unlink()
    (setup / 'tab_mapping.json').unlink()
    monkeypatch.setenv('TRACKING_ENABLED', 'true')
    errors, _ = main.validate_configs()
    assert len(errors) == 3


def run_validate(monkeypatch):
    monkeypatch.setattr('sys.argv', ['run.py', 'validate'])
    main.main()


def test_command_exits_zero_with_only_warnings(setup, monkeypatch, capsys):
    (setup / 'templates' / 'hr.txt').write_text('[Your Name]', encoding='utf-8')
    run_validate(monkeypatch)   # no SystemExit means exit code 0
    assert 'Warning:' in capsys.readouterr().out


def test_command_exits_one_on_an_error(setup, monkeypatch):
    (setup / 'resume.pdf').unlink()
    with pytest.raises(SystemExit) as exit_info:
        run_validate(monkeypatch)
    assert exit_info.value.code == 1