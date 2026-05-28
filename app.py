import os
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-in-production")
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///accesstodo.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class Course(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    course_code = db.Column(db.String(20), nullable=False)
    course_name = db.Column(db.String(200), nullable=False)
    professor = db.Column(db.String(100), default="")
    term = db.Column(db.String(50), default="")
    
    # Accessibility needs flags (what the student wants)
    need_captions = db.Column(db.Boolean, default=False)
    need_mobility = db.Column(db.Boolean, default=False)
    need_sensory = db.Column(db.Boolean, default=False)
    need_flexible_deadlines = db.Column(db.Boolean, default=False)
    
    # Crowdsourced / official support scores (0-100 per category)
    # These would normally be aggregated; here we store a simple score per category.
    support_captions = db.Column(db.Integer, default=0)
    support_mobility = db.Column(db.Integer, default=0)
    support_sensory = db.Column(db.Integer, default=0)
    support_flexible_deadlines = db.Column(db.Integer, default=0)
    
    # Overall match score computed by the app
    match_score = db.Column(db.Integer, default=0)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def recalc_match(self):
        """Compute overall match score 0-100 based on needs vs support."""
        total_possible = 0
        total_actual = 0
        if self.need_captions:
            total_possible += 1
            total_actual += min(self.support_captions, 100) / 100.0
        if self.need_mobility:
            total_possible += 1
            total_actual += min(self.support_mobility, 100) / 100.0
        if self.need_sensory:
            total_possible += 1
            total_actual += min(self.support_sensory, 100) / 100.0
        if self.need_flexible_deadlines:
            total_possible += 1
            total_actual += min(self.support_flexible_deadlines, 100) / 100.0
        if total_possible == 0:
            self.match_score = 100  # no needs flagged = perfect match (or N/A)
        else:
            self.match_score = int(round((total_actual / total_possible) * 100))

    def __repr__(self):
        return f"<Course {self.course_code}: {self.course_name}>"

# ---------------------------------------------------------------------------
# Setup DB
# ---------------------------------------------------------------------------

with app.app_context():
    db.create_all()
    # Seed some demo data on first run if empty
    if Course.query.count() == 0:
        sample = [
            {
                "course_code": "CS101",
                "course_name": "Intro to Computer Science",
                "professor": "Dr. Patel",
                "term": "Fall 2025",
                "need_captions": True,
                "need_mobility": False,
                "need_sensory": True,
                "need_flexible_deadlines": False,
                "support_captions": 90,
                "support_mobility": 80,
                "support_sensory": 70,
                "support_flexible_deadlines": 50,
            },
            {
                "course_code": "ENG205",
                "course_name": "Modern Poetry",
                "professor": "Prof. Rivera",
                "term": "Fall 2025",
                "need_captions": False,
                "need_mobility": True,
                "need_sensory": False,
                "need_flexible_deadlines": True,
                "support_captions": 100,
                "support_mobility": 60,
                "support_sensory": 80,
                "support_flexible_deadlines": 85,
            },
            {
                "course_code": "BIO310",
                "course_name": "Genetics Lab",
                "professor": "Dr. Chen",
                "term": "Spring 2026",
                "need_captions": True,
                "need_mobility": True,
                "need_sensory": False,
                "need_flexible_deadlines": True,
                "support_captions": 95,
                "support_mobility": 95,
                "support_sensory": 90,
                "support_flexible_deadlines": 80,
            },
        ]
        for data in sample:
            course = Course(**data)
            course.recalc_match()
            db.session.add(course)
        db.session.commit()

# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    sort_by = request.args.get("sort", "match_desc")
    filter_min_score = request.args.get("min_score", 0, type=int)
    query = Course.query
    
    # Filter by match score if > 0
    if filter_min_score > 0:
        query = query.filter(Course.match_score >= filter_min_score)
    
    # Sorting
    if sort_by == "match_asc":
        query = query.order_by(Course.match_score.asc())
    elif sort_by == "match_desc":
        query = query.order_by(Course.match_score.desc())
    elif sort_by == "name":
        query = query.order_by(Course.course_name.asc())
    elif sort_by == "code":
        query = query.order_by(Course.course_code.asc())
    else:
        query = query.order_by(Course.match_score.desc())
    
    courses = query.all()
    return render_template("index.html", courses=courses, sort_by=sort_by, filter_min_score=filter_min_score)


@app.route("/add", methods=["POST"])
def add_course():
    course_code = request.form.get("course_code", "").strip()
    course_name = request.form.get("course_name", "").strip()
    professor = request.form.get("professor", "").strip()
    term = request.form.get("term", "").strip()
    
    if not course_code or not course_name:
        flash("Course code and name are required.", "warning")
        return redirect(url_for("index"))
    
    course = Course(
        course_code=course_code,
        course_name=course_name,
        professor=professor,
        term=term,
        need_captions=bool(request.form.get("need_captions")),
        need_mobility=bool(request.form.get("need_mobility")),
        need_sensory=bool(request.form.get("need_sensory")),
        need_flexible_deadlines=bool(request.form.get("need_flexible_deadlines")),
        support_captions=int(request.form.get("support_captions", 0)),
        support_mobility=int(request.form.get("support_mobility", 0)),
        support_sensory=int(request.form.get("support_sensory", 0)),
        support_flexible_deadlines=int(request.form.get("support_flexible_deadlines", 0)),
    )
    course.recalc_match()
    db.session.add(course)
    db.session.commit()
    flash(f"Added {course.course_code} – {course.course_name}", "success")
    return redirect(url_for("index"))


@app.route("/edit/<int:course_id>", methods=["GET", "POST"])
def edit_course(course_id):
    course = Course.query.get_or_404(course_id)
    if request.method == "POST":
        course.course_code = request.form.get("course_code", course.course_code).strip()
        course.course_name = request.form.get("course_name", course.course_name).strip()
        course.professor = request.form.get("professor", course.professor).strip()
        course.term = request.form.get("term", course.term).strip()
        course.need_captions = bool(request.form.get("need_captions"))
        course.need_mobility = bool(request.form.get("need_mobility"))
        course.need_sensory = bool(request.form.get("need_sensory"))
        course.need_flexible_deadlines = bool(request.form.get("need_flexible_deadlines"))
        course.support_captions = int(request.form.get("support_captions", 0))
        course.support_mobility = int(request.form.get("support_mobility", 0))
        course.support_sensory = int(request.form.get("support_sensory", 0))
        course.support_flexible_deadlines = int(request.form.get("support_flexible_deadlines", 0))
        course.recalc_match()
        db.session.commit()
        flash(f"Updated {course.course_code}", "success")
        return redirect(url_for("index"))
    return render_template("edit.html", course=course)


@app.route("/delete/<int:course_id>", methods=["POST"])
def delete_course(course_id):
    course = Course.query.get_or_404(course_id)
    db.session.delete(course)
    db.session.commit()
    flash(f"Deleted {course.course_code}", "info")
    return redirect(url_for("index"))


# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    app.run(debug=True)
# recheck this
