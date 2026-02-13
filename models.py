from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # 'admin' or 'faculty'
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'), nullable=True)
    is_active = db.Column(db.Boolean, default=True)

    department = db.relationship('Department', backref='users')
    courses = db.relationship('Course', backref='faculty', lazy='dynamic')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Department(db.Model):
    __tablename__ = 'departments'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)

    courses = db.relationship('Course', backref='department', lazy='dynamic')

class ProgramOutcome(db.Model):
    __tablename__ = 'program_outcomes'
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)
    description = db.Column(db.Text, nullable=False)
    target_attainment = db.Column(db.Float, default=70.0)

class Course(db.Model):
    __tablename__ = 'courses'
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), nullable=False)
    name = db.Column(db.String(200), nullable=False)
    semester = db.Column(db.Integer, nullable=False)
    faculty_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    department_id = db.Column(db.Integer, db.ForeignKey('departments.id'), nullable=True)

    students = db.relationship('Student', backref='course', lazy='dynamic', cascade='all, delete-orphan')
    course_outcomes = db.relationship('CourseOutcome', backref='course', lazy='dynamic', cascade='all, delete-orphan')
    co_po_mappings = db.relationship('CO_PO_Mapping', backref='course', lazy='dynamic', cascade='all, delete-orphan')
    assessments = db.relationship('Assessment', backref='course', lazy='dynamic', cascade='all, delete-orphan')

class Student(db.Model):
    __tablename__ = 'students'
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    student_id = db.Column(db.String(50), nullable=False)
    name = db.Column(db.String(100), nullable=False, default='')

    __table_args__ = (db.UniqueConstraint('course_id', 'student_id', name='uq_student_course'),)

class CourseOutcome(db.Model):
    __tablename__ = 'course_outcomes'
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    code = db.Column(db.String(20), nullable=False)
    description = db.Column(db.Text, nullable=False)

    co_po_mappings = db.relationship('CO_PO_Mapping', backref='course_outcome', lazy='dynamic', cascade='all, delete-orphan')
    marks_entries = db.relationship('MarksEntry', backref='course_outcome', lazy='dynamic', cascade='all, delete-orphan')

class CO_PO_Mapping(db.Model):
    __tablename__ = 'co_po_mappings'
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    co_id = db.Column(db.Integer, db.ForeignKey('course_outcomes.id'), nullable=False)
    po_id = db.Column(db.Integer, db.ForeignKey('program_outcomes.id'), nullable=False)
    level = db.Column(db.Integer, nullable=False)  # 1=Low, 2=Medium, 3=High

    po = db.relationship('ProgramOutcome', backref='mappings')

class Assessment(db.Model):
    __tablename__ = 'assessments'
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('courses.id'), nullable=False)
    co_id = db.Column(db.Integer, db.ForeignKey('course_outcomes.id'), nullable=False)
    assessment_type = db.Column(db.String(50), nullable=False)  # Internal, External, Assignment, Lab
    threshold_marks = db.Column(db.Float, default=0)

    marks_entries = db.relationship('MarksEntry', backref='assessment', lazy='dynamic', cascade='all, delete-orphan')

class MarksEntry(db.Model):
    __tablename__ = 'marks_entries'
    id = db.Column(db.Integer, primary_key=True)
    assessment_id = db.Column(db.Integer, db.ForeignKey('assessments.id'), nullable=False)
    co_id = db.Column(db.Integer, db.ForeignKey('course_outcomes.id'), nullable=False)
    student_identifier = db.Column(db.String(50), nullable=False)
    marks = db.Column(db.Float, nullable=False)
