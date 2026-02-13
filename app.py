from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from functools import wraps
from config import Config
from models import db, User, Department, ProgramOutcome, Course, CourseOutcome, CO_PO_Mapping, Assessment, MarksEntry, Student

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Please log in to access this page.'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('Admin access required.', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def faculty_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'faculty':
            flash('Faculty access required.', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# --- Auth Routes ---
@app.route('/')
def index():
    if current_user.is_authenticated:
        if current_user.role == 'admin':
            return redirect(url_for('admin_dashboard'))
        return redirect(url_for('faculty_dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            if not user.is_active:
                flash('Your account has been deactivated. Contact admin.', 'error')
                return render_template('login.html')
            login_user(user)
            if user.role == 'admin':
                return redirect(url_for('admin_dashboard'))
            return redirect(url_for('faculty_dashboard'))
        flash('Invalid email or password.', 'error')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    departments = Department.query.all()
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        department_id = request.form.get('department_id')
        department_id = int(department_id) if department_id else None
        if User.query.filter_by(email=email).first():
            flash('Email already registered.', 'error')
            return render_template('register.html', departments=departments)
        user = User(name=name, email=email, role='faculty', department_id=department_id)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        flash('Registration successful. Please login.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html', departments=departments)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

def compute_aggregate_po_attainment():
    """Aggregate PO attainment across all courses (average per PO)."""
    courses = Course.query.all()
    po_totals = {}
    po_counts = {}
    for c in courses:
        po_data = compute_po_attainment(c.id)
        for po_code, val in po_data.items():
            po_totals[po_code] = po_totals.get(po_code, 0) + val
            po_counts[po_code] = po_counts.get(po_code, 0) + 1
    return {k: round(v / po_counts[k], 2) if po_counts[k] else 0 for k, v in po_totals.items()}

# --- Admin Routes ---
@app.route('/admin')
@login_required
@admin_required
def admin_dashboard():
    total_faculty = User.query.filter_by(role='faculty').count()
    total_departments = Department.query.count()
    total_courses = Course.query.count()
    po_agg = compute_aggregate_po_attainment()
    avg_po_attainment = round(sum(po_agg.values()) / len(po_agg), 2) if po_agg else 0
    return render_template('admin/dashboard.html',
                           total_faculty=total_faculty,
                           total_departments=total_departments,
                           total_courses=total_courses,
                           avg_po_attainment=avg_po_attainment,
                           po_chart_data=po_agg)

@app.route('/admin/faculty', methods=['GET', 'POST'])
@login_required
@admin_required
def faculty_management():
    if request.method == 'POST':
        action = request.form.get('action')
        user_id = request.form.get('user_id', type=int)
        user = User.query.get(user_id)
        if not user or user.role != 'faculty':
            flash('Invalid faculty.', 'error')
        elif action == 'toggle':
            user.is_active = not user.is_active
            db.session.commit()
            flash(f"Faculty {'activated' if user.is_active else 'deactivated'}.", 'success')
        elif action == 'assign_dept':
            dept_id = request.form.get('department_id', type=int)
            if dept_id:
                user.department_id = dept_id
                db.session.commit()
                flash('Department assigned.', 'success')
    faculty_list = User.query.filter_by(role='faculty').all()
    departments = Department.query.all()
    return render_template('admin/faculty.html', faculty_list=faculty_list, departments=departments)

@app.route('/admin/departments', methods=['GET', 'POST'])
@login_required
@admin_required
def department_management():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        if name:
            if Department.query.filter_by(name=name).first():
                flash('Department already exists.', 'error')
            else:
                d = Department(name=name)
                db.session.add(d)
                db.session.commit()
                flash('Department added.', 'success')
        return redirect(url_for('department_management'))
    departments = Department.query.all()
    return render_template('admin/departments.html', departments=departments)

@app.route('/admin/departments/delete/<int:id>', methods=['POST'])
@login_required
@admin_required
def delete_department(id):
    d = Department.query.get_or_404(id)
    db.session.delete(d)
    db.session.commit()
    flash('Department deleted.', 'success')
    return redirect(url_for('department_management'))

@app.route('/admin/po', methods=['GET', 'POST'])
@login_required
@admin_required
def po_management():
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'add':
            code = request.form.get('code', '').strip()
            description = request.form.get('description', '').strip()
            target = request.form.get('target_attainment', type=float) or 70
            if code:
                if ProgramOutcome.query.filter_by(code=code).first():
                    flash('PO code already exists.', 'error')
                else:
                    po = ProgramOutcome(code=code, description=description, target_attainment=target)
                    db.session.add(po)
                    db.session.commit()
                    flash('PO added.', 'success')
        elif action == 'edit':
            po_id = request.form.get('po_id', type=int)
            po = ProgramOutcome.query.get(po_id)
            if po:
                po.code = request.form.get('code', po.code)
                po.description = request.form.get('description', po.description)
                po.target_attainment = request.form.get('target_attainment', type=float) or po.target_attainment
                db.session.commit()
                flash('PO updated.', 'success')
        elif action == 'delete':
            po_id = request.form.get('po_id', type=int)
            po = ProgramOutcome.query.get(po_id)
            if po:
                db.session.delete(po)
                db.session.commit()
                flash('PO deleted.', 'success')
        return redirect(url_for('po_management'))
    pos = ProgramOutcome.query.all()
    return render_template('admin/po_management.html', pos=pos)

# --- Faculty Routes ---
@app.route('/faculty')
@login_required
@faculty_required
def faculty_dashboard():
    courses = Course.query.filter_by(faculty_id=current_user.id).all()
    my_courses = len(courses)
    total_cos = CourseOutcome.query.filter(CourseOutcome.course_id.in_([c.id for c in courses])).count() if courses else 0
    first_course = courses[0] if courses else None
    co_data = compute_co_attainment(first_course.id) if first_course else {}
    avg_co_attainment = round(sum(co_data.values()) / len(co_data), 2) if co_data else 0
    target = 70
    cos_below_target = sum(1 for v in co_data.values() if v < target)
    return render_template('faculty/dashboard.html',
                           my_courses=my_courses,
                           total_cos=total_cos,
                           avg_co_attainment=avg_co_attainment,
                           cos_below_target=cos_below_target,
                           co_chart_data=co_data,
                           chart_course=first_course)

@app.route('/faculty/courses', methods=['GET', 'POST'])
@login_required
@faculty_required
def course_management():
    if request.method == 'POST':
        code = request.form.get('code', '').strip()
        name = request.form.get('name', '').strip()
        semester = request.form.get('semester', type=int)
        if code and name and semester:
            course = Course(code=code, name=name, semester=semester, faculty_id=current_user.id, department_id=current_user.department_id)
            db.session.add(course)
            db.session.commit()
            flash('Course added.', 'success')
        return redirect(url_for('course_management'))
    courses = Course.query.filter_by(faculty_id=current_user.id).all()
    return render_template('faculty/courses.html', courses=courses)

@app.route('/faculty/co', methods=['GET', 'POST'])
@login_required
@faculty_required
def co_management():
    courses = Course.query.filter_by(faculty_id=current_user.id).all()
    course_id = request.args.get('course_id', type=int) or (courses[0].id if courses else None)
    cos = []
    course = None
    if course_id:
        course = Course.query.filter_by(id=course_id, faculty_id=current_user.id).first_or_404()
        cos = CourseOutcome.query.filter_by(course_id=course_id).all()
    if request.method == 'POST':
        action = request.form.get('action')
        cid = request.form.get('course_id', type=int)
        if not cid or Course.query.filter_by(id=cid, faculty_id=current_user.id).first() is None:
            flash('Invalid course.', 'error')
            return redirect(url_for('co_management'))
        elif action == 'add':
            co_code = request.form.get('co_code', '').strip()
            co_desc = request.form.get('co_description', '').strip()
            if co_code and co_desc:
                co = CourseOutcome(course_id=cid, code=co_code, description=co_desc)
                db.session.add(co)
                db.session.commit()
                flash('CO added.', 'success')
        elif action == 'edit':
            co_id = request.form.get('co_id', type=int)
            co = CourseOutcome.query.get(co_id)
            if co and co.course.faculty_id == current_user.id:
                co.code = request.form.get('co_code', co.code)
                co.description = request.form.get('co_description', co.description)
                db.session.commit()
                flash('CO updated.', 'success')
        elif action == 'delete':
            co_id = request.form.get('co_id', type=int)
            co = CourseOutcome.query.get(co_id)
            if co and co.course.faculty_id == current_user.id:
                db.session.delete(co)
                db.session.commit()
                flash('CO deleted.', 'success')
        return redirect(url_for('co_management', course_id=cid)) if cid else redirect(url_for('co_management'))
    return render_template('faculty/co_management.html', courses=courses, course=course, cos=cos)

@app.route('/faculty/mapping', methods=['GET', 'POST'])
@login_required
@faculty_required
def co_po_mapping():
    courses = Course.query.filter_by(faculty_id=current_user.id).all()
    course_id = request.args.get('course_id', type=int) or (courses[0].id if courses else None)
    cos, pos, mappings = [], [], {}
    course = None
    if course_id:
        course = Course.query.filter_by(id=course_id, faculty_id=current_user.id).first_or_404()
        cos = CourseOutcome.query.filter_by(course_id=course_id).all()
        pos = ProgramOutcome.query.all()
        mlist = CO_PO_Mapping.query.filter_by(course_id=course_id).all()
        mappings = {(m.co_id, m.po_id): m.level for m in mlist}
    if request.method == 'POST':
        cid = request.form.get('course_id', type=int)
        if not cid or Course.query.filter_by(id=cid, faculty_id=current_user.id).first() is None:
            flash('Invalid course.', 'error')
        else:
            CO_PO_Mapping.query.filter_by(course_id=cid).delete()
            for key in request.form:
                if key.startswith('map_'):
                    parts = key.replace('map_', '').split('_')
                    if len(parts) == 2:
                        co_id, po_id = int(parts[0]), int(parts[1])
                        level = request.form.get(key, type=int)
                        if level and 1 <= level <= 3:
                            m = CO_PO_Mapping(course_id=cid, co_id=co_id, po_id=po_id, level=level)
                            db.session.add(m)
            db.session.commit()
            flash('Mapping saved.', 'success')
        return redirect(url_for('co_po_mapping', course_id=cid))
    return render_template('faculty/mapping.html', courses=courses, course=course, cos=cos, pos=pos, mappings=mappings)

def get_or_create_assessment(course_id, co_id, assessment_type, threshold=0):
    a = Assessment.query.filter_by(course_id=course_id, co_id=co_id, assessment_type=assessment_type).first()
    if not a:
        a = Assessment(course_id=course_id, co_id=co_id, assessment_type=assessment_type, threshold_marks=threshold)
        db.session.add(a)
        db.session.flush()
    return a

@app.route('/faculty/marks', methods=['GET'])
@login_required
@faculty_required
def marks_entry():
    courses = Course.query.filter_by(faculty_id=current_user.id).all()
    course_id = request.args.get('course_id', type=int) or (courses[0].id if courses else None)
    cos = []
    course = None
    if course_id:
        course = Course.query.filter_by(id=course_id, faculty_id=current_user.id).first_or_404()
        cos = CourseOutcome.query.filter_by(course_id=course_id).all()
    return render_template('faculty/marks.html', courses=courses, course=course, cos=cos)

@app.route('/api/marks/students', methods=['GET', 'POST'])
@login_required
@faculty_required
def api_marks_students():
    if request.method == 'GET':
        course_id = request.args.get('course_id', type=int)
        co_id = request.args.get('co_id', type=int)
        if not course_id or not co_id:
            return jsonify({'error': 'Missing course_id or co_id'}), 400
        course = Course.query.filter_by(id=course_id, faculty_id=current_user.id).first()
        co = CourseOutcome.query.filter_by(id=co_id, course_id=course_id).first()
        if not course or not co:
            return jsonify({'error': 'Invalid course or CO'}), 403
        students_map = {}
        for s in Student.query.filter_by(course_id=course_id).all():
            students_map[s.student_id] = {'student_id': s.student_id, 'name': s.name or '', 'Internal': None, 'External': None, 'Lab': None, 'Assignment': None, 'entry_ids': {}}
        entries = MarksEntry.query.filter_by(co_id=co_id).join(Assessment).filter(Assessment.course_id == course_id).all()
        for e in entries:
            a = Assessment.query.get(e.assessment_id)
            if a and a.assessment_type in ('Internal', 'External', 'Lab', 'Assignment'):
                if e.student_identifier not in students_map:
                    students_map[e.student_identifier] = {'student_id': e.student_identifier, 'name': '', 'Internal': None, 'External': None, 'Lab': None, 'Assignment': None, 'entry_ids': {}}
                students_map[e.student_identifier][a.assessment_type] = e.marks
                students_map[e.student_identifier]['entry_ids'][a.assessment_type] = e.id
        return jsonify(list(students_map.values()))

    data = request.get_json() or {}
    try:
        course_id = int(data.get('course_id') or 0)
        co_id = int(data.get('co_id') or 0)
    except (TypeError, ValueError):
        course_id = co_id = 0
    student_id = (data.get('student_id') or '').strip()
    name = (data.get('name') or '').strip()
    marks = data.get('marks', {})
    if not course_id or not co_id:
        return jsonify({'error': 'Missing course_id or co_id'}), 400
    course = Course.query.filter_by(id=course_id, faculty_id=current_user.id).first()
    co = CourseOutcome.query.filter_by(id=co_id, course_id=course_id).first()
    if not course or not co:
        return jsonify({'error': 'Invalid course or CO'}), 403
    if not student_id:
        return jsonify({'error': 'Student ID is required'}), 400
    if Student.query.filter_by(course_id=course_id, student_id=student_id).first():
        return jsonify({'error': 'Student ID already exists in this course'}), 400
    student = Student(course_id=course_id, student_id=student_id, name=name)
    db.session.add(student)
    db.session.flush()
    max_marks = 100
    entry_ids = {}
    result_marks = {}
    for atype in ('Internal', 'External', 'Lab', 'Assignment'):
        val = marks.get(atype)
        m = 0
        if val is not None and val != '':
            try:
                m = min(max_marks, max(0, float(val)))
            except (ValueError, TypeError):
                pass
        result_marks[atype] = m
        a = get_or_create_assessment(course_id, co_id, atype, 40)
        e = MarksEntry(assessment_id=a.id, co_id=co_id, student_identifier=student_id, marks=m)
        db.session.add(e)
        db.session.flush()
        entry_ids[atype] = e.id
    db.session.commit()
    return jsonify({'student_id': student_id, 'name': name, **result_marks, 'entry_ids': entry_ids})

@app.route('/api/marks/entries', methods=['PUT', 'POST'])
@login_required
@faculty_required
def api_update_marks():
    data = request.get_json() or {}
    if request.method == 'PUT':
        entry_id = data.get('entry_id')
        marks_val = data.get('marks')
        if entry_id is None:
            return jsonify({'error': 'Missing entry_id'}), 400
        e = MarksEntry.query.get(entry_id)
        if not e:
            return jsonify({'error': 'Entry not found'}), 404
        course = Course.query.get(e.assessment.course_id)
        if not course or course.faculty_id != current_user.id:
            return jsonify({'error': 'Unauthorized'}), 403
        try:
            m = min(100, max(0, float(marks_val))) if marks_val not in (None, '') else 0
        except (ValueError, TypeError):
            return jsonify({'error': 'Invalid marks value'}), 400
        e.marks = m
        db.session.commit()
        return jsonify({'entry_id': entry_id, 'marks': e.marks})
@app.route('/api/marks/students', methods=['DELETE'])
@login_required
def delete_student_marks():
    data = request.get_json()
    course_id = data['course_id']
    co_id = data['co_id']
    student_id = data['student_id']

    # delete marks
    MarksEntry.query.filter_by(
        co_id=co_id,
        student_identifier=student_id
    ).delete()

    # optional: delete student record itself
    Student.query.filter_by(
        course_id=course_id,
        student_id=student_id
    ).delete()

    db.session.commit()
    return jsonify({'success': True})


    
    course_id = data.get('course_id') and int(data.get('course_id'))
    co_id = data.get('co_id') and int(data.get('co_id'))
    student_id = (data.get('student_id') or '').strip()
    assessment_type = (data.get('assessment_type') or '').strip()
    marks_val = data.get('marks')
    if not all([course_id, co_id, student_id, assessment_type]) or assessment_type not in ('Internal', 'External', 'Lab', 'Assignment'):
        return jsonify({'error': 'Invalid request'}), 400
    course = Course.query.filter_by(id=course_id, faculty_id=current_user.id).first()
    co = CourseOutcome.query.filter_by(id=co_id, course_id=course_id).first()
    if not course or not co:
        return jsonify({'error': 'Invalid course or CO'}), 403
    try:
        m = min(100, max(0, float(marks_val))) if marks_val not in (None, '') else 0
    except (ValueError, TypeError):
        return jsonify({'error': 'Invalid marks value'}), 400
    if not Student.query.filter_by(course_id=course_id, student_id=student_id).first():
        db.session.add(Student(course_id=course_id, student_id=student_id, name=''))
        db.session.flush()
    a = get_or_create_assessment(course_id, co_id, assessment_type, 40)
    e = MarksEntry.query.filter_by(assessment_id=a.id, student_identifier=student_id).first()
    if e:
        e.marks = m
    else:
        e = MarksEntry(assessment_id=a.id, co_id=co_id, student_identifier=student_id, marks=m)
        db.session.add(e)
        db.session.flush()
    db.session.commit()
    return jsonify({'entry_id': e.id, 'marks': e.marks})

# --- Analytics ---
def compute_co_attainment(course_id):
    cos = CourseOutcome.query.filter_by(course_id=course_id).all()
    result = {}
    for co in cos:
        assessments = Assessment.query.filter_by(course_id=course_id, co_id=co.id).all()
        attainments = []
        for a in assessments:
            entries = MarksEntry.query.filter_by(assessment_id=a.id).all()
            if entries:
                passed = sum(1 for e in entries if e.marks >= a.threshold_marks)
                attainments.append((passed / len(entries)) * 100)
        result[co.code] = round(sum(attainments) / len(attainments), 2) if attainments else 0
    return result

def compute_po_attainment(course_id):
    mappings = CO_PO_Mapping.query.filter_by(course_id=course_id).all()
    co_attainment = compute_co_attainment(course_id)
    po_contrib = {}
    for m in mappings:
        co = CourseOutcome.query.get(m.co_id)
        po = ProgramOutcome.query.get(m.po_id)
        if co and po:
            wt = m.level / 3.0
            key = po.code
            if key not in po_contrib:
                po_contrib[key] = []
            po_contrib[key].append(co_attainment.get(co.code, 0) * wt)
    result = {}
    for po_code, contribs in po_contrib.items():
        result[po_code] = round(sum(contribs) / len(contribs), 2) if contribs else 0
    return result

@app.route('/analytics')
@login_required
def analytics():
    if current_user.role == 'admin':
        courses = Course.query.all()
        departments = Department.query.all()
    else:
        courses = Course.query.filter_by(faculty_id=current_user.id).all()
        departments = [current_user.department] if current_user.department else []
    course_id = request.args.get('course_id', type=int)
    dept_id = request.args.get('department_id', type=int)
    if dept_id:
        courses = [c for c in courses if c.department_id == dept_id]
    if not course_id and courses:
        course_id = courses[0].id
    co_data, po_data, targets = {}, {}, {}
    course = None
    if course_id:
        course = Course.query.get(course_id)
        if course and (current_user.role == 'admin' or course.faculty_id == current_user.id):
            co_data = compute_co_attainment(course_id)
            po_data = compute_po_attainment(course_id)
            for po in ProgramOutcome.query.all():
                targets[po.code] = po.target_attainment
    return render_template('analytics.html', courses=courses, departments=departments, course=course,
                           co_data=co_data, po_data=po_data, targets=targets)

@app.route('/api/analytics/co/<int:course_id>')
@login_required
def api_co_analytics(course_id):
    course = Course.query.get_or_404(course_id)
    if current_user.role != 'admin' and course.faculty_id != current_user.id:
        return jsonify({'error': 'Unauthorized'}), 403
    return jsonify(compute_co_attainment(course_id))

@app.route('/api/analytics/po/<int:course_id>')
@login_required
def api_po_analytics(course_id):
    course = Course.query.get_or_404(course_id)
    if current_user.role != 'admin' and course.faculty_id != current_user.id:
        return jsonify({'error': 'Unauthorized'}), 403
    return jsonify(compute_po_attainment(course_id))

# --- Init DB & Seed Admin ---
def init_db():
    with app.app_context():
        db.create_all()
        if not User.query.filter_by(role='admin').first():
            admin = User(name='Admin', email='admin@outcome.com', role='admin')
            admin.set_password('admin123')
            db.session.add(admin)
            db.session.commit()
            print('Default admin created: admin@outcome.com / admin123')

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5000)
