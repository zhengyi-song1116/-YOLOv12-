from types import SimpleNamespace

from app.core.roles import has_role


def test_superuser_has_all_roles():
    user = SimpleNamespace(role="user", is_superuser=True)
    assert has_role(user, "admin")
    assert has_role(user, "operator")
    assert has_role(user, "user")


def test_normal_user_role_check():
    user = SimpleNamespace(role="user", is_superuser=False)
    assert has_role(user, "user")
    assert not has_role(user, "admin")
