import pytest
from psycopg import errors
from psycopg.types.json import Jsonb


def test_grading_threads_and_owner(db, users):
    alice, bob = users
    submission, thread = db.execute(
        "INSERT INTO homework_submissions(user_id,title) VALUES (%s,'作业') RETURNING id,grading_thread_id",
        (alice,),
    ).fetchone()
    assert thread == f"grading:{submission}"
    with pytest.raises(errors.CheckViolation), db.transaction():
        db.execute(
            "INSERT INTO chat_sessions(user_id,title,thread_id) VALUES (%s,'聊天',%s)",
            (alice, thread),
        )
    insert = """INSERT INTO homework_grading_items(user_id,submission_id,judgment,bbox)
                  VALUES(%s,%s,'wrong','[0,0,1,1]')"""
    with pytest.raises(errors.ForeignKeyViolation), db.transaction():
        db.execute(insert, (bob, submission))
    db.execute(insert, (alice, submission))
    db.execute("DELETE FROM homework_submissions WHERE id=%s", (submission,))
    assert not db.execute("SELECT 1 FROM homework_grading_items").fetchone()


@pytest.mark.parametrize(
    "bbox",
    [
        [-0.1, 0, 1, 1],
        [0, 0, 1, 1.1],
        [0.5, 0, 0.5, 1],
        [0, 0.8, 1, 0.1],
        [0, 0, 1],
        [0, 0, 1, 1, 1],
        ["0", 0, 1, 1],
        [0, None, 1, 1],
        [False, 0, 1, 1],
        {},
        None,
    ],
)
def test_bbox_rejects_invalid_coordinates(db, users, bbox):
    user = users[0]
    submission = db.execute(
        "INSERT INTO homework_submissions(user_id,title) VALUES (%s,'作业') RETURNING id", (user,)
    ).fetchone()[0]
    with pytest.raises(errors.CheckViolation, match="normalized_bbox"), db.transaction():
        db.execute(
            "INSERT INTO homework_grading_items(user_id,submission_id,judgment,bbox) VALUES (%s,%s,'partial',%s)",
            (user, submission, Jsonb(bbox)),
        )
