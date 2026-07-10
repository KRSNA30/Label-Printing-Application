"""Tests for session manager."""

from app.auth.session import SessionManager, UserContext, get_session_manager


def _reset_session():
    sm = get_session_manager()
    sm._session_token = None
    sm._current_user = None
    sm._session_timestamp = None


def test_logout_without_login_returns_false():
    _reset_session()
    sm = get_session_manager()
    assert sm.is_authenticated() is False
    assert sm.logout() is False


def test_login_and_logout():
    _reset_session()
    sm = get_session_manager()
    user = UserContext(user_id=1, username="test", role_name="admin", permissions=["login"])
    sm.login(user)
    assert sm.is_authenticated() is True
    assert sm.current_user.username == "test"
    assert sm.logout() is True
    assert sm.is_authenticated() is False
