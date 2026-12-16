def add_numbers(a: int, b: int) -> int:
    return a + b


USERS = {
    1: {"id": 1, "name": "Alice"},
    2: {"id": 2, "name": "Bob"},
}


def get_user_by_id(user_id: int):
    user = USERS.get(user_id)

    if user is None:
        raise ValueError("User not found")

    return user