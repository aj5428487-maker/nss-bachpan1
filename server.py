# =========================================================
# server.py — NSS Bachpan Portal Backend
# Flask + Firebase Firestore
# =========================================================

import os
import json
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
import firebase_admin
from firebase_admin import credentials, firestore

app = Flask(__name__, static_folder='.', static_url_path='')
CORS(app)   # Allow cross-origin requests

# ---------------------------------------------------------
# INITIALIZE FIREBASE
# ---------------------------------------------------------
KEY_PATH = "firebase-key.json"

if os.path.exists(KEY_PATH):
    cred = credentials.Certificate(KEY_PATH)
    firebase_admin.initialize_app(cred)
    db = firestore.client()
    print("✅ Connected to Firebase Cloud Firestore via key file!")
elif os.environ.get("FIREBASE_CREDENTIALS"):
    try:
        cred_dict = json.loads(os.environ.get("FIREBASE_CREDENTIALS"))
        cred = credentials.Certificate(cred_dict)
        firebase_admin.initialize_app(cred)
        db = firestore.client()
        print("✅ Connected to Firebase Cloud Firestore via env var!")
    except Exception as e:
        print(f"❌ Failed to parse FIREBASE_CREDENTIALS env var: {e}")
        db = None
else:
    print(f"❌ ERROR: '{KEY_PATH}' not found and FIREBASE_CREDENTIALS env var not set.")
    db = None

# ---------------------------------------------------------
# SERVE FRONTEND STATIC FILES
# ---------------------------------------------------------
@app.route('/')
def serve_index():
    return send_from_directory('.', 'index.html')

@app.route('/<path:path>')
def serve_static(path):
    if os.path.exists(path):
        return send_from_directory('.', path)
    return send_from_directory('.', 'index.html')


# ─────────────────────────────────────────────────────────
# HELPER — return error JSON if DB is not ready
# ─────────────────────────────────────────────────────────
def db_check():
    if db is None:
        return jsonify({"status": "error", "message": "Database not initialized"}), 500
    return None


# =========================================================
# ROUTE: /api/stats   (GET)
# Returns real-time counts for the dashboard cards
# =========================================================
@app.route('/api/stats', methods=['GET'])
def get_stats():
    err = db_check()
    if err:
        return err

    # Count students
    students_count = len(list(db.collection('students').stream()))

    # Count volunteers
    volunteers_count = len(list(db.collection('volunteers').stream()))

    # Count attendance records for TODAY
    from datetime import date
    today_str = date.today().isoformat()   # e.g. "2026-07-14"
    att_docs = db.collection('attendance') \
                  .where('classDate', '==', today_str) \
                  .stream()
    present_today = len(list(att_docs))

    return jsonify({
        "students":     students_count,
        "volunteers":   volunteers_count,
        "presentToday": present_today,
    })


# =========================================================
# ROUTE: /api/students   (GET + POST)
# =========================================================
@app.route('/api/students', methods=['GET', 'POST'])
def manage_students():
    err = db_check()
    if err:
        return err

    # ── POST: Add new student ──────────────────────────
    if request.method == 'POST':
        data = request.get_json() if request.is_json else None

        if data:
            student_name    = data.get('studentName')
            parent_name     = data.get('parentName')
            student_contact = data.get('studentContact')
            parent_contact  = data.get('parentContact')
            class_grade     = data.get('classGrade')
            study_mode      = data.get('studyMode')
            subjects        = data.get('subjects', [])
            questions       = data.get('questions', '')
        else:
            student_name    = request.form.get('studentName')
            parent_name     = request.form.get('parentName')
            student_contact = request.form.get('studentContact')
            parent_contact  = request.form.get('parentContact')
            class_grade     = request.form.get('classGrade')
            study_mode      = request.form.get('studyMode')
            subjects        = request.form.getlist('subjects')
            questions       = request.form.get('questions', '')

        student_data = {
            "name":           student_name,
            "parentName":     parent_name,
            "studentContact": student_contact,
            "parentContact":  parent_contact,
            "class":          class_grade,
            "mode":           study_mode,
            "subjects":       subjects,
            "questions":      questions,
            "createdAt":      firestore.SERVER_TIMESTAMP,
            "lastAttendance": None,
            "totalClasses":   0,
        }

        doc_ref = db.collection('students').document()
        doc_ref.set(student_data)
        print(f"\n[SAVE] New student '{student_name}' → Firebase")

        return jsonify({
            "status":  "success",
            "message": f"{student_name} has been added!",
            "id":      doc_ref.id,
        }), 200

    # ── GET: List all students ─────────────────────────
    else:
        students_list = []
        docs = db.collection('students').stream()

        for doc in docs:
            data = doc.to_dict()
            subjects_raw = data.get("subjects", [])
            subjects_str = ", ".join(subjects_raw) if isinstance(subjects_raw, list) else subjects_raw

            students_list.append({
                "id":             doc.id,
                "name":           data.get("name", "N/A"),
                "class":          data.get("class", "N/A"),
                "mode":           data.get("mode", "N/A"),
                "studentContact": data.get("studentContact", "N/A"),
                "parentName":     data.get("parentName", "N/A"),
                "parentContact":  data.get("parentContact", "N/A"),
                "subjects":       subjects_str,
                "questions":      data.get("questions", ""),
                "lastAttendance": data.get("lastAttendance", None),
                "totalClasses":   data.get("totalClasses", 0),
            })

        return jsonify(students_list)


# =========================================================
# ROUTE: /api/students/<id>   (GET + PUT + DELETE)
# =========================================================
@app.route('/api/students/<student_id>', methods=['GET', 'PUT', 'DELETE'])
def student_detail(student_id):
    err = db_check()
    if err:
        return err

    doc_ref = db.collection('students').document(student_id)

    # ── GET single student ────────────────────────────
    if request.method == 'GET':
        doc = doc_ref.get()
        if not doc.exists:
            return jsonify({"status": "error", "message": "Student not found"}), 404
        data = doc.to_dict()
        subjects_raw = data.get("subjects", [])
        subjects_str = ", ".join(subjects_raw) if isinstance(subjects_raw, list) else subjects_raw

        return jsonify({
            "id":             doc.id,
            "name":           data.get("name", "N/A"),
            "class":          data.get("class", "N/A"),
            "mode":           data.get("mode", "N/A"),
            "studentContact": data.get("studentContact", "N/A"),
            "parentName":     data.get("parentName", "N/A"),
            "parentContact":  data.get("parentContact", "N/A"),
            "subjects":       subjects_str,
            "questions":      data.get("questions", ""),
            "lastAttendance": data.get("lastAttendance", None),
            "totalClasses":   data.get("totalClasses", 0),
        })

    # ── PUT: Update student ───────────────────────────
    elif request.method == 'PUT':
        data = request.get_json()
        if not data:
            return jsonify({"status": "error", "message": "No data provided"}), 400

        subjects = data.get('subjects', [])
        update_data = {
            "name":           data.get('studentName'),
            "parentName":     data.get('parentName'),
            "studentContact": data.get('studentContact'),
            "parentContact":  data.get('parentContact'),
            "class":          data.get('classGrade'),
            "mode":           data.get('studyMode'),
            "subjects":       subjects if isinstance(subjects, list) else [subjects],
            "questions":      data.get('questions', ''),
        }
        doc_ref.update(update_data)
        print(f"\n[UPDATE] Student '{student_id}' updated")
        return jsonify({"status": "success", "message": "Student updated!"})

    # ── DELETE: Remove student ────────────────────────
    elif request.method == 'DELETE':
        doc_ref.delete()
        print(f"\n[DELETE] Student '{student_id}' removed")
        return jsonify({"status": "success", "message": "Student deleted!"})


# =========================================================
# ROUTE: /api/volunteers   (GET + POST)
# =========================================================
@app.route('/api/volunteers', methods=['GET', 'POST'])
def manage_volunteers():
    err = db_check()
    if err:
        return err

    # ── POST: Register new volunteer ──────────────────
    if request.method == 'POST':
        data = request.get_json() if request.is_json else None

        if data:
            name         = data.get('name')
            entry_no     = data.get('entryNo')
            phone        = data.get('phone')
            hostel       = data.get('hostel')
            email        = data.get('email', '')
        else:
            name         = request.form.get('name')
            entry_no     = request.form.get('entryNo')
            phone        = request.form.get('phone')
            hostel       = request.form.get('hostel')
            email        = request.form.get('email', '')

        vol_data = {
            "name":        name,
            "entryNo":     entry_no,
            "phone":       phone,
            "hostel":      hostel,
            "email":       email,
            "createdAt":   firestore.SERVER_TIMESTAMP,
            "totalClasses": 0,
        }

        doc_ref = db.collection('volunteers').document()
        doc_ref.set(vol_data)
        print(f"\n[SAVE] New volunteer '{name}' → Firebase")
        return jsonify({"status": "success", "message": f"{name} registered!", "id": doc_ref.id}), 200

    # ── GET: List all volunteers ──────────────────────
    else:
        vol_list = []
        for doc in db.collection('volunteers').stream():
            d = doc.to_dict()
            vol_list.append({
                "id":           doc.id,
                "name":         d.get("name", "N/A"),
                "entryNo":      d.get("entryNo", "N/A"),
                "phone":        d.get("phone", "N/A"),
                "hostel":       d.get("hostel", "N/A"),
                "email":        d.get("email", ""),
                "totalClasses": d.get("totalClasses", 0),
            })
        return jsonify(vol_list)


# =========================================================
# ROUTE: /api/volunteers/<id>   (PUT + DELETE)
# =========================================================
@app.route('/api/volunteers/<vol_id>', methods=['PUT', 'DELETE'])
def volunteer_detail(vol_id):
    err = db_check()
    if err:
        return err

    doc_ref = db.collection('volunteers').document(vol_id)

    if request.method == 'PUT':
        data = request.get_json()
        doc_ref.update(data)
        return jsonify({"status": "success", "message": "Volunteer updated!"})

    elif request.method == 'DELETE':
        doc_ref.delete()
        return jsonify({"status": "success", "message": "Volunteer deleted!"})


# =========================================================
# ROUTE: /api/attendance   (GET + POST)
# =========================================================
@app.route('/api/attendance', methods=['GET', 'POST'])
def manage_attendance():
    err = db_check()
    if err:
        return err

    # ── POST: Save new attendance record ─────────────
    if request.method == 'POST':
        data = request.get_json() if request.is_json else None
        if not data:
            data = request.form.to_dict()

        student_id      = data.get('studentId', '')
        student_name    = data.get('studentName', '')
        volunteer_name  = data.get('volunteerName', '')
        volunteer_entry = data.get('volunteerEntry', '')
        volunteer_phone = data.get('volunteerPhone', '')
        volunteer_hostel= data.get('volunteerHostel', '')
        topic_covered   = data.get('topicCovered', '')
        class_date      = data.get('classDate', '')
        class_day       = data.get('classDay', '')
        teach_mode      = data.get('teachMode', '')
        class_timing    = data.get('classTiming', '')
        in_time         = data.get('inTime', '')
        out_time        = data.get('outTime', '')
        marks_obtained  = data.get('marksObtained', '')
        feedback        = data.get('feedback', '')

        record = {
            "studentId":       student_id,
            "studentName":     student_name,
            "volunteerName":   volunteer_name,
            "volunteerEntry":  volunteer_entry,
            "volunteerPhone":  volunteer_phone,
            "volunteerHostel": volunteer_hostel,
            "topicCovered":    topic_covered,
            "classDate":       class_date,
            "classDay":        class_day,
            "teachMode":       teach_mode,
            "classTiming":     class_timing,
            "inTime":          in_time,
            "outTime":         out_time,
            "marksObtained":   marks_obtained,
            "feedback":        feedback,
            "submittedAt":     firestore.SERVER_TIMESTAMP,
        }

        # Save to 'attendance' collection
        att_ref = db.collection('attendance').document()
        att_ref.set(record)
        print(f"\n[ATTENDANCE] Saved for student '{student_name}' on {class_date}")

        # ── Auto-link: Update the student's profile ──
        if student_id:
            try:
                student_doc = db.collection('students').document(student_id).get()
                if student_doc.exists:
                    s_data = student_doc.to_dict()
                    total  = s_data.get("totalClasses", 0) + 1

                    db.collection('students').document(student_id).update({
                        "lastAttendance": class_date,
                        "lastTopic":      topic_covered,
                        "lastVolunteer":  volunteer_name,
                        "totalClasses":   total,
                    })
                    print(f"  ↳ Student profile updated (totalClasses={total})")
            except Exception as e:
                print(f"  ↳ Warning: Could not update student profile: {e}")

        # ── Auto-link: Update the volunteer's class count ──
        if volunteer_entry:
            try:
                vol_query = db.collection('volunteers') \
                              .where('entryNo', '==', volunteer_entry) \
                              .limit(1) \
                              .stream()
                for vol_doc in vol_query:
                    v_data = vol_doc.to_dict()
                    v_total = v_data.get("totalClasses", 0) + 1
                    db.collection('volunteers').document(vol_doc.id).update({
                        "totalClasses": v_total,
                        "lastClass":    class_date,
                    })
                    print(f"  ↳ Volunteer '{volunteer_name}' totalClasses={v_total}")
            except Exception as e:
                print(f"  ↳ Warning: Could not update volunteer: {e}")

        return jsonify({
            "status":  "success",
            "message": f"Attendance saved for {student_name} on {class_date}!",
            "id":      att_ref.id,
        }), 200

    # ── GET: List attendance records ──────────────────
    else:
        limit = int(request.args.get('limit', 50))

        try:
            docs = db.collection('attendance') \
                     .order_by('submittedAt', direction=firestore.Query.DESCENDING) \
                     .limit(limit) \
                     .stream()
        except Exception:
            # Fallback without ordering if index not built yet
            docs = db.collection('attendance').limit(limit).stream()

        records = []
        for doc in docs:
            d = doc.to_dict()
            records.append({
                "id":            doc.id,
                "studentName":   d.get("studentName", "N/A"),
                "studentId":     d.get("studentId", ""),
                "volunteerName": d.get("volunteerName", "N/A"),
                "topicCovered":  d.get("topicCovered", "N/A"),
                "classDate":     d.get("classDate", "N/A"),
                "classDay":      d.get("classDay", ""),
                "teachMode":     d.get("teachMode", "N/A"),
                "classTiming":   d.get("classTiming", ""),
                "inTime":        d.get("inTime", ""),
                "outTime":       d.get("outTime", ""),
                "marksObtained": d.get("marksObtained", ""),
                "feedback":      d.get("feedback", ""),
            })
        return jsonify(records)


# =========================================================
# ROUTE: /api/attendance/<id>   (DELETE)
# =========================================================
@app.route('/api/attendance/<att_id>', methods=['DELETE'])
def delete_attendance(att_id):
    err = db_check()
    if err:
        return err
    db.collection('attendance').document(att_id).delete()
    return jsonify({"status": "success", "message": "Record deleted!"})


# =========================================================
# ROUTE: /api/materials   (GET + POST)
# Study material files/links stored in Firestore
# =========================================================
@app.route('/api/materials', methods=['GET', 'POST'])
def manage_materials():
    err = db_check()
    if err:
        return err

    # ── POST: Add new material ────────────────────────
    if request.method == 'POST':
        data = request.get_json() if request.is_json else request.form.to_dict()

        title       = data.get('title', '')
        subject     = data.get('subject', '')
        class_grade = data.get('classGrade', '')
        mat_type    = data.get('type', 'other')
        description = data.get('description', '')
        file_url    = data.get('fileUrl', '')
        uploaded_by = data.get('uploadedBy', '')

        if not title or not file_url:
            return jsonify({"status": "error", "message": "Title and fileUrl are required"}), 400

        mat_data = {
            "title":       title,
            "subject":     subject,
            "classGrade":  class_grade,
            "type":        mat_type,
            "description": description,
            "fileUrl":     file_url,
            "uploadedBy":  uploaded_by,
            "uploadedAt":  firestore.SERVER_TIMESTAMP,
        }

        doc_ref = db.collection('materials').document()
        doc_ref.set(mat_data)
        print(f"\n[MATERIAL] '{title}' saved → Firebase")

        return jsonify({"status": "success", "message": f"'{title}' uploaded!", "id": doc_ref.id}), 200

    # ── GET: List all materials ───────────────────────
    else:
        subject_filter = request.args.get('subject', '')
        class_filter   = request.args.get('class', '')

        try:
            docs = db.collection('materials') \
                     .order_by('uploadedAt', direction=firestore.Query.DESCENDING) \
                     .stream()
        except Exception:
            docs = db.collection('materials').stream()

        result = []
        for doc in docs:
            d = doc.to_dict()
            if subject_filter and d.get('subject') != subject_filter:
                continue
            if class_filter and d.get('classGrade') not in [class_filter, 'All Classes']:
                continue
            result.append({
                "id":          doc.id,
                "title":       d.get("title", "Untitled"),
                "subject":     d.get("subject", ""),
                "classGrade":  d.get("classGrade", ""),
                "type":        d.get("type", "other"),
                "description": d.get("description", ""),
                "fileUrl":     d.get("fileUrl", ""),
                "uploadedBy":  d.get("uploadedBy", ""),
                "uploadedAt":  d.get("uploadedAt"),
            })
        return jsonify(result)


# =========================================================
# ROUTE: /api/materials/<id>   (PUT + DELETE)
# =========================================================
@app.route('/api/materials/<mat_id>', methods=['PUT', 'DELETE'])
def material_detail(mat_id):
    err = db_check()
    if err:
        return err

    doc_ref = db.collection('materials').document(mat_id)

    if request.method == 'PUT':
        data = request.get_json()
        if not data:
            return jsonify({"status": "error", "message": "No data provided"}), 400
        doc_ref.update(data)
        return jsonify({"status": "success", "message": "Material updated!"})

    elif request.method == 'DELETE':
        doc_ref.delete()
        print(f"\n[MATERIAL DELETE] '{mat_id}' removed")
        return jsonify({"status": "success", "message": "Material deleted!"})



# =========================================================
# ROUTE: /api/tests   (GET + POST)
# Test score records — auto-links to student profile
# =========================================================
@app.route('/api/tests', methods=['GET', 'POST'])
def manage_tests():
    err = db_check()
    if err:
        return err

    # ── POST: Log a new test score ────────────────────
    if request.method == 'POST':
        data = request.get_json() if request.is_json else request.form.to_dict()

        student_id    = data.get('studentId', '')
        student_name  = data.get('studentName', '')
        student_class = data.get('studentClass', '')
        test_title    = data.get('testTitle', '')
        subject       = data.get('subject', '')
        test_date     = data.get('testDate', '')
        fmt           = data.get('format', 'other')
        obtained      = data.get('marksObtained', 0)
        total         = data.get('totalMarks', 0)
        volunteer     = data.get('volunteerName', '')
        topic_tested  = data.get('topicTested', '')
        remarks       = data.get('remarks', '')

        if not student_name or not test_title:
            return jsonify({"status": "error", "message": "studentName and testTitle are required"}), 400

        try:
            obtained = float(obtained)
            total    = float(total)
        except (ValueError, TypeError):
            return jsonify({"status": "error", "message": "marksObtained and totalMarks must be numbers"}), 400

        pct    = round((obtained / total * 100)) if total > 0 else 0
        passed = pct >= 50

        # 1️⃣  Save test record to Firestore
        test_data = {
            "studentId":     student_id,
            "studentName":   student_name,
            "studentClass":  student_class,
            "testTitle":     test_title,
            "subject":       subject,
            "testDate":      test_date,
            "format":        fmt,
            "marksObtained": obtained,
            "totalMarks":    total,
            "percentage":    pct,
            "passed":        passed,
            "volunteerName": volunteer,
            "topicTested":   topic_tested,
            "remarks":       remarks,
            "createdAt":     firestore.SERVER_TIMESTAMP,
        }
        doc_ref = db.collection('tests').document()
        doc_ref.set(test_data)
        print(f"\n[TEST SCORE] '{student_name}' → '{test_title}' → {obtained}/{total} ({pct}%)")

        # 2️⃣  Auto-update student profile (cascade link)
        if student_id:
            try:
                db.collection('students').document(student_id).update({
                    "lastTestScore": f"{int(obtained)}/{int(total)}",
                    "lastTestPct":   pct,
                    "lastTestDate":  test_date,
                    "lastTestTitle": test_title,
                })
                print(f"   ↳ Student profile updated: lastTestScore = {obtained}/{total}")
            except Exception as e:
                print(f"   ↳ Could not update student profile: {e}")

        return jsonify({
            "status":  "success",
            "message": f"Score logged: {student_name} got {obtained}/{total} ({pct}%)",
            "id":      doc_ref.id,
        }), 200

    # ── GET: List all test scores ─────────────────────
    else:
        student_id   = request.args.get('studentId', '')
        subject      = request.args.get('subject', '')

        try:
            docs = db.collection('tests') \
                     .order_by('createdAt', direction=firestore.Query.DESCENDING) \
                     .stream()
        except Exception:
            docs = db.collection('tests').stream()

        result = []
        for doc in docs:
            d = doc.to_dict()
            # Optional per-student filter
            if student_id and d.get('studentId') != student_id:
                continue
            if subject and d.get('subject') != subject:
                continue
            result.append({
                "id":            doc.id,
                "studentId":     d.get("studentId", ""),
                "studentName":   d.get("studentName", "Unknown"),
                "studentClass":  d.get("studentClass", ""),
                "testTitle":     d.get("testTitle", "Untitled"),
                "subject":       d.get("subject", ""),
                "testDate":      d.get("testDate", ""),
                "format":        d.get("format", "other"),
                "marksObtained": d.get("marksObtained", 0),
                "totalMarks":    d.get("totalMarks", 0),
                "percentage":    d.get("percentage", 0),
                "passed":        d.get("passed", False),
                "volunteerName": d.get("volunteerName", ""),
                "topicTested":   d.get("topicTested", ""),
                "remarks":       d.get("remarks", ""),
            })
        return jsonify(result)


# =========================================================
# ROUTE: /api/tests/<id>   (DELETE)
# =========================================================
@app.route('/api/tests/<test_id>', methods=['DELETE'])
def delete_test(test_id):
    err = db_check()
    if err:
        return err
    db.collection('tests').document(test_id).delete()
    print(f"\n[TEST DELETE] '{test_id}' removed")
    return jsonify({"status": "success", "message": "Test score deleted!"})


# =========================================================
# ROUTE: /api/test-papers   (GET + POST)
# Test papers repository (MCQ, Fill in blanks, PDF, Offline)
# =========================================================
@app.route('/api/test-papers', methods=['GET', 'POST'])
def manage_test_papers():
    err = db_check()
    if err:
        return err

    if request.method == 'POST':
        data = request.get_json() if request.is_json else request.form.to_dict()

        title = data.get('title', '')
        if not title:
            return jsonify({"status": "error", "message": "Title is required"}), 400

        paper_data = {
            "title": data.get('title', ''),
            "subject": data.get('subject', ''),
            "classGrade": data.get('classGrade', ''),
            "type": data.get('type', ''),
            "maxMarks": data.get('maxMarks', ''),
            "duration": data.get('duration', ''),
            "topic": data.get('topic', ''),
            "createdBy": data.get('createdBy', ''),
            "testDate": data.get('testDate', ''),
            "instructions": data.get('instructions', ''),
            "questions": data.get('questions', []),
            "fileUrl": data.get('fileUrl', ''),
            "createdAt": firestore.SERVER_TIMESTAMP,
        }

        doc_ref = db.collection('test-papers').document()
        doc_ref.set(paper_data)
        print(f"\n[TEST PAPER] '{title}' saved → Firebase")

        return jsonify({"status": "success", "message": f"'{title}' saved!", "id": doc_ref.id}), 200

    else:
        try:
            docs = db.collection('test-papers') \
                     .order_by('createdAt', direction=firestore.Query.DESCENDING) \
                     .stream()
        except Exception:
            docs = db.collection('test-papers').stream()

        result = []
        for doc in docs:
            d = doc.to_dict()
            result.append({
                "id": doc.id,
                "title": d.get('title', ''),
                "subject": d.get('subject', ''),
                "classGrade": d.get('classGrade', ''),
                "type": d.get('type', ''),
                "maxMarks": d.get('maxMarks', ''),
                "duration": d.get('duration', ''),
                "topic": d.get('topic', ''),
                "createdBy": d.get('createdBy', ''),
                "testDate": d.get('testDate', ''),
                "instructions": d.get('instructions', ''),
                "questions": d.get('questions', []),
                "fileUrl": d.get('fileUrl', ''),
                "createdAt": d.get('createdAt'),
            })
        return jsonify(result)

# =========================================================
# ROUTE: /api/test-papers/<id>   (DELETE)
# =========================================================
@app.route('/api/test-papers/<paper_id>', methods=['DELETE'])
def delete_test_paper(paper_id):
    err = db_check()
    if err:
        return err
    db.collection('test-papers').document(paper_id).delete()
    print(f"\n[TEST PAPER DELETE] '{paper_id}' removed")
    return jsonify({"status": "success", "message": "Test paper deleted!"})


# =========================================================
# ROUTE: /api/gallery   (GET + POST)
# Photo gallery management
# =========================================================
@app.route('/api/gallery', methods=['GET', 'POST'])
def manage_gallery():
    err = db_check()
    if err:
        return err

    if request.method == 'POST':
        data = request.get_json() if request.is_json else request.form.to_dict()

        title = data.get('title', '')
        imageUrl = data.get('imageUrl', '')
        if not title or not imageUrl:
            return jsonify({"status": "error", "message": "Title and Image URL are required"}), 400

        photo_data = {
            "title": title,
            "imageUrl": imageUrl,
            "category": data.get('category', 'General'),
            "eventDate": data.get('eventDate', ''),
            "description": data.get('description', ''),
            "uploadedBy": data.get('uploadedBy', 'Volunteer'),
            "createdAt": firestore.SERVER_TIMESTAMP,
        }

        doc_ref = db.collection('gallery').document()
        doc_ref.set(photo_data)
        print(f"\n[GALLERY] '{title}' added → Firebase")

        return jsonify({"status": "success", "message": f"'{title}' uploaded!", "id": doc_ref.id}), 200

    else:
        try:
            docs = db.collection('gallery') \
                     .order_by('createdAt', direction=firestore.Query.DESCENDING) \
                     .stream()
        except Exception:
            docs = db.collection('gallery').stream()

        result = []
        for doc in docs:
            d = doc.to_dict()
            result.append({
                "id": doc.id,
                "title": d.get('title', ''),
                "imageUrl": d.get('imageUrl', ''),
                "category": d.get('category', 'General'),
                "eventDate": d.get('eventDate', ''),
                "description": d.get('description', ''),
                "uploadedBy": d.get('uploadedBy', ''),
                "createdAt": d.get('createdAt'),
            })
        return jsonify(result)

# =========================================================
# ROUTE: /api/gallery/<id>   (DELETE)
# =========================================================
@app.route('/api/gallery/<photo_id>', methods=['DELETE'])
def delete_gallery_photo(photo_id):
    err = db_check()
    if err:
        return err
    db.collection('gallery').document(photo_id).delete()
    print(f"\n[GALLERY DELETE] '{photo_id}' removed")
    return jsonify({"status": "success", "message": "Photo deleted!"})


# =========================================================
# RUN
# =========================================================
if __name__ == '__main__':
    app.run(port=5000, debug=True)