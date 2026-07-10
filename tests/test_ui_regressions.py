"""UI-level regressions for auth/session and print completion handling."""

from __future__ import annotations

from app.auth.session import UserContext, get_session_manager
from app.ui.auth_controller import AuthController
from app.ui.workers.print_worker import PrintWorker


def _reset_session() -> None:
    sm = get_session_manager()
    sm._session_token = None
    sm._current_user = None
    sm._session_timestamp = None
    sm._state_listeners.clear()


class _FakeApi:
    def __init__(self) -> None:
        self.logout_calls = 0

    def setup_admin(self, username: str, password: str) -> dict:
        return {"success": True, "username": username}

    def logout(self) -> dict:
        self.logout_calls += 1
        return {"success": True}


def test_setup_admin_success_logs_out_session() -> None:
    _reset_session()
    sm = get_session_manager()
    sm.login(
        UserContext(
            user_id=1,
            username="boot",
            role_name="bootstrap",
            permissions=["setup_admin"],
            is_bootstrap=True,
        )
    )
    api = _FakeApi()
    controller = AuthController(api)

    result = controller.setup_admin("admin1", "Admin@123")

    assert result["success"] is True
    assert api.logout_calls == 1
    assert sm.is_authenticated() is False


def test_print_worker_emits_error_for_failed_job(monkeypatch) -> None:
    class _FakeJob:
        status = "failed"
        printed_count = 0
        total_records = 1

    class _FakeSession:
        def get(self, _model, _job_id):
            return _FakeJob()

        def close(self):
            return None

    class _FakePrintService:
        def __init__(self, _session):
            pass

        def execute_print_job(self, _job_id, _actor):
            return None

    fake_session = _FakeSession()
    monkeypatch.setattr(
        "app.ui.workers.print_worker.get_session_factory",
        lambda: (lambda: fake_session),
    )
    monkeypatch.setattr("app.ui.workers.print_worker.PrintService", _FakePrintService)

    errors: list[str] = []
    worker = PrintWorker(
        99,
        UserContext(
            user_id=2,
            username="user1",
            role_name="standard",
            permissions=["print_labels"],
        ),
    )
    worker.finished_error.connect(errors.append)

    worker.run()

    assert errors
    assert "failed" in errors[0]
