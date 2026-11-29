"""CLI tests: health fix prompts only on a TTY."""

from elastro.cli.commands.health import _fix_interactive


def test_fix_interactive_false_off_tty(monkeypatch) -> None:
    monkeypatch.setattr("elastro.cli.commands.health.stdin_is_tty", lambda: False)
    assert _fix_interactive(yes=False, dry_run=False) is False


def test_fix_interactive_true_on_tty(monkeypatch) -> None:
    monkeypatch.setattr("elastro.cli.commands.health.stdin_is_tty", lambda: True)
    assert _fix_interactive(yes=False, dry_run=False) is True
    assert _fix_interactive(yes=True, dry_run=False) is False
    assert _fix_interactive(yes=False, dry_run=True) is False
    assert _fix_interactive(yes=False, dry_run=False, enabled=False) is False
