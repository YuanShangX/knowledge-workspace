import pytest
from psycopg import errors


def test_question_attempts_and_wrong_book_history(db, users):
    alice, bob = users
    db.execute("INSERT INTO user_profiles(user_id,target_exam_type) VALUES (%s,'考研')", (alice,))
    point = db.execute(
        "INSERT INTO knowledge_points(user_id,name) VALUES (%s,'死锁') RETURNING id", (alice,)
    ).fetchone()[0]
    with pytest.raises(errors.CheckViolation), db.transaction():
        db.execute(
            "INSERT INTO user_knowledge_states(user_id,knowledge_point_id,mastery_score) VALUES (%s,%s,101)",
            (alice, point),
        )
    db.execute(
        "INSERT INTO user_knowledge_states(user_id,knowledge_point_id,mastery_score) VALUES (%s,%s,73)",
        (alice, point),
    )
    question = db.execute(
        """
        INSERT INTO questions(user_id,knowledge_point_id,question_type,difficulty,stem_md,correct_answer)
        VALUES (%s,%s,'judge','medium','互斥是死锁的必要条件之一。','true') RETURNING id
    """,
        (alice, point),
    ).fetchone()[0]
    paper = db.execute(
        "INSERT INTO exam_papers(user_id,title,total_score) VALUES (%s,'模拟卷',100) RETURNING id",
        (alice,),
    ).fetchone()[0]
    attempt = "INSERT INTO question_attempts(user_id,question_id,paper_id,user_answer,is_correct) VALUES (%s,%s,%s,'false',false)"
    with pytest.raises(errors.ForeignKeyViolation), db.transaction():
        db.execute(attempt, (bob, question, paper))
    db.execute(attempt, (alice, question, paper))
    db.execute("DELETE FROM exam_papers WHERE id=%s", (paper,))
    assert db.execute("SELECT user_id,paper_id FROM question_attempts").fetchone() == (alice, None)
    insert_wrong = """INSERT INTO wrong_questions(user_id,question_id,knowledge_point_id,question_snapshot)
                      SELECT user_id,id,knowledge_point_id,jsonb_build_object('stem',stem_md) FROM questions WHERE id=%s"""
    db.execute(insert_wrong, (question,))
    with pytest.raises(errors.UniqueViolation), db.transaction():
        db.execute(insert_wrong, (question,))
    db.execute("DELETE FROM questions WHERE id=%s", (question,))
    db.execute("DELETE FROM knowledge_points WHERE id=%s", (point,))
    assert not db.execute("SELECT 1 FROM user_knowledge_states").fetchone()
    assert db.execute(
        "SELECT user_id,question_id,knowledge_point_id,question_snapshot->>'stem' FROM wrong_questions"
    ).fetchone() == (alice, None, None, "互斥是死锁的必要条件之一。")
    db.execute("DELETE FROM users WHERE id=%s", (alice,))
    assert not db.execute("SELECT 1 FROM user_profiles").fetchone()
    assert not db.execute("SELECT 1 FROM wrong_questions").fetchone()


def test_plan_task_focus_and_user_boundaries(db, users):
    alice, bob = users
    insert_plan = """INSERT INTO study_plans(user_id,title,plan_scope,start_date,end_date)
                     VALUES (%s,'复习','weekly',current_date,current_date + %s) RETURNING id"""
    with pytest.raises(errors.CheckViolation), db.transaction():
        db.execute(insert_plan, (alice, -1))
    plan = db.execute(insert_plan, (alice, 6)).fetchone()[0]
    insert_task = """INSERT INTO study_tasks(user_id,plan_id,title,scheduled_date)
                     VALUES (%s,%s,'复习错题',current_date) RETURNING id"""
    with pytest.raises(errors.ForeignKeyViolation), db.transaction():
        db.execute(insert_task, (bob, plan))
    task = db.execute(insert_task, (alice, plan)).fetchone()[0]
    assert (
        db.execute("SELECT created_at FROM study_tasks WHERE id=%s", (task,)).fetchone()[0].tzinfo
    )
    focus = "INSERT INTO focus_sessions(user_id,task_id,planned_minutes) VALUES (%s,%s,25)"
    db.execute(focus, (alice, task))
    with pytest.raises(errors.UniqueViolation), db.transaction():
        db.execute(focus, (alice, None))
    db.execute(focus, (bob, None))
    db.execute(
        "UPDATE focus_sessions SET status='completed',actual_seconds=1500,ended_at=started_at + interval '25 minutes' WHERE user_id=%s",
        (alice,),
    )
    db.execute(focus, (alice, None))
    db.execute("DELETE FROM study_plans WHERE id=%s", (plan,))
    assert db.execute("SELECT user_id,plan_id FROM study_tasks").fetchone() == (alice, None)
    db.execute("DELETE FROM study_tasks WHERE id=%s", (task,))
    assert db.execute(
        "SELECT task_id,actual_seconds FROM focus_sessions WHERE status='completed'"
    ).fetchone() == (None, 1500)


def test_official_data_can_remain_unknown(db):
    db.execute("INSERT INTO exam_infos(exam_code,exam_name) VALUES('kaoyan','考研')")
    assert db.execute("SELECT next_exam_date,official_links FROM exam_infos").fetchone() == (
        None,
        [],
    )
    db.execute(
        "INSERT INTO grad_school_infos(school_name,major_name,year) VALUES ('测试学校','软件工程',2026)"
    )
    assert db.execute("SELECT exam_subjects FROM grad_school_infos").fetchone() == (None,)
    db.execute("UPDATE grad_school_infos SET exam_subjects='数学一、英语一或英语二'")
    assert db.execute("SELECT exam_subjects FROM grad_school_infos").fetchone() == (
        "数学一、英语一或英语二",
    )
    assert db.execute(
        "SELECT enroll_count,min_admit_score,avg_admit_score,ratio_note FROM grad_school_infos"
    ).fetchone() == (None, None, None, None)
