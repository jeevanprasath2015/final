from flask import Flask, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash, check_password_hash
import json, os, datetime

app = Flask(__name__)
app.secret_key = "your_secret_key"

USER_FILE = "users.json"
CLASS_FILE = "class.json"
ATTEND_FILE = "attendance.json"

def load_data(file):
    if not os.path.exists(file):
        with open(file, "w") as f:
            json.dump({}, f)
    with open(file, "r") as f:
        return json.load(f)

def save_data(file, data):
    with open(file, "w") as f:
        json.dump(data, f, indent=2)

@app.route("/")
def start():
    return render_template("start.html")

@app.route("/teacher_login", methods=["GET", "POST"])
def teacher_login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        users = load_data(USER_FILE)
        if username in users and users[username]["role"] == "teacher" and check_password_hash(users[username]["password"], password):
            session["user"] = username
            session["role"] = "teacher"
            flash("Welcome Teacher!")
            return redirect(url_for("dashboard"))
        flash("Invalid credentials")
    return render_template("teacher_login.html")

@app.route("/student_login", methods=["GET", "POST"])
def student_login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        users = load_data(USER_FILE)
        if username in users and users[username]["role"] == "student" and check_password_hash(users[username]["password"], password):
            session["user"] = username
            session["role"] = "student"
            flash("Welcome Student!")
            return redirect(url_for("dashboard"))
        flash("Invalid credentials")
    return render_template("student_login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully!")
    return redirect(url_for("start"))

@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect(url_for("start"))

    user = session["user"]
    role = session["role"]
    users = load_data(USER_FILE)
    classes = load_data(CLASS_FILE)
    attendance = load_data(ATTEND_FILE)

    data = {}
    if role == "teacher":
        # show teacher’s classes
        data = {c: info for c, info in classes.items() if info["teacher"] == user}
        for cname, info in data.items():
            for s in info["students"]:
                info.setdefault("attendance_percent", {})
                total_days = len(attendance.get(cname, {}))
                present_days = sum(1 for d in attendance.get(cname, {}).values() if s in d.get("present", []))
                info["attendance_percent"][s] = round((present_days / total_days) * 100, 2) if total_days else 0
    else:
        # student view
        class_name = users[user]["class_name"]
        cls = classes.get(class_name, {})
        total_days = len(attendance.get(class_name, {}))
        present_days = sum(1 for d in attendance.get(class_name, {}).values() if user in d.get("present", []))
        percent = round((present_days / total_days) * 100, 2) if total_days else 0
        data = {"class": class_name, "percent": percent, "rep": cls.get("representative")}

    return render_template("dashboard.html", role=role, user=user, data=data)

@app.route("/register", methods=["GET", "POST"])
def register():
    if "user" not in session or session["role"] != "teacher":
        flash("Only teachers can register classes!")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        class_name = request.form["class_name"]
        representative = request.form["representative"]
        students = [s.strip() for s in request.form["students"].split(",") if s.strip()]
        student_pw = request.form["student_pw"]

        users = load_data(USER_FILE)
        classes = load_data(CLASS_FILE)

        classes[class_name] = {
            "teacher": session["user"],
            "representative": representative,
            "students": students
        }

        for s in students:
            users[s] = {"password": generate_password_hash(student_pw), "role": "student", "class_name": class_name}

        save_data(USER_FILE, users)
        save_data(CLASS_FILE, classes)

        flash("Class and students registered successfully!")
        return redirect(url_for("dashboard"))

    return render_template("register.html")

@app.route("/class_info/<class_name>", methods=["GET", "POST"])
def class_info(class_name):
    if "user" not in session:
        return redirect(url_for("start"))

    classes = load_data(CLASS_FILE)
    info = classes.get(class_name, {})

    if request.method == "POST" and session["role"] == "teacher":
        info["representative"] = request.form["representative"]
        info["students"] = [s.strip() for s in request.form["students"].split(",")]
        classes[class_name] = info
        save_data(CLASS_FILE, classes)
        flash("Class details updated!")
        return redirect(url_for("dashboard"))

    return render_template("class_info.html", info=info, role=session["role"], class_name=class_name)

@app.route("/change_password", methods=["GET", "POST"])
def change_password():
    if "user" not in session or session["role"] != "teacher":
        flash("Only teachers can change password.")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        users = load_data(USER_FILE)
        old = request.form["old"]
        new = request.form["new"]
        u = session["user"]

        if check_password_hash(users[u]["password"], old):
            users[u]["password"] = generate_password_hash(new)
            save_data(USER_FILE, users)
            flash("Password changed successfully!")
        else:
            flash("Old password incorrect!")

    return render_template("class_info.html", info={}, role="teacher")

@app.route("/attendance/<class_name>", methods=["GET", "POST"])
def attendance(class_name):
    if "user" not in session:
        return redirect(url_for("start"))

    classes = load_data(CLASS_FILE)
    attendance = load_data(ATTEND_FILE)
    today = datetime.date.today().isoformat()

    if request.method == "POST" and session["role"] == "teacher":
        present = request.form.getlist("present")
        attendance.setdefault(class_name, {})[today] = {"present": present}
        save_data(ATTEND_FILE, attendance)
        flash("Attendance saved!")
        return redirect(url_for("dashboard"))

    records = attendance.get(class_name, {})
    return render_template("attendance.html", role=session["role"], class_name=class_name, records=records, info=classes.get(class_name, {}))

if __name__ == "__main__":
    app.run(debug=True)
