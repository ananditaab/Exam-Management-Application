from datetime import date, datetime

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


student_bp = Blueprint("student", __name__)


def require_student():
    if not current_user.is_authenticated:
        abort(401)

    if current_user["role"] != "student":
        abort(403)


@student_bp.route("/dashboard")
@login_required
def dashboard():
    require_student()
    db = get_db()
    student_id = current_user["id"]

    upcoming_bookings = db.execute(
        """
        SELECT
            b.id,
            e.name AS examination_name,
            c.course_name,
            es.slot_date,
            es.start_time,
            es.end_time,
            u.name AS examiner_name,
            b.status,
            b.booking_date
        FROM bookings b
        JOIN examinations e ON b.examination_id = e.id
        JOIN courses c ON e.course_id = c.id
        JOIN examination_slots es ON b.slot_id = es.id
        JOIN users u ON es.examiner_id = u.id
        WHERE b.student_id = ?
            AND b.status IN ('booked', 'rescheduled')
            AND es.slot_date >= ?
        ORDER BY es.slot_date, es.start_time
        """,
        (
            student_id,
            date.today().isoformat()
        )
    ).fetchall()

    active_bookings = db.execute(
        """
        SELECT COUNT(*) AS total
        FROM bookings
        WHERE student_id = ?
            AND status IN ('booked', 'rescheduled')
        """,
        (student_id,)
    ).fetchone()["total"]

    completed_examinations = db.execute(
        """
        SELECT COUNT(*) AS total
        FROM bookings
        WHERE student_id = ?
            AND status = 'completed'
        """,
        (student_id,)
    ).fetchone()["total"]

    results_published = db.execute(
        """
        SELECT COUNT(*) AS total
        FROM evaluations ev
        JOIN bookings b ON ev.booking_id = b.id
        WHERE b.student_id = ?
            AND ev.status = 'published'
        """,
        (student_id,)
    ).fetchone()["total"]

    recent_results = db.execute(
        """
        SELECT
            e.name AS examination_name,
            c.course_name,
            ev.total_marks,
            e.maximum_marks,
            ev.published_at
        FROM evaluations ev
        JOIN bookings b ON ev.booking_id = b.id
        JOIN examinations e ON b.examination_id = e.id
        JOIN courses c ON e.course_id = c.id
        WHERE b.student_id = ?
            AND ev.status = 'published'
        ORDER BY ev.published_at DESC
        LIMIT 5
        """,
        (student_id,)
    ).fetchall()

    return render_template(
        "student/dashboard.html",
        stats={
            "upcoming_examinations": len(upcoming_bookings),
            "active_bookings": active_bookings,
            "completed_examinations": completed_examinations,
            "results_published": results_published
        },
        upcoming_bookings=upcoming_bookings,
        recent_results=recent_results
    )


@student_bp.route("/examination")
@login_required
def examination():
    require_student()
    db = get_db()

    search = request.args.get("search", "").strip()
    course_id = request.args.get("course_id", "").strip()

    query = """
        SELECT
            e.id,
            e.name,
            e.exam_type,
            e.duration_minutes,
            e.maximum_marks,
            c.course_name,
            u.name AS examiner_name,
            es.id AS slot_id,
            es.slot_date,
            es.start_time,
            es.end_time,
            es.maximum_capacity,
            (
                SELECT COUNT(*)
                FROM bookings b
                WHERE b.slot_id = es.id
                    AND b.status IN ('booked', 'rescheduled')
            ) AS booked_seats,
            es.status
        FROM examination_slots es
        JOIN examinations e ON es.examination_id = e.id
        JOIN courses c ON e.course_id = c.id
        JOIN users u ON es.examiner_id = u.id
        WHERE es.status = 'available'
            AND e.status = 'active'
            AND es.slot_date >= ?
    """

    params = [date.today().isoformat()]

    if search:
        query += """
            AND (e.name LIKE ? OR c.course_name LIKE ?)
        """
        search_term = f"%{search}%"
        params.extend([search_term, search_term])

    if course_id:
        query += """
            AND e.course_id = ?
        """
        params.append(course_id)

    query += """
        ORDER BY es.slot_date, es.start_time
    """

    available_examinations = db.execute(
        query,
        params
    ).fetchall()

    courses = db.execute(
        """
        SELECT id, course_name
        FROM courses
        WHERE status = 'active'
        ORDER BY course_name
        """
    ).fetchall()

    return render_template(
        "student/examination.html",
        examinations=available_examinations,
        courses=courses,
        selected_course_id=course_id,
        search=search
    )


@student_bp.route(
    "/bookings/<int:slot_id>/book",
    methods=["POST"]
)
@login_required
def bookexamination(slot_id):
    require_student()
    db = get_db()
    student_id = current_user["id"]

    slot = db.execute(
        """
        SELECT
            es.id,
            es.examination_id,
            es.maximum_capacity,
            es.status,
            es.slot_date,
            (
                SELECT COUNT(*)
                FROM bookings b
                WHERE b.slot_id = es.id
                    AND b.status IN ('booked', 'rescheduled')
            ) AS booked_seats
        FROM examination_slots es
        WHERE es.id = ?
        """,
        (slot_id,)
    ).fetchone()

    if not slot:
        abort(404)

    if slot["status"] != "available":
        flash("This slot is not available.", "danger")
        return redirect(url_for("student.examination"))

    if slot["slot_date"] < date.today().isoformat():
        flash("This slot has already passed.", "danger")
        return redirect(url_for("student.examination"))

    if slot["booked_seats"] >= slot["maximum_capacity"]:
        flash("This slot is full.", "danger")
        return redirect(url_for("student.examination"))

    existing_booking = db.execute(
        """
        SELECT id
        FROM bookings
        WHERE student_id = ?
            AND slot_id = ?
            AND status IN ('booked', 'rescheduled')
        """,
        (
            student_id,
            slot_id
        )
    ).fetchone()

    if existing_booking:
        flash("You have already booked this slot.", "warning")
        return redirect(url_for("student.examination"))

    db.execute(
        """
        INSERT INTO bookings (
            student_id, examination_id, slot_id,
            status, booking_date
        )
        VALUES (?, ?, ?, 'booked', ?)
        """,
        (
            student_id,
            slot["examination_id"],
            slot_id,
            datetime.now().isoformat()
        )
    )

    db.commit()
    flash("Examination booked successfully.", "success")

    return redirect(url_for("student.examinationhistory"))


@student_bp.route(
    "/bookings/<int:booking_id>/cancel",
    methods=["POST"]
)
@login_required
def cancelbooking(booking_id):
    require_student()
    db = get_db()
    student_id = current_user["id"]

    booking = db.execute(
        """
        SELECT id, status
        FROM bookings
        WHERE id = ? AND student_id = ?
        """,
        (
            booking_id,
            student_id
        )
    ).fetchone()

    if not booking:
        abort(404)

    if booking["status"] not in ("booked", "rescheduled"):
        flash("Only active bookings can be cancelled.", "warning")
        return redirect(url_for("student.examinationhistory"))

    db.execute(
        """
        UPDATE bookings
        SET status = 'cancelled',
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (booking_id,)
    )

    db.commit()
    flash("Booking cancelled successfully.", "success")

    return redirect(url_for("student.examinationhistory"))


@student_bp.route("/examinationhistory")
@login_required
def examinationhistory():
    require_student()
    db = get_db()
    student_id = current_user["id"]

    bookings = db.execute(
        """
        SELECT
            b.id,
            e.name AS examination_name,
            c.course_name,
            es.slot_date,
            es.start_time,
            es.end_time,
            u.name AS examiner_name,
            b.booking_date,
            b.status,
            ev.id AS evaluation_id,
            ev.status AS evaluation_status
        FROM bookings b
        JOIN examinations e ON b.examination_id = e.id
        JOIN courses c ON e.course_id = c.id
        JOIN examination_slots es ON b.slot_id = es.id
        JOIN users u ON es.examiner_id = u.id
        LEFT JOIN evaluations ev ON ev.booking_id = b.id
        WHERE b.student_id = ?
        ORDER BY es.slot_date DESC, es.start_time DESC
        """,
        (student_id,)
    ).fetchall()

    return render_template(
        "student/examinationhistory.html",
        bookings=bookings
    )


@student_bp.route("/resultsfeedback")
@login_required
def resultsfeedback():
    require_student()
    db = get_db()
    student_id = current_user["id"]

    results = db.execute(
        """
        SELECT
            ev.id,
            ev.booking_id,
            ev.total_marks,
            ev.feedback,
            ev.published_at,
            e.name AS examination_name,
            c.course_name,
            e.maximum_marks,
            es.slot_date
        FROM evaluations ev
        JOIN bookings b ON ev.booking_id = b.id
        JOIN examinations e ON b.examination_id = e.id
        JOIN courses c ON e.course_id = c.id
        JOIN examination_slots es ON b.slot_id = es.id
        WHERE b.student_id = ?
            AND ev.status = 'published'
        ORDER BY ev.published_at DESC
        """,
        (student_id,)
    ).fetchall()

    final_results = []

    for result in results:
        criteria = db.execute(
            """
            SELECT
                rc.criterion_name AS name,
                rc.maximum_marks,
                em.awarded_marks,
                em.feedback
            FROM evaluation_marks em
            JOIN rubric_criteria rc
                ON em.rubric_criteria_id = rc.id
            WHERE em.evaluation_id = ?
            """,
            (result["id"],)
        ).fetchall()

        final_results.append(
            {
                "id": result["id"],
                "booking_id": result["booking_id"],
                "examination_name": result["examination_name"],
                "course_name": result["course_name"],
                "slot_date": result["slot_date"],
                "total_marks": result["total_marks"],
                "maximum_marks": result["maximum_marks"],
                "feedback": result["feedback"],
                "published_at": result["published_at"],
                "criteria": criteria
            }
        )

    return render_template(
        "student/resultsfeedback.html",
        results=final_results
    )