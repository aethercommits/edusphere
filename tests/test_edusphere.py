import os
import tempfile
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

# Point tests to an isolated temporary SQLite DB before importing app
_tmp_dir = tempfile.mkdtemp(prefix="educorner_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{os.path.join(_tmp_dir, 'test.db')}"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp_dir, "uploads")
os.environ["SECRET_KEY"] = "test-secret-key-at-least-32-chars-long"
os.environ["APP_ENV"] = "test"

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def _register_and_activate(client: TestClient, code: str, name: str, email: str, password: str = "StrongPass123!"):
    reg = client.post("/api/v1/auth/register-school", json={
        "school_name": name,
        "school_code": code,
        "principal_name": "Dr. Principal",
        "admin_name": "Campus Admin",
        "email": email,
        "mobile": "+15550001111",
        "address": "100 Academic Way",
        "country": "USA",
        "state": "CA",
        "city": "San Jose",
        "student_capacity": 800,
        "subscription_plan_slug": "professional",
        "password": password,
    })
    assert reg.status_code == 201, reg.text
    data = reg.json()
    assert data["official_admin_email"] == f"admin@{code}.educorner.app"

    # Login before verification must fail
    pre_login = client.post("/api/v1/auth/login", json={
        "email": data["official_admin_email"],
        "password": password,
    })
    assert pre_login.status_code == 403

    ver = client.post("/api/v1/auth/verify-school", json={"token": data["verification_token"]})
    assert ver.status_code == 200, ver.text
    assert ver.json()["status"] == "active"

    login = client.post("/api/v1/auth/login", json={
        "email": data["official_admin_email"],
        "password": password,
    })
    assert login.status_code == 200, login.text
    return data["school_id"], login.json()["access_token"]


def test_full_multi_tenant_and_loop_learning_workflows(client: TestClient):
    # 1. Bootstrap Platform Super Admin
    bs = client.get("/api/v1/auth/bootstrap-status")
    assert bs.status_code == 200
    assert bs.json()["initialized"] is False
    assert len(bs.json()["plans"]) == 4

    sa_create = client.post("/api/v1/auth/bootstrap-superadmin", json={
        "full_name": "Root Admin",
        "email": "root@educorner.app",
        "password": "SuperPassword123!",
    })
    assert sa_create.status_code == 201

    sa_login = client.post("/api/v1/auth/login", json={
        "email": "root@educorner.app",
        "password": "SuperPassword123!",
    })
    assert sa_login.status_code == 200
    sa_headers = {"Authorization": f"Bearer {sa_login.json()['access_token']}"}

    # 2. Register & activate two independent schools (Green Valley & Oakridge)
    school_a_id, token_a = _register_and_activate(client, "greenvalley", "Green Valley School", "admin@gv.example.org")
    school_b_id, token_b = _register_and_activate(client, "oakridge", "Oakridge Academy", "admin@oak.example.org")
    hdr_a = {"Authorization": f"Bearer {token_a}"}
    hdr_b = {"Authorization": f"Bearer {token_b}"}

    # Superadmin sees both schools
    schools_list = client.get("/api/v1/superadmin/schools", headers=sa_headers)
    assert schools_list.status_code == 200
    assert len(schools_list.json()) == 2

    # 3. School A provisions class, subject, teacher, student, parent
    cls_res = client.post("/api/v1/academic/classes", headers=hdr_a, json={
        "name": "Grade 8", "section": "A", "grade_level": 8, "room_number": "204"
    })
    assert cls_res.status_code == 201
    class_a_id = cls_res.json()["id"]

    t_res = client.post("/api/v1/school/users", headers=hdr_a, json={
        "username": "teacher01", "full_name": "Ms. Clara Oswald", "role": "teacher", "password": "Password123!"
    })
    assert t_res.status_code == 201
    assert t_res.json()["email"] == "teacher01@greenvalley.educorner.app"

    s_res = client.post("/api/v1/school/users", headers=hdr_a, json={
        "username": "student001", "full_name": "Aarav Mehta", "role": "student", "password": "Password123!", "class_id": class_a_id
    })
    assert s_res.status_code == 201
    assert s_res.json()["email"] == "student001@greenvalley.educorner.app"

    p_res = client.post("/api/v1/school/users", headers=hdr_a, json={
        "username": "parent001", "full_name": "Rajesh Mehta", "role": "parent", "password": "Password123!"
    })
    assert p_res.status_code == 201

    # Fetch student_id and link parent
    students_a = client.get("/api/v1/academic/students", headers=hdr_a).json()
    assert len(students_a) == 1
    student_a_id = students_a[0]["id"]

    link_res = client.post("/api/v1/school/link-parent-student", headers=hdr_a, json={
        "parent_user_id": p_res.json()["user_id"],
        "student_id": student_a_id,
    })
    assert link_res.status_code == 200

    # Bulk CSV Import test
    csv_payload = "username,full_name,role,class_name,password\nstudent002,Maya Lin,student,Grade 8 A,Pass12345!\n"
    bulk = client.post("/api/v1/school/users/bulk-import", headers=hdr_a, files={"file": ("users.csv", csv_payload.encode(), "text/csv")})
    assert bulk.status_code == 200
    assert bulk.json()["created_count"] == 1

    # 4. Strict Tenant Isolation Verification
    # School B cannot see School A's classes or students
    assert client.get("/api/v1/academic/classes", headers=hdr_b).json() == []
    assert client.get("/api/v1/academic/students", headers=hdr_b).json() == []
    # School B cannot view School A's report card
    cross_rc = client.get(f"/api/v1/exams/report-card/{student_a_id}", headers=hdr_b)
    assert cross_rc.status_code == 404
    # School A student cannot sign in under School B's school_code
    cross_login = client.post("/api/v1/auth/login", json={
        "school_code": "oakridge",
        "username": "student001",
        "password": "Password123!",
    })
    assert cross_login.status_code == 401

    # 5. Teacher creates Subject, Homework, Attendance, Exam
    t_login = client.post("/api/v1/auth/login", json={
        "school_code": "greenvalley",
        "username": "teacher01",
        "password": "Password123!",
    })
    assert t_login.status_code == 200
    hdr_teacher = {"Authorization": f"Bearer {t_login.json()['access_token']}"}

    subj = client.post("/api/v1/academic/subjects", headers=hdr_teacher, json={
        "class_id": class_a_id, "name": "Mathematics", "code": "MATH8", "teacher_id": t_res.json()["user_id"]
    })
    assert subj.status_code == 201
    subj_id = subj.json()["id"]

    due_iso = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
    hw = client.post("/api/v1/homework/tasks", headers=hdr_teacher, data={
        "class_id": class_a_id,
        "subject_id": subj_id,
        "title": "Linear Equations Worksheet",
        "description": "Solve exercises 1 to 10",
        "task_type": "homework",
        "due_date": due_iso,
        "max_marks": "100",
        "loop_points_reward": "40",
    })
    assert hw.status_code == 201
    hw_id = hw.json()["id"]

    # Student logs in and submits homework
    s_login = client.post("/api/v1/auth/login", json={
        "email": "student001@greenvalley.educorner.app",
        "password": "Password123!",
    })
    assert s_login.status_code == 200
    hdr_student = {"Authorization": f"Bearer {s_login.json()['access_token']}"}

    sub = client.post(f"/api/v1/homework/tasks/{hw_id}/submit", headers=hdr_student, data={
        "content": "Completed all 10 problems."
    })
    assert sub.status_code == 200
    assert sub.json()["loop_points"] >= 20
    sub_id = sub.json()["submission_id"]

    # Teacher grades submission -> awards remaining Loop Points
    grade = client.post(f"/api/v1/homework/submissions/{sub_id}/grade", headers=hdr_teacher, json={
        "marks_obtained": 95,
        "feedback": "Excellent work!",
    })
    assert grade.status_code == 200

    lb = client.get("/api/v1/homework/leaderboard", headers=hdr_student).json()
    assert lb[0]["loop_points"] >= 35

    # Teacher marks attendance (student001 absent -> parent gets notification)
    att = client.post("/api/v1/attendance/mark", headers=hdr_teacher, json={
        "class_id": class_a_id,
        "date": date.today().isoformat(),
        "entries": [{"student_id": student_a_id, "status": "absent", "remarks": "Sick leave"}],
    })
    assert att.status_code == 200

    p_login = client.post("/api/v1/auth/login", json={
        "email": "parent001@greenvalley.educorner.app",
        "password": "Password123!",
    })
    hdr_parent = {"Authorization": f"Bearer {p_login.json()['access_token']}"}
    notifs = client.get("/api/v1/communication/notifications", headers=hdr_parent).json()
    assert any("Attendance Alert" in n["title"] for n in notifs)

    # Exam + Marks + Report Card + Fee Payment + AI Chatbot
    ex = client.post("/api/v1/exams", headers=hdr_teacher, json={
        "class_id": class_a_id,
        "subject_id": subj_id,
        "title": "Unit Test 1",
        "exam_type": "unit_test",
        "exam_date": date.today().isoformat(),
        "max_marks": 100,
        "passing_marks": 35,
    })
    assert ex.status_code == 201
    ex_id = ex.json()["id"]

    mk = client.post(f"/api/v1/exams/{ex_id}/marks", headers=hdr_teacher, json={
        "entries": [{"student_id": student_a_id, "marks_obtained": 92, "remarks": "Strong"}]
    })
    assert mk.status_code == 200

    rc = client.get(f"/api/v1/exams/report-card/{student_a_id}", headers=hdr_parent)
    assert rc.status_code == 200
    assert rc.json()["overall_percentage"] == 92.0
    assert rc.json()["overall_grade"] == "A+"

    fee = client.post("/api/v1/fees", headers=hdr_a, json={
        "student_id": student_a_id,
        "title": "Term 1 Tuition",
        "category": "tuition",
        "amount": 500.0,
        "due_date": date.today().isoformat(),
    })
    assert fee.status_code == 201
    fee_id = fee.json()["fee_ids"][0]

    pay = client.post(f"/api/v1/fees/{fee_id}/pay", headers=hdr_parent, json={
        "amount": 500.0,
        "gateway": "stripe",
    })
    assert pay.status_code == 200
    assert pay.json()["fee_status"] == "paid"

    # AI Insights & Chatbot
    ins = client.get("/api/v1/ai/insights", headers=hdr_a)
    assert ins.status_code == 200
    assert ins.json()["school_name"] == "Green Valley School"

    bot = client.post("/api/v1/ai/chatbot", headers=hdr_student, json={"question": "What is my attendance?"})
    assert bot.status_code == 200
    assert "Attendance" in bot.json()["answer"]

    # Superadmin suspends School B -> School B login blocked
    susp = client.put(f"/api/v1/superadmin/schools/{school_b_id}/status", headers=sa_headers, json={"status": "suspended"})
    assert susp.status_code == 200
    blocked_b = client.post("/api/v1/auth/login", json={
        "email": "admin@oakridge.educorner.app",
        "password": "StrongPass123!",
    })
    assert blocked_b.status_code == 403
