# Outcome Analysis Platform

A role-based full-stack web application for institutions to define Program Outcomes (POs), Course Outcomes (COs), perform CO–PO mapping, enter assessment marks, and visualize attainment analytics.

## Tech Stack

- **Frontend:** HTML, CSS, JavaScript
- **Backend:** Python (Flask)
- **Database:** SQLite
- **Authentication:** Flask session-based login (Flask-Login)
- **Charts:** Chart.js

## Setup

1. Create virtual environment (recommended):
   ```bash
   python -m venv venv
   venv\Scripts\activate   # Windows
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Run the application:
   ```bash
   python app.py
   ```

4. Open http://localhost:5000

## Default Admin Login

- **Email:** admin@outcome.com
- **Password:** admin123

## Pages

| Page | Role | Description |
|------|------|-------------|
| Login | Public | Admin → Admin Dashboard, Faculty → Faculty Dashboard |
| Faculty Registration | Public | Register new faculty (prevents duplicate email) |
| Admin Dashboard | Admin | Manage Faculty, Departments, POs, Analytics |
| Faculty Management | Admin | View, activate/deactivate, assign departments |
| Department Management | Admin | Add, view departments |
| PO Management | Admin | Add, edit, delete POs with target attainment |
| Faculty Dashboard | Faculty | Course, CO, Mapping, Marks, Analytics |
| Course Management | Faculty | Add courses (code, name, semester) |
| CO Management | Faculty | Add, edit, delete course outcomes |
| CO–PO Mapping | Faculty | Matrix mapping (1=Low, 2=Medium, 3=High) |
| Assessment & Marks | Faculty | Enter marks by CO, assessment type, threshold |
| Analytics | Both | CO/PO attainment, target vs achieved charts |
