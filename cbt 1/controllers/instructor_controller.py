"""
Instructor Controller
Handles instructor dashboard: upload questions, set timer, view results, export Excel.
"""

from flask import Blueprint, render_template, request, redirect, url_for, session, send_file
from models.database import db
from models.exam import Exam, Question
from models.user import User, ExamAttempt
from functools import wraps
from io import BytesIO
from datetime import datetime
import json

from openpyxl import Workbook
from openpyxl.styles import (Font, PatternFill, Alignment, Border, Side,
                              GradientFill)
from openpyxl.utils import get_column_letter

instructor_bp = Blueprint('instructor', __name__, url_prefix='/instructor')


def instructor_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('auth.login'))
        if session.get('user_role') != 'instructor':
            return redirect(url_for('exam.dashboard'))
        return f(*args, **kwargs)
    return decorated


class InstructorManager:
    """Manager class for instructor operations."""

    @staticmethod
    def parse_uploaded_questions(file_content: str) -> list:
        questions = []
        blocks = file_content.strip().split('\n\n')
        option_map = {'A': 0, 'B': 1, 'C': 2, 'D': 3}
        for i, block in enumerate(blocks, 1):
            lines = [l.strip() for l in block.strip().splitlines() if l.strip()]
            q_text, options, correct_index = '', [], 0
            for line in lines:
                if line.upper().startswith('Q:'):
                    q_text = line[2:].strip()
                elif line.upper().startswith(('A:', 'B:', 'C:', 'D:')):
                    options.append(line[2:].strip())
                elif line.upper().startswith('ANS:'):
                    ans_key = line[4:].strip().upper()
                    correct_index = option_map.get(ans_key, 0)
            if q_text and len(options) >= 2:
                q = Question(q_text, options, correct_index, i)
                questions.append(q.to_dict())
        return questions

    @staticmethod
    def create_exam(title, description, time_limit, questions, instructor_id):
        exam = Exam(title=title, description=description,
                    time_limit_minutes=time_limit,
                    created_by=instructor_id, is_active=True)
        exam.set_questions(questions)
        Exam.query.update({'is_active': False})
        db.session.add(exam)
        db.session.commit()
        return exam

    @staticmethod
    def build_excel_report() -> BytesIO:
        """
        Build a formatted Excel workbook with one sheet per class,
        plus a summary sheet. Returns a BytesIO buffer.
        """
        # ── Gather data ──────────────────────────────────────────
        students = User.query.filter_by(role='student')\
            .order_by(User.class_name, User.full_name).all()

        # Group by class
        classes = {}
        for s in students:
            cls = s.class_name or 'Unassigned'
            classes.setdefault(cls, []).append(s)

        # ── Style constants ──────────────────────────────────────
        NAVY   = '1A3A6C'
        GOLD   = 'F4C430'
        WHITE  = 'FFFFFF'
        LIGHT  = 'EEF2F8'
        GREEN  = 'D4EDDA'
        RED    = 'F8D7DA'
        PASS_G = '155724'
        FAIL_R = '721C24'

        h_font   = Font(name='Arial', bold=True, color=WHITE, size=11)
        title_font = Font(name='Arial', bold=True, color=NAVY, size=13)
        sub_font = Font(name='Arial', color='555555', size=9)
        body_font = Font(name='Arial', size=10)
        bold_body = Font(name='Arial', bold=True, size=10)

        navy_fill = PatternFill('solid', fgColor=NAVY)
        gold_fill = PatternFill('solid', fgColor=GOLD)
        light_fill = PatternFill('solid', fgColor=LIGHT)
        green_fill = PatternFill('solid', fgColor=GREEN)
        red_fill   = PatternFill('solid', fgColor=RED)

        thin = Side(style='thin', color='CCCCCC')
        border = Border(left=thin, right=thin, top=thin, bottom=thin)
        center = Alignment(horizontal='center', vertical='center', wrap_text=True)
        left   = Alignment(horizontal='left', vertical='center')

        def col_w(ws, col, w): ws.column_dimensions[get_column_letter(col)].width = w

        wb = Workbook()

        # ── Summary Sheet ────────────────────────────────────────
        ws_sum = wb.active
        ws_sum.title = 'Summary'
        ws_sum.sheet_view.showGridLines = False

        # Title block
        ws_sum.merge_cells('A1:F1')
        ws_sum['A1'] = 'CDT EXAMINATION RESULTS — ALL CLASSES'
        ws_sum['A1'].font = Font(name='Arial', bold=True, color=WHITE, size=14)
        ws_sum['A1'].fill = navy_fill
        ws_sum['A1'].alignment = center
        ws_sum.row_dimensions[1].height = 32

        ws_sum.merge_cells('A2:F2')
        ws_sum['A2'] = f'Generated: {datetime.now().strftime("%d %B %Y  %H:%M")}'
        ws_sum['A2'].font = sub_font
        ws_sum['A2'].alignment = center
        ws_sum['A2'].fill = PatternFill('solid', fgColor='E8EDF5')
        ws_sum.row_dimensions[2].height = 18

        ws_sum.append([])  # spacer row

        # Header row
        hdrs = ['Class', 'Students Registered', 'Submissions', 'Avg Score (%)',
                'Highest (%)', 'Lowest (%)']
        ws_sum.append(hdrs)
        for c, h in enumerate(hdrs, 1):
            cell = ws_sum.cell(row=4, column=c)
            cell.font = h_font
            cell.fill = navy_fill
            cell.alignment = center
            cell.border = border
        ws_sum.row_dimensions[4].height = 22

        sum_row = 5
        for cls_name in sorted(classes.keys()):
            cls_students = classes[cls_name]
            submitted = [a for s in cls_students
                         for a in s.attempts if a.status == 'submitted']
            pcts = [round(a.score / a.total_questions * 100)
                    for a in submitted if a.total_questions > 0]
            avg  = f'=AVERAGE({get_column_letter(4)}{sum_row}:{get_column_letter(4)}{sum_row})' \
                   if not pcts else round(sum(pcts) / len(pcts)) if pcts else '—'
            high = max(pcts) if pcts else '—'
            low  = min(pcts) if pcts else '—'

            row_data = [cls_name, len(cls_students), len(submitted),
                        round(sum(pcts)/len(pcts)) if pcts else '—', high, low]
            ws_sum.append(row_data)
            for c in range(1, 7):
                cell = ws_sum.cell(row=sum_row, column=c)
                cell.font = body_font
                cell.border = border
                cell.alignment = center if c > 1 else left
                if sum_row % 2 == 0:
                    cell.fill = light_fill
            sum_row += 1

        col_w(ws_sum, 1, 22); col_w(ws_sum, 2, 22); col_w(ws_sum, 3, 16)
        col_w(ws_sum, 4, 18); col_w(ws_sum, 5, 16); col_w(ws_sum, 6, 16)

        # ── One sheet per class ──────────────────────────────────
        for cls_name in sorted(classes.keys()):
            safe_name = cls_name[:31].replace('/', '-').replace('\\', '-')
            ws = wb.create_sheet(title=safe_name)
            ws.sheet_view.showGridLines = False

            # Title
            ws.merge_cells('A1:G1')
            ws['A1'] = f'CLASS: {cls_name.upper()} — EXAM RESULTS'
            ws['A1'].font = Font(name='Arial', bold=True, color=WHITE, size=13)
            ws['A1'].fill = navy_fill
            ws['A1'].alignment = center
            ws.row_dimensions[1].height = 30

            ws.merge_cells('A2:G2')
            ws['A2'] = f'Generated on {datetime.now().strftime("%d %B %Y")}'
            ws['A2'].font = sub_font
            ws['A2'].alignment = center
            ws['A2'].fill = PatternFill('solid', fgColor='E8EDF5')
            ws.row_dimensions[2].height = 16
            ws.append([])

            # Column headers
            col_headers = ['#', 'Full Name', 'Email', 'Score',
                           'Total Qs', 'Percentage (%)', 'Result']
            ws.append(col_headers)
            for c, h in enumerate(col_headers, 1):
                cell = ws.cell(row=4, column=c)
                cell.font = h_font
                cell.fill = navy_fill
                cell.alignment = center
                cell.border = border
            ws.row_dimensions[4].height = 22

            cls_students = sorted(classes[cls_name], key=lambda s: s.full_name)
            data_start = 5

            for idx, student in enumerate(cls_students, 1):
                submitted = [a for a in student.attempts if a.status == 'submitted']
                best = max(submitted, key=lambda a: a.score or 0) if submitted else None

                if best and best.total_questions:
                    score    = best.score
                    total    = best.total_questions
                    pct      = round(score / total * 100)
                    result   = 'PASS' if pct >= 50 else 'FAIL'
                    r_fill   = green_fill if pct >= 50 else red_fill
                    r_color  = PASS_G if pct >= 50 else FAIL_R
                else:
                    score = total = pct = '—'
                    result = 'No Attempt'
                    r_fill = PatternFill('solid', fgColor='F5F5F5')
                    r_color = '888888'

                row_num = data_start + idx - 1
                row_vals = [idx, student.full_name, student.email,
                            score, total, pct, result]
                ws.append(row_vals)

                is_alt = idx % 2 == 0
                for c, val in enumerate(row_vals, 1):
                    cell = ws.cell(row=row_num, column=c)
                    cell.border = border
                    cell.alignment = center if c != 2 else left
                    if c == 7:
                        cell.font = Font(name='Arial', bold=True,
                                         color=r_color, size=10)
                        cell.fill = r_fill
                    else:
                        cell.font = body_font
                        cell.fill = light_fill if is_alt else PatternFill()

                ws.row_dimensions[row_num].height = 18

            # Totals row
            last_row = data_start + len(cls_students)
            ws.cell(last_row, 1, 'TOTALS').font = bold_body
            ws.cell(last_row, 2, f'{len(cls_students)} students').font = bold_body
            submitted_count = sum(
                1 for s in cls_students
                if any(a.status == 'submitted' for a in s.attempts)
            )
            ws.cell(last_row, 3, f'{submitted_count} submitted').font = bold_body
            for c in range(1, 8):
                cell = ws.cell(last_row, c)
                cell.fill = gold_fill
                cell.border = border
                cell.alignment = center

            col_w(ws, 1, 5); col_w(ws, 2, 28); col_w(ws, 3, 30)
            col_w(ws, 4, 10); col_w(ws, 5, 10); col_w(ws, 6, 16); col_w(ws, 7, 14)

        # Save to buffer
        buf = BytesIO()
        wb.save(buf)
        buf.seek(0)
        return buf


instructor_mgr = InstructorManager()


# ─── Routes ────────────────────────────────────────────────

@instructor_bp.route('/dashboard')
@instructor_required
def dashboard():
    active_exam = Exam.query.filter_by(is_active=True)\
        .order_by(Exam.created_at.desc()).first()
    recent_attempts = ExamAttempt.query\
        .filter_by(status='submitted')\
        .order_by(ExamAttempt.submitted_at.desc())\
        .limit(20).all()
    all_exams = Exam.query.order_by(Exam.created_at.desc()).all()

    # Class summary for dashboard
    from collections import defaultdict
    class_summary = defaultdict(lambda: {'count': 0, 'submitted': 0})
    for s in User.query.filter_by(role='student').all():
        cls = s.class_name or 'Unassigned'
        class_summary[cls]['count'] += 1
        if any(a.status == 'submitted' for a in s.attempts):
            class_summary[cls]['submitted'] += 1

    return render_template('instructor_dashboard.html',
                           active_exam=active_exam,
                           recent_attempts=recent_attempts,
                           all_exams=all_exams,
                           class_summary=dict(class_summary))


@instructor_bp.route('/upload', methods=['GET', 'POST'])
@instructor_required
def upload_exam():
    error = None
    success = None
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        description = request.form.get('description', '').strip()
        try:
            time_limit = int(request.form.get('time_limit', 30))
        except ValueError:
            time_limit = 30
        uploaded_file = request.files.get('questions_file')
        if not title:
            error = 'Exam title is required.'
        elif not uploaded_file or uploaded_file.filename == '':
            error = 'Please upload a questions file.'
        else:
            content = uploaded_file.read().decode('utf-8', errors='ignore')
            questions = instructor_mgr.parse_uploaded_questions(content)
            if not questions:
                error = 'No valid questions found. Check your file format.'
            else:
                exam = instructor_mgr.create_exam(
                    title, description, time_limit, questions, session['user_id'])
                success = f'Exam "{exam.title}" created with {exam.question_count()} questions and is now active.'
    return render_template('upload_exam.html', error=error, success=success)


@instructor_bp.route('/exam/<int:exam_id>/toggle')
@instructor_required
def toggle_exam(exam_id):
    exam = Exam.query.get_or_404(exam_id)
    if not exam.is_active:
        Exam.query.update({'is_active': False})
        exam.is_active = True
    else:
        exam.is_active = False
    db.session.commit()
    return redirect(url_for('instructor.dashboard'))


@instructor_bp.route('/students')
@instructor_required
def students():
    all_students = User.query.filter_by(role='student')\
        .order_by(User.class_name, User.full_name).all()

    # Group by class for display
    from collections import defaultdict
    by_class = defaultdict(list)
    for s in all_students:
        by_class[s.class_name or 'Unassigned'].append(s)

    return render_template('students.html',
                           students=all_students,
                           by_class=dict(sorted(by_class.items())))


@instructor_bp.route('/export/excel')
@instructor_required
def export_excel():
    """Generate and download the Excel results report grouped by class."""
    buf = instructor_mgr.build_excel_report()
    filename = f'CDT_Results_{datetime.now().strftime("%Y%m%d_%H%M")}.xlsx'
    return send_file(
        buf,
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        as_attachment=True,
        download_name=filename
    )
