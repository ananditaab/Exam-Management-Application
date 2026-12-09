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


examiner_bp = Blueprint("examiner", __name__)


def require_examiner():
    if not current_user.is_authenticated:
        abort(401)

    if current_user["role"] != "examiner":
        abort(403)

    if current_user["status"] != "approved":
        abort(403)


@examiner_bp.route("/examiner/dashboard")
@login_required
def dashboard():
    require_examiner()
    db = get_db()
    examiner_id = current_user["id"]

    assigned_examinations = db.execute(
        "SELECT COUNT(*) AS total FROM examinations WHERE examiner_id = ?",
        (examiner_id,)
    ).fetchone()["total"]

    created_slots = db.execute(
        """
        SELECT COUNT(*) AS total
        FROM examination_slots
        WHERE examiner_id = ?
        """,
        (examiner_id,)
    ).fetchone()["total"]

    booked_students = db.execute(
        """
        SELECT COUNT(*) AS total
        FROM bookings b
        JOIN examination_slots es ON es.id = b.slot_id
        WHERE es.examiner_id = ?
            AND b.status IN ('booked', 'rescheduled')
        """,
        (examiner_id,)
    ).fetchone()["total"]

    pending_evaluations = db.execute(
        """
        SELECT COUNT(*) AS total
        FROM bookings b
        JOIN examination_slots es ON es.id = b.slot_id
        LEFT JOIN evaluations ev ON ev.booking_id = b.id
        WHERE es.examiner_id = ?
            AND b.status IN ('booked', 'rescheduled')
            AND ev.id IS NULL
        """,
        (examiner_id,)
    ).fetchone()["total"]

    completed_evaluations = db.execute(
        """
        SELECT COUNT(*) AS total
        FROM evaluations ev
        JOIN bookings b ON b.id = ev.booking_id
        JOIN examination_slots es ON es.id = b.slot_id
        WHERE es.examiner_id = ?
            AND ev.status = 'published'
        """,
        (examiner_id,)
    ).fetchone()["total"]

    upcoming_slots = db.execute(
        """
        SELECT
            es.*,
            e.name AS examination_name,
            (
                SELECT COUNT(*)
                FROM bookings b
                WHERE b.slot_id = es.id
                    AND b.status IN ('booked', 'rescheduled')
            ) AS booked_seats,
            (
                es.maximum_capacity -
                (
                    SELECT COUNT(*)
                    FROM bookings b
                    WHERE b.slot_id = es.id
                        AND b.status IN ('booked', 'rescheduled')
                )
            ) AS available_seats
        FROM examination_slots es
        JOIN examinations e ON e.id = es.examination_id
        WHERE es.examiner_id = ?
            AND es.slot_date >= ?
        ORDER BY es.slot_date, es.start_time
        LIMIT 5
        """,
        (
            examiner_id,
            date.today().isoformat()
        )
    ).fetchall()

    pending_students = db.execute(
        """
        SELECT
            b.id AS booking_id,
            student.name AS student_name,
            student.email AS student_email,
            e.name AS examination_name,
            es.slot_date,
            es.start_time,
            es.end_time
        FROM bookings b
        JOIN users student ON student.id = b.student_id
        JOIN examination_slots es ON es.id = b.slot_id
        JOIN examinations e ON e.id = es.examination_id
        LEFT JOIN evaluations ev ON ev.booking_id = b.id
        WHERE es.examiner_id = ?
            AND b.status IN ('booked', 'rescheduled')
            AND ev.id IS NULL
        ORDER BY es.slot_date, es.start_time
        LIMIT 5
        """,
        (examiner_id,)
    ).fetchall()

    stats = {
        "assigned_examinations": assigned_examinations,
        "created_slots": created_slots,
        "booked_students": booked_students,
        "pending_evaluations": pending_evaluations,
        "completed_evaluations": completed_evaluations
    }

    return render_template(
        "examiner/dashboard.html",
        stats=stats,
        upcoming_slots=upcoming_slots,
        pending_students=pending_students
    )


@examiner_bp.route("/examiner/examinations")
@login_required
def examinations():
    require_examiner()
    db = get_db()
    examiner_id = current_user["id"]

    examination_list = db.execute(
        """
        SELECT
            e.*,
            c.course_name,
            (
                SELECT COUNT(*)
                FROM bookings b
                JOIN examination_slots es ON es.id = b.slot_id
                WHERE es.examination_id = e.id
                    AND b.status IN ('booked', 'rescheduled')
            ) AS total_students,
            (
                SELECT COUNT(*)
                FROM evaluations ev
                JOIN bookings b ON b.id = ev.booking_id
                JOIN examination_slots es ON es.id = b.slot_id
                WHERE es.examination_id = e.id
            ) AS evaluated_students
        FROM examinations e
        JOIN courses c ON c.id = e.course_id
        WHERE e.examiner_id = ?
        ORDER BY e.created_at DESC
        """,
        (examiner_id,)
    ).fetchall()

    return render_template(
        "examiner/examinations.html",
        examinations=examination_list
    )


@examiner_bp.route("/examiner/examination-slots")
@login_required
def examinationslots():
    require_examiner()
    db = get_db()
    examiner_id = current_user["id"]

    slots = db.execute(
        """
        SELECT
            es.*,
            e.name AS examination_name,
            (
                SELECT COUNT(*)
                FROM bookings b
                WHERE b.slot_id = es.id
                    AND b.status IN ('booked', 'rescheduled')
            ) AS booked_seats,
            (
                es.maximum_capacity -
                (
                    SELECT COUNT(*)
                    FROM bookings b
                    WHERE b.slot_id = es.id
                        AND b.status IN ('booked', 'rescheduled')
                )
            ) AS available_seats
        FROM examination_slots es
        JOIN examinations e ON e.id = es.examination_id
        WHERE es.examiner_id = ?
        ORDER BY es.slot_date, es.start_time
        """,
        (examiner_id,)
    ).fetchall()

    examinations = db.execute(
        """
        SELECT id, name
        FROM examinations
        WHERE examiner_id = ?
        ORDER BY name
        """,
        (examiner_id,)
    ).fetchall()

    return render_template(
        "examiner/examinationslot.html",
        slots=slots,
        examinations=examinations
    )


@examiner_bp.route(
    "/examiner/examination-slots/create",
    methods=["GET", "POST"]
)
@login_required
def createslot():
    require_examiner()
    db = get_db()
    examiner_id = current_user["id"]

    examination_id = request.args.get(
        "examination_id",
        request.form.get("examination_id", "")
    )

    examination = db.execute(
        """
        SELECT *
        FROM examinations
        WHERE id = ? AND examiner_id = ?
        """,
        (
            examination_id,
            examiner_id
        )
    ).fetchone()

    if not examination:
        abort(404)

    today = date.today().isoformat()

    if not (
        examination["slot_creation_start"] <= today
        <= examination["slot_creation_end"]
    ):
        flash(
            "Slot creation is not currently open.",
            "danger"
        )

        return redirect(url_for("examiner.examinationslots"))

    if request.method == "POST":
        slot_date = request.form.get("slot_date")
        start_time = request.form.get("start_time")
        end_time = request.form.get("end_time")
        maximum_capacity = request.form.get("maximum_capacity")

        if not all(
            [
                slot_date,
                start_time,
                end_time,
                maximum_capacity
            ]
        ):
            flash("All slot fields are required.", "danger")

            return render_template(
                "examiner/slot_form.html",
                examination=examination
            )

        db.execute(
            """
            INSERT INTO examination_slots (
                examination_id, examiner_id, slot_date,
                start_time, end_time, maximum_capacity, status
            )
            VALUES (?, ?, ?, ?, ?, ?, 'available')
            """,
            (
                examination_id,
                examiner_id,
                slot_date,
                start_time,
                end_time,
                maximum_capacity
            )
        )

        db.commit()
        flash("Slot created successfully.", "success")

        return redirect(url_for("examiner.examinationslots"))

    return render_template(
        "examiner/slot_form.html",
        examination=examination
    )


@examiner_bp.route(
    "/examiner/examination-slots/<int:slot_id>/delete",
    methods=["POST"]
)
@login_required
def deleteslot(slot_id):
    require_examiner()
    db = get_db()
    examiner_id = current_user["id"]

    slot = db.execute(
        """
        SELECT es.id, e.booking_start
        FROM examination_slots es
        JOIN examinations e ON e.id = es.examination_id
        WHERE es.id = ? AND es.examiner_id = ?
        """,
        (
            slot_id,
            examiner_id
        )
    ).fetchone()

    if not slot:
        abort(404)

    if date.today().isoformat() >= slot["booking_start"]:
        flash(
            "Slots cannot be removed after booking starts.",
            "danger"
        )

        return redirect(url_for("examiner.examinationslots"))

    db.execute(
        "DELETE FROM examination_slots WHERE id = ?",
        (slot_id,)
    )

    db.commit()
    flash("Slot removed successfully.", "success")

    return redirect(url_for("examiner.examinationslots"))


@examiner_bp.route("/examiner/student-evaluation")
@login_required
def studentevaluation():
    require_examiner()
    db = get_db()
    examiner_id = current_user["id"]

    bookings = db.execute(
        """
        SELECT
            b.id AS booking_id,
            student.name AS student_name,
            student.email AS student_email,
            e.id AS examination_id,
            e.name AS examination_name,
            es.slot_date,
            es.start_time,
            es.end_time,
            ev.id AS evaluation_id,
            ev.status AS evaluation_status,
            ev.total_marks
        FROM bookings b
        JOIN users student ON student.id = b.student_id
        JOIN examination_slots es ON es.id = b.slot_id
        JOIN examinations e ON e.id = es.examination_id
        LEFT JOIN evaluations ev ON ev.booking_id = b.id
        WHERE es.examiner_id = ?
            AND b.status IN ('booked', 'rescheduled')
        ORDER BY es.slot_date, es.start_time
        """,
        (examiner_id,)
    ).fetchall()

    examinations = db.execute(
        """
        SELECT id, name
        FROM examinations
        WHERE examiner_id = ?
        ORDER BY name
        """,
        (examiner_id,)
    ).fetchall()

    return render_template(
        "examiner/studentevaluation.html",
        bookings=bookings,
        examinations=examinations
    )


@examiner_bp.route(
    "/examiner/student-evaluation/<int:booking_id>",
    methods=["GET", "POST"]
)
@login_required
def studentevaluationdetail(booking_id):
    require_examiner()
    db = get_db()
    examiner_id = current_user["id"]

    booking = db.execute(
        """
        SELECT
            b.*,
            student.name AS student_name,
            student.email AS student_email,
            e.id AS examination_id,
            e.name AS examination_name,
            e.maximum_marks,
            es.examiner_id,
            es.slot_date,
            es.start_time,
            es.end_time
        FROM bookings b
        JOIN users student ON student.id = b.student_id
        JOIN examination_slots es ON es.id = b.slot_id
        JOIN examinations e ON e.id = es.examination_id
        WHERE b.id = ?
        """,
        (booking_id,)
    ).fetchone()

    if not booking:
        abort(404)

    if booking["examiner_id"] != examiner_id:
        abort(403)

    criteria = db.execute(
        """
        SELECT *
        FROM rubric_criteria
        WHERE examination_id = ?
            AND status = 'active'
        ORDER BY id
        """,
        (booking["examination_id"],)
    ).fetchall()

    existing_evaluation = db.execute(
        """
        SELECT *
        FROM evaluations
        WHERE booking_id = ?
        """,
        (booking_id,)
    ).fetchone()

    existing_marks = {}

    if existing_evaluation:
        marks = db.execute(
            """
            SELECT *
            FROM evaluation_marks
            WHERE evaluation_id = ?
            """,
            (existing_evaluation["id"],)
        ).fetchall()

        existing_marks = {
            mark["rubric_criteria_id"]: mark
            for mark in marks
        }

    if request.method == "POST":
        total_marks = 0
        marks_to_save = []

        for criterion in criteria:
            awarded = request.form.get(
                f"marks_{criterion['id']}"
            )

            feedback = request.form.get(
                f"feedback_{criterion['id']}",
                ""
            ).strip()

            if awarded is None or awarded == "":
                flash(
                    "Please enter marks for every criterion.",
                    "danger"
                )

                return render_template(
                    "examiner/studentevaluation_detail.html",
                    booking=booking,
                    criteria=criteria,
                    existing_evaluation=existing_evaluation,
                    existing_marks=existing_marks
                )

            try:
                awarded = float(awarded)
            except ValueError:
                flash("Marks must be numeric.", "danger")

                return render_template(
                    "examiner/studentevaluation_detail.html",
                    booking=booking,
                    criteria=criteria,
                    existing_evaluation=existing_evaluation,
                    existing_marks=existing_marks
                )

            if awarded < 0 or awarded > criterion["maximum_marks"]:
                flash(
                    f"Marks must be between 0 and {criterion['maximum_marks']}.",
                    "danger"
                )

                return render_template(
                    "examiner/studentevaluation_detail.html",
                    booking=booking,
                    criteria=criteria,
                    existing_evaluation=existing_evaluation,
                    existing_marks=existing_marks
                )

            total_marks += awarded

            marks_to_save.append(
                (
                    criterion["id"],
                    awarded,
                    feedback
                )
            )

        if total_marks > booking["maximum_marks"]:
            flash(
                "Total marks cannot exceed maximum marks.",
                "danger"
            )

            return render_template(
                "examiner/studentevaluation_detail.html",
                booking=booking,
                criteria=criteria,
                existing_evaluation=existing_evaluation,
                existing_marks=existing_marks
            )

        overall_feedback = request.form.get(
            "overall_feedback",
            ""
        ).strip()

        action = request.form.get("action", "save")

        status = (
            "published"
            if action == "publish"
            else "draft"
        )

        if existing_evaluation:
            evaluation_id = existing_evaluation["id"]

            db.execute(
                """
                UPDATE evaluations
                SET total_marks = ?, feedback = ?, status = ?,
                    published_at = CASE
                        WHEN ? = 'published'
                        THEN CURRENT_TIMESTAMP
                        ELSE published_at
                    END,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (
                    total_marks,
                    overall_feedback,
                    status,
                    status,
                    evaluation_id
                )
            )

            db.execute(
                """
                DELETE FROM evaluation_marks
                WHERE evaluation_id = ?
                """,
                (evaluation_id,)
            )

        else:
            cursor = db.execute(
                """
                INSERT INTO evaluations (
                    booking_id, examiner_id, total_marks,
                    feedback, status, published_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    booking_id,
                    examiner_id,
                    total_marks,
                    overall_feedback,
                    status,
                    None if status == "draft"
                    else date.today().isoformat()
                )
            )

            evaluation_id = cursor.lastrowid

        for criterion_id, awarded, feedback in marks_to_save:
            db.execute(
                """
                INSERT INTO evaluation_marks (
                    evaluation_id, rubric_criteria_id,
                    awarded_marks, feedback
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    evaluation_id,
                    criterion_id,
                    awarded,
                    feedback
                )
            )

        if status == "published":
            db.execute(
                """
                UPDATE bookings
                SET status = 'completed',
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (booking_id,)
            )

        db.commit()

        flash(
            "Evaluation published successfully."
            if status == "published"
            else "Evaluation saved successfully.",
            "success"
        )

        return redirect(url_for("examiner.studentevaluation"))

    return render_template(
        "examiner/studentevaluation_detail.html",
        booking=booking,
        criteria=criteria,
        existing_evaluation=existing_evaluation,
        existing_marks=existing_marks
    )