from datetime import date

from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for
)
from flask_login import current_user, login_required

from database import get_db


admin_bp = Blueprint(
    "admin",
    __name__
)


def require_admin():
    if not current_user.is_authenticated:
        abort(401)

    if current_user["role"] != "admin":
        abort(403)


@admin_bp.route("/admin/dashboard")
@login_required
def dashboard():
    require_admin()

    db = get_db()

    stats = {
        "total_courses": db.execute(
            "SELECT COUNT(*) AS total FROM courses"
        ).fetchone()["total"],

        "total_examinations": db.execute(
            "SELECT COUNT(*) AS total FROM examinations"
        ).fetchone()["total"],

        "total_examiners": db.execute(
            """
            SELECT COUNT(*) AS total
            FROM users
            WHERE role = 'examiner'
            """
        ).fetchone()["total"],

        "total_students": db.execute(
            """
            SELECT COUNT(*) AS total
            FROM users
            WHERE role = 'student'
            """
        ).fetchone()["total"],

        "total_slots": db.execute(
            "SELECT COUNT(*) AS total FROM examination_slots"
        ).fetchone()["total"],

        "total_bookings": db.execute(
            "SELECT COUNT(*) AS total FROM bookings"
        ).fetchone()["total"]
    }

    upcoming_examinations = db.execute(
        """
        SELECT
            e.*,
            c.course_name,
            u.name AS examiner_name
        FROM examinations e
        JOIN courses c
            ON c.id = e.course_id
        LEFT JOIN users u
            ON u.id = e.examiner_id
        WHERE e.booking_end >= ?
        ORDER BY e.booking_start ASC
        LIMIT 5
        """,
        (date.today().isoformat(),)
    ).fetchall()

    return render_template(
        "admin/dashboard.html",
        stats=stats,
        upcoming_examinations=upcoming_examinations
    )


@admin_bp.route("/admin/courses")
@login_required
def courses():
    require_admin()

    db = get_db()

    search = request.args.get(
        "search",
        ""
    ).strip()

    edit_id = request.args.get(
        "edit",
        ""
    ).strip()

    edit_course = None

    if edit_id:
        edit_course = db.execute(
            """
            SELECT *
            FROM courses
            WHERE id = ?
            """,
            (edit_id,)
        ).fetchone()

    if search:
        course_list = db.execute(
            """
            SELECT *
            FROM courses
            WHERE course_code LIKE ?
                OR course_name LIKE ?
                OR CAST(id AS TEXT) LIKE ?
            ORDER BY course_name ASC
            """,
            (
                f"%{search}%",
                f"%{search}%",
                f"%{search}%"
            )
        ).fetchall()

    else:
        course_list = db.execute(
            """
            SELECT *
            FROM courses
            ORDER BY course_name ASC
            """
        ).fetchall()

    return render_template(
        "admin/courses.html",
        courses=course_list,
        edit_course=edit_course,
        search=search
    )


@admin_bp.route(
    "/admin/courses/create",
    methods=["POST"]
)
@login_required
def create_course():
    require_admin()

    db = get_db()

    course_code = request.form.get(
        "course_code",
        ""
    ).strip().upper()

    course_name = request.form.get(
        "course_name",
        ""
    ).strip()

    description = request.form.get(
        "description",
        ""
    ).strip()

    status = request.form.get(
        "status",
        "active"
    ).strip()

    if not course_code or not course_name:
        flash(
            "Course code and course name are required.",
            "danger"
        )

        return redirect(url_for("admin.courses"))

    try:
        db.execute(
            """
            INSERT INTO courses (
                course_code,
                course_name,
                description,
                status
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                course_code,
                course_name,
                description,
                status
            )
        )

        db.commit()

        flash(
            "Course created successfully.",
            "success"
        )

    except Exception:
        db.rollback()

        flash(
            "Course code already exists. Please use a different course code.",
            "danger"
        )

    return redirect(url_for("admin.courses"))


@admin_bp.route(
    "/admin/courses/<int:course_id>/edit",
    methods=["POST"]
)
@login_required
def edit_course(course_id):
    require_admin()

    db = get_db()

    course_code = request.form.get(
        "course_code",
        ""
    ).strip().upper()

    course_name = request.form.get(
        "course_name",
        ""
    ).strip()

    description = request.form.get(
        "description",
        ""
    ).strip()

    status = request.form.get(
        "status",
        "active"
    ).strip()

    if not course_code or not course_name:
        flash(
            "Course code and course name are required.",
            "danger"
        )

        return redirect(url_for("admin.courses"))

    db.execute(
        """
        UPDATE courses
        SET course_code = ?,
            course_name = ?,
            description = ?,
            status = ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (
            course_code,
            course_name,
            description,
            status,
            course_id
        )
    )

    db.commit()

    flash(
        "Course updated successfully.",
        "success"
    )

    return redirect(url_for("admin.courses"))


@admin_bp.route(
    "/admin/courses/<int:course_id>/delete",
    methods=["POST"]
)
@login_required
def delete_course(course_id):
    require_admin()

    db = get_db()

    examination_count = db.execute(
        """
        SELECT COUNT(*) AS total
        FROM examinations
        WHERE course_id = ?
        """,
        (course_id,)
    ).fetchone()["total"]

    if examination_count > 0:
        db.execute(
            """
            UPDATE courses
            SET status = 'inactive',
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (course_id,)
        )

        db.commit()

        flash(
            "Course has examinations and was marked inactive instead of deleted.",
            "warning"
        )

    else:
        db.execute(
            """
            DELETE FROM courses
            WHERE id = ?
            """,
            (course_id,)
        )

        db.commit()

        flash(
            "Course deleted successfully.",
            "success"
        )

    return redirect(url_for("admin.courses"))


@admin_bp.route("/admin/examinations")
@login_required
def examinations():
    require_admin()

    db = get_db()

    search = request.args.get(
        "search",
        ""
    ).strip()

    edit_id = request.args.get(
        "edit",
        ""
    ).strip()

    edit_examination = None

    if edit_id:
        edit_examination = db.execute(
            """
            SELECT *
            FROM examinations
            WHERE id = ?
            """,
            (edit_id,)
        ).fetchone()

    courses = db.execute(
        """
        SELECT *
        FROM courses
        WHERE status = 'active'
        ORDER BY course_name ASC
        """
    ).fetchall()

    examiners = db.execute(
        """
        SELECT *
        FROM users
        WHERE role = 'examiner'
            AND status = 'approved'
        ORDER BY name ASC
        """
    ).fetchall()

    if search:
        examination_list = db.execute(
            """
            SELECT
                e.*,
                c.course_name,
                u.name AS examiner_name
            FROM examinations e
            JOIN courses c
                ON c.id = e.course_id
            LEFT JOIN users u
                ON u.id = e.examiner_id
            WHERE e.name LIKE ?
                OR c.course_name LIKE ?
                OR CAST(e.id AS TEXT) LIKE ?
            ORDER BY e.created_at DESC
            """,
            (
                f"%{search}%",
                f"%{search}%",
                f"%{search}%"
            )
        ).fetchall()

    else:
        examination_list = db.execute(
            """
            SELECT
                e.*,
                c.course_name,
                u.name AS examiner_name
            FROM examinations e
            JOIN courses c
                ON c.id = e.course_id
            LEFT JOIN users u
                ON u.id = e.examiner_id
            ORDER BY e.created_at DESC
            """
        ).fetchall()

    return render_template(
        "admin/examinations.html",
        examinations=examination_list,
        courses=courses,
        examiners=examiners,
        edit_examination=edit_examination,
        search=search
    )


@admin_bp.route(
    "/admin/examinations/create",
    methods=["POST"]
)
@login_required
def create_examination():
    require_admin()

    db = get_db()

    course_id = request.form.get("course_id")
    examiner_id = request.form.get("examiner_id")
    name = request.form.get("name", "").strip()
    exam_type = request.form.get("exam_type")
    duration_minutes = request.form.get("duration_minutes")
    maximum_marks = request.form.get("maximum_marks")
    slot_creation_start = request.form.get("slot_creation_start")
    slot_creation_end = request.form.get("slot_creation_end")
    booking_start = request.form.get("booking_start")
    booking_end = request.form.get("booking_end")
    description = request.form.get("description", "").strip()
    status = request.form.get("status", "draft")

    if not all(
        [
            course_id,
            examiner_id,
            name,
            exam_type,
            duration_minutes,
            maximum_marks,
            slot_creation_start,
            slot_creation_end,
            booking_start,
            booking_end
        ]
    ):
        flash(
            "All required examination fields must be filled.",
            "danger"
        )

        return redirect(url_for("admin.examinations"))

    if (
        slot_creation_start > slot_creation_end
        or booking_start > booking_end
    ):
        flash(
            "Start dates cannot be after end dates.",
            "danger"
        )

        return redirect(url_for("admin.examinations"))

    db.execute(
        """
        INSERT INTO examinations (
            course_id,
            examiner_id,
            name,
            exam_type,
            duration_minutes,
            maximum_marks,
            slot_creation_start,
            slot_creation_end,
            booking_start,
            booking_end,
            description,
            status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            course_id,
            examiner_id,
            name,
            exam_type,
            duration_minutes,
            maximum_marks,
            slot_creation_start,
            slot_creation_end,
            booking_start,
            booking_end,
            description,
            status
        )
    )

    db.commit()

    flash(
        "Examination created successfully.",
        "success"
    )

    return redirect(url_for("admin.examinations"))


@admin_bp.route(
    "/admin/examinations/<int:examination_id>/edit",
    methods=["POST"]
)
@login_required
def edit_examination(examination_id):
    require_admin()

    db = get_db()

    db.execute(
        """
        UPDATE examinations
        SET course_id = ?,
            examiner_id = ?,
            name = ?,
            exam_type = ?,
            duration_minutes = ?,
            maximum_marks = ?,
            slot_creation_start = ?,
            slot_creation_end = ?,
            booking_start = ?,
            booking_end = ?,
            description = ?,
            status = ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (
            request.form.get("course_id"),
            request.form.get("examiner_id"),
            request.form.get("name", "").strip(),
            request.form.get("exam_type"),
            request.form.get("duration_minutes"),
            request.form.get("maximum_marks"),
            request.form.get("slot_creation_start"),
            request.form.get("slot_creation_end"),
            request.form.get("booking_start"),
            request.form.get("booking_end"),
            request.form.get("description", "").strip(),
            request.form.get("status", "draft"),
            examination_id
        )
    )

    db.commit()

    flash(
        "Examination updated successfully.",
        "success"
    )

    return redirect(url_for("admin.examinations"))


@admin_bp.route(
    "/admin/examinations/<int:examination_id>/delete",
    methods=["POST"]
)
@login_required
def delete_examination(examination_id):
    require_admin()

    db = get_db()

    examination = db.execute(
        """
        SELECT id
        FROM examinations
        WHERE id = ?
        """,
        (examination_id,)
    ).fetchone()

    if not examination:
        abort(404)

    slot_count = db.execute(
        """
        SELECT COUNT(*) AS total
        FROM examination_slots
        WHERE examination_id = ?
        """,
        (examination_id,)
    ).fetchone()["total"]

    booking_count = db.execute(
        """
        SELECT COUNT(*) AS total
        FROM bookings
        WHERE examination_id = ?
        """,
        (examination_id,)
    ).fetchone()["total"]

    rubric_count = db.execute(
        """
        SELECT COUNT(*) AS total
        FROM rubric_criteria
        WHERE examination_id = ?
        """,
        (examination_id,)
    ).fetchone()["total"]

    if (
        slot_count > 0
        or booking_count > 0
        or rubric_count > 0
    ):
        db.execute(
            """
            UPDATE examinations
            SET status = 'inactive',
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (examination_id,)
        )

        db.commit()

        flash(
            "This examination has related slots, bookings, or rubric criteria. "
            "It has been marked inactive instead of deleted.",
            "warning"
        )

    else:
        db.execute(
            """
            DELETE FROM examinations
            WHERE id = ?
            """,
            (examination_id,)
        )

        db.commit()

        flash(
            "Examination deleted successfully.",
            "success"
        )

    return redirect(url_for("admin.examinations"))


@admin_bp.route("/admin/rubrics")
@login_required
def rubrics():
    require_admin()

    db = get_db()

    examination_id = request.args.get(
        "examination_id",
        ""
    ).strip()

    edit_id = request.args.get(
        "edit",
        ""
    ).strip()

    edit_criterion = None

    if edit_id:
        edit_criterion = db.execute(
            """
            SELECT *
            FROM rubric_criteria
            WHERE id = ?
            """,
            (edit_id,)
        ).fetchone()

    examinations = db.execute(
        """
        SELECT id, name
        FROM examinations
        ORDER BY name ASC
        """
    ).fetchall()

    if examination_id:
        criteria = db.execute(
            """
            SELECT
                rc.*,
                e.name AS examination_name
            FROM rubric_criteria rc
            JOIN examinations e
                ON e.id = rc.examination_id
            WHERE rc.examination_id = ?
            ORDER BY rc.id DESC
            """,
            (examination_id,)
        ).fetchall()

    else:
        criteria = db.execute(
            """
            SELECT
                rc.*,
                e.name AS examination_name
            FROM rubric_criteria rc
            JOIN examinations e
                ON e.id = rc.examination_id
            ORDER BY rc.id DESC
            """
        ).fetchall()

    return render_template(
        "admin/rubrics.html",
        criteria=criteria,
        examinations=examinations,
        edit_criterion=edit_criterion,
        selected_examination_id=examination_id
    )


@admin_bp.route(
    "/admin/rubrics/create",
    methods=["POST"]
)
@login_required
def create_rubric():
    require_admin()

    db = get_db()

    examination_id = request.form.get("examination_id")
    criterion_name = request.form.get(
        "criterion_name",
        ""
    ).strip()

    maximum_marks = request.form.get("maximum_marks")
    weightage = request.form.get("weightage") or None
    description = request.form.get("description", "").strip()
    status = request.form.get("status", "active")

    if not all(
        [
            examination_id,
            criterion_name,
            maximum_marks
        ]
    ):
        flash(
            "Examination, criterion name, and maximum marks are required.",
            "danger"
        )

        return redirect(url_for("admin.rubrics"))

    db.execute(
        """
        INSERT INTO rubric_criteria (
            examination_id,
            criterion_name,
            maximum_marks,
            weightage,
            description,
            status
        )
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            examination_id,
            criterion_name,
            maximum_marks,
            weightage,
            description,
            status
        )
    )

    db.commit()

    flash(
        "Rubric criterion created successfully.",
        "success"
    )

    return redirect(url_for("admin.rubrics"))


@admin_bp.route(
    "/admin/rubrics/<int:criterion_id>/edit",
    methods=["POST"]
)
@login_required
def edit_rubric(criterion_id):
    require_admin()

    db = get_db()

    db.execute(
        """
        UPDATE rubric_criteria
        SET examination_id = ?,
            criterion_name = ?,
            maximum_marks = ?,
            weightage = ?,
            description = ?,
            status = ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (
            request.form.get("examination_id"),
            request.form.get("criterion_name", "").strip(),
            request.form.get("maximum_marks"),
            request.form.get("weightage") or None,
            request.form.get("description", "").strip(),
            request.form.get("status", "active"),
            criterion_id
        )
    )

    db.commit()

    flash(
        "Rubric criterion updated successfully.",
        "success"
    )

    return redirect(url_for("admin.rubrics"))


@admin_bp.route(
    "/admin/rubrics/<int:criterion_id>/delete",
    methods=["POST"]
)
@login_required
def delete_rubric(criterion_id):
    require_admin()

    db = get_db()

    evaluation_count = db.execute(
        """
        SELECT COUNT(*) AS total
        FROM evaluation_marks
        WHERE rubric_criteria_id = ?
        """,
        (criterion_id,)
    ).fetchone()["total"]

    if evaluation_count > 0:
        db.execute(
            """
            UPDATE rubric_criteria
            SET status = 'inactive',
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (criterion_id,)
        )

        db.commit()

        flash(
            "Rubric criterion has evaluation marks and was marked inactive instead of deleted.",
            "warning"
        )

    else:
        db.execute(
            """
            DELETE FROM rubric_criteria
            WHERE id = ?
            """,
            (criterion_id,)
        )

        db.commit()

        flash(
            "Rubric criterion deleted successfully.",
            "success"
        )

    return redirect(url_for("admin.rubrics"))


@admin_bp.route("/admin/examiners")
@login_required
def examiners():
    require_admin()

    db = get_db()

    search = request.args.get(
        "search",
        ""
    ).strip()

    status = request.args.get(
        "status",
        ""
    ).strip()

    query = """
        SELECT *
        FROM users
        WHERE role = 'examiner'
    """

    parameters = []

    if search:
        query += """
            AND (
                name LIKE ?
                OR email LIKE ?
                OR department LIKE ?
                OR CAST(id AS TEXT) LIKE ?
            )
        """

        search_term = f"%{search}%"

        parameters.extend(
            [
                search_term,
                search_term,
                search_term,
                search_term
            ]
        )

    if status:
        query += """
            AND status = ?
        """

        parameters.append(status)

    query += """
        ORDER BY
            CASE
                WHEN status = 'pending' THEN 1
                WHEN status = 'approved' THEN 2
                ELSE 3
            END,
            name ASC
    """

    examiner_list = db.execute(
        query,
        parameters
    ).fetchall()

    return render_template(
        "admin/examiners.html",
        examiners=examiner_list,
        search=search,
        selected_status=status
    )


@admin_bp.route(
    "/admin/examiners/<int:examiner_id>/approve",
    methods=["POST"]
)
@login_required
def approve_examiner(examiner_id):
    require_admin()

    db = get_db()

    db.execute(
        """
        UPDATE users
        SET status = 'approved',
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
            AND role = 'examiner'
        """,
        (examiner_id,)
    )

    db.commit()

    flash(
        "Examiner approved successfully.",
        "success"
    )

    return redirect(url_for("admin.examiners"))


@admin_bp.route(
    "/admin/examiners/<int:examiner_id>/deactivate",
    methods=["POST"]
)
@login_required
def deactivate_examiner(examiner_id):
    require_admin()

    db = get_db()

    db.execute(
        """
        UPDATE users
        SET status = 'disabled',
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
            AND role = 'examiner'
        """,
        (examiner_id,)
    )

    db.commit()

    flash(
        "Examiner deactivated successfully.",
        "warning"
    )

    return redirect(url_for("admin.examiners"))


@admin_bp.route("/admin/students")
@login_required
def students():
    require_admin()

    db = get_db()

    search = request.args.get(
        "search",
        ""
    ).strip()

    if search:
        student_list = db.execute(
            """
            SELECT *
            FROM users
            WHERE role = 'student'
                AND (
                    name LIKE ?
                    OR email LIKE ?
                    OR department LIKE ?
                    OR CAST(id AS TEXT) LIKE ?
                )
            ORDER BY name ASC
            """,
            (
                f"%{search}%",
                f"%{search}%",
                f"%{search}%",
                f"%{search}%"
            )
        ).fetchall()

    else:
        student_list = db.execute(
            """
            SELECT *
            FROM users
            WHERE role = 'student'
            ORDER BY name ASC
            """
        ).fetchall()

    return render_template(
        "admin/students.html",
        students=student_list,
        search=search
    )


@admin_bp.route("/admin/examination-slots")
@login_required
def examination_slots():
    require_admin()

    db = get_db()

    examination_id = request.args.get(
        "examination_id",
        ""
    ).strip()

    status = request.args.get(
        "status",
        ""
    ).strip()

    query = """
        SELECT
            es.*,
            e.name AS examination_name,
            u.name AS examiner_name,
            (
                SELECT COUNT(*)
                FROM bookings b
                WHERE b.slot_id = es.id
                    AND b.status IN ('booked', 'rescheduled')
            ) AS booked_seats
        FROM examination_slots es
        JOIN examinations e
            ON e.id = es.examination_id
        LEFT JOIN users u
            ON u.id = es.examiner_id
        WHERE 1 = 1
    """

    parameters = []

    if examination_id:
        query += """
            AND es.examination_id = ?
        """

        parameters.append(examination_id)

    if status:
        query += """
            AND es.status = ?
        """

        parameters.append(status)

    query += """
        ORDER BY es.slot_date ASC, es.start_time ASC
    """

    slots = db.execute(
        query,
        parameters
    ).fetchall()

    examinations = db.execute(
        """
        SELECT id, name
        FROM examinations
        ORDER BY name ASC
        """
    ).fetchall()

    return render_template(
        "admin/examination_slots.html",
        slots=slots,
        examinations=examinations,
        selected_examination_id=examination_id,
        selected_status=status
    )


@admin_bp.route("/admin/examination-bookings")
@login_required
def examination_bookings():
    require_admin()

    db = get_db()

    search = request.args.get(
        "search",
        ""
    ).strip()

    examination_id = request.args.get(
        "examination_id",
        ""
    ).strip()

    status = request.args.get(
        "status",
        ""
    ).strip()

    query = """
        SELECT
            b.*,
            student.name AS student_name,
            student.email AS student_email,
            e.name AS examination_name,
            examiner.name AS examiner_name,
            es.slot_date,
            es.start_time,
            es.end_time
        FROM bookings b
        JOIN users student
            ON student.id = b.student_id
        JOIN examination_slots es
            ON es.id = b.slot_id
        JOIN examinations e
            ON e.id = es.examination_id
        LEFT JOIN users examiner
            ON examiner.id = es.examiner_id
        WHERE 1 = 1
    """

    parameters = []

    if search:
        query += """
            AND (
                student.name LIKE ?
                OR student.email LIKE ?
                OR CAST(b.id AS TEXT) LIKE ?
            )
        """

        search_term = f"%{search}%"

        parameters.extend(
            [
                search_term,
                search_term,
                search_term
            ]
        )

    if examination_id:
        query += """
            AND e.id = ?
        """

        parameters.append(examination_id)

    if status:
        query += """
            AND b.status = ?
        """

        parameters.append(status)

    query += """
        ORDER BY b.created_at DESC
    """

    bookings = db.execute(
        query,
        parameters
    ).fetchall()

    examinations = db.execute(
        """
        SELECT id, name
        FROM examinations
        ORDER BY name ASC
        """
    ).fetchall()

    return render_template(
        "admin/examination_bookings.html",
        bookings=bookings,
        examinations=examinations,
        search=search,
        selected_examination_id=examination_id,
        selected_status=status
    )


@admin_bp.route(
    "/admin/bookings/<int:booking_id>/reschedule",
    methods=["GET", "POST"]
)
@login_required
def reschedule_booking(booking_id):
    require_admin()

    db = get_db()

    booking = db.execute(
        """
        SELECT
            b.*,
            student.name AS student_name,
            e.name AS examination_name,
            es.slot_date,
            es.start_time,
            es.end_time
        FROM bookings b
        JOIN users student
            ON student.id = b.student_id
        JOIN examination_slots es
            ON es.id = b.slot_id
        JOIN examinations e
            ON e.id = es.examination_id
        WHERE b.id = ?
        """,
        (booking_id,)
    ).fetchone()

    if not booking:
        abort(404)

    available_slots = db.execute(
        """
        SELECT
            es.*,
            e.name AS examination_name,
            (
                SELECT COUNT(*)
                FROM bookings b
                WHERE b.slot_id = es.id
                    AND b.status IN ('booked', 'rescheduled')
            ) AS booked_seats
        FROM examination_slots es
        JOIN examinations e
            ON e.id = es.examination_id
        WHERE e.id = ?
            AND es.id != ?
            AND es.status = 'available'
            AND es.slot_date >= ?
        ORDER BY es.slot_date ASC, es.start_time ASC
        """,
        (
            booking["examination_id"],
            booking["slot_id"],
            date.today().isoformat()
        )
    ).fetchall()

    if request.method == "POST":
        new_slot_id = request.form.get("new_slot_id")

        new_slot = db.execute(
            """
            SELECT *
            FROM examination_slots
            WHERE id = ?
                AND status = 'available'
            """,
            (new_slot_id,)
        ).fetchone()

        if not new_slot:
            flash(
                "Selected slot is not available.",
                "danger"
            )

            return redirect(
                url_for(
                    "admin.reschedule_booking",
                    booking_id=booking_id
                )
            )

        booked_count = db.execute(
            """
            SELECT COUNT(*) AS total
            FROM bookings
            WHERE slot_id = ?
                AND status IN ('booked', 'rescheduled')
            """,
            (new_slot_id,)
        ).fetchone()["total"]

        if booked_count >= new_slot["maximum_capacity"]:
            flash(
                "Selected slot is full.",
                "danger"
            )

            return redirect(
                url_for(
                    "admin.reschedule_booking",
                    booking_id=booking_id
                )
            )

        db.execute(
            """
            UPDATE bookings
            SET slot_id = ?,
                rescheduled_from_slot_id = ?,
                status = 'rescheduled',
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                new_slot_id,
                booking["slot_id"],
                booking_id
            )
        )

        db.commit()

        flash(
            "Booking rescheduled successfully.",
            "success"
        )

        return redirect(url_for("admin.examination_bookings"))

    return render_template(
        "admin/reschedule_booking.html",
        booking=booking,
        available_slots=available_slots
    )


@admin_bp.route(
    "/admin/bookings/<int:booking_id>/change-examiner",
    methods=["GET", "POST"]
)
@login_required
def change_booking_examiner(booking_id):
    require_admin()

    db = get_db()

    booking = db.execute(
        """
        SELECT
            b.*,
            student.name AS student_name,
            e.name AS examination_name,
            es.examiner_id,
            es.slot_date,
            es.start_time,
            es.end_time
        FROM bookings b
        JOIN users student
            ON student.id = b.student_id
        JOIN examination_slots es
            ON es.id = b.slot_id
        JOIN examinations e
            ON e.id = es.examination_id
        WHERE b.id = ?
        """,
        (booking_id,)
    ).fetchone()

    if not booking:
        abort(404)

    available_examiners = db.execute(
        """
        SELECT id, name, email
        FROM users
        WHERE role = 'examiner'
            AND status = 'approved'
            AND id != ?
        ORDER BY name ASC
        """,
        (booking["examiner_id"] or 0,)
    ).fetchall()

    if request.method == "POST":
        new_examiner_id = request.form.get("new_examiner_id")

        if not new_examiner_id:
            flash(
                "Please select a new examiner.",
                "danger"
            )

            return redirect(
                url_for(
                    "admin.change_booking_examiner",
                    booking_id=booking_id
                )
            )

        db.execute(
            """
            UPDATE examination_slots
            SET examiner_id = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                new_examiner_id,
                booking["slot_id"]
            )
        )

        db.commit()

        flash(
            "Examiner changed successfully.",
            "success"
        )

        return redirect(url_for("admin.examination_bookings"))

    return render_template(
        "admin/change_examiner.html",
        booking=booking,
        available_examiners=available_examiners
    )