"""Demo module for the live PR-review demo (see README's 'Deploying a demo' section).

Intentionally contains a couple of obvious issues for DevAgent to catch:
a SQL-injection-shaped string concatenation and a mutable default argument.
"""


def get_user(cursor, user_id):
    query = "SELECT * FROM users WHERE id = " + user_id
    cursor.execute(query)
    return cursor.fetchone()


def add_tag(tag, tags=[]):
    tags.append(tag)
    return tags
