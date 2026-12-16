import pytest

from mcp_server.services import (
    add_numbers,
    get_user_by_id,
)


@pytest.mark.parametrize(
    "a,b,expected",
    [
        (2, 3, 5),
        (0, 0, 0),
        (-5, 10, 5),
        (-3, -7, -10),
    ],
)
def test_add_numbers(a, b, expected):
    assert add_numbers(a, b) == expected


def test_get_existing_user():
    user = get_user_by_id(1)

    assert user["id"] == 1
    assert user["name"] == "Alice"


def test_get_missing_user():
    with pytest.raises(ValueError, match="User not found"):
        get_user_by_id(999)
