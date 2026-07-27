from flask import Flask, render_template, redirect, url_for, request, abort
from flask_login import (
    LoginManager, login_user, login_required,
    logout_user, current_user
)
from flask_migrate import Migrate
from flask_mail import Mail, Message
from sqlalchemy import text
from config import Config
from models import db, User, Doctor, Patient, Appointment, Billing

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)
migrate = Migrate(app, db)

app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'your-gmail@gmail.com'
app.config['MAIL_PASSWORD'] = 'your-app-password'
mail = Mail(app)

login_manager = LoginManager(app)
login_manager.login_view = "patient_login"


def requested_role_next_url(role, default_endpoint):
    next_url = request.args.get("next")
    allowed_prefixes = {
        "patient": ("/patient",),
        "admin": ("/admin",),
        "doctor": ("/doctor",),
    }

    if (
        next_url
        and next_url.startswith(allowed_prefixes[role])
        and not next_url.startswith("//")
    ):
        return next_url
    return url_for(default_endpoint)


def current_full_path():
    return request.full_path if request.query_string else request.path


@login_manager.unauthorized_handler
def unauthorized():
    if request.path.startswith(("/admin", "/doctor")):
        return redirect(url_for("staff_login", next=current_full_path()))
    return redirect(url_for("patient_login", next=current_full_path()))




@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


def ensure_appointment_suggestion_columns():
    existing_columns = {
        row[1]
        for row in db.session.execute(text("PRAGMA table_info(appointment)"))
    }
    required_columns = {
        "suggested_date_2": "VARCHAR(50)",
        "suggested_time_2": "VARCHAR(50)",
        "suggested_date_3": "VARCHAR(50)",
        "suggested_time_3": "VARCHAR(50)",
    }

    for column_name, column_type in required_columns.items():
        if column_name not in existing_columns:
            db.session.execute(
                text(f"ALTER TABLE appointment ADD COLUMN {column_name} {column_type}")
            )
    db.session.commit()


def initialize_database():
    db.create_all()
    ensure_appointment_suggestion_columns()

    if not User.query.first():
        db.session.add_all([
            User(username="admin", password="admin", role="admin"),
        ])
        db.session.commit()

    if Doctor.query.count() == 0:
        doctors_data = [
            {"name": "Dr. John Smith", "spec": "Cardiology", "email": "john.smith@example.com", "phone": "9876543210"},
            {"name": "Dr. Emily Davis", "spec": "Dermatology", "email": "emily.davis@example.com", "phone": "9876543211"},
            {"name": "Dr. Michael Brown", "spec": "Neurology", "email": "michael.brown@example.com", "phone": "9876543212"},
            {"name": "Dr. Sarah Wilson", "spec": "Pediatrics", "email": "sarah.wilson@example.com", "phone": "9876543213"},
            {"name": "Dr. David Lee", "spec": "Orthopedics", "email": "david.lee@example.com", "phone": "9876543214"},
            {"name": "Dr. Laura Martinez", "spec": "Gynecology", "email": "laura.martinez@example.com", "phone": "9876543215"},
            {"name": "Dr. Robert Taylor", "spec": "ENT", "email": "robert.taylor@example.com", "phone": "9876543216"},
            {"name": "Dr. Jessica Anderson", "spec": "Ophthalmology", "email": "jessica.anderson@example.com", "phone": "9876543217"},
            {"name": "Dr. William Thomas", "spec": "Urology", "email": "william.thomas@example.com", "phone": "9876543218"},
            {"name": "Dr. Olivia Jackson", "spec": "Psychiatry", "email": "olivia.jackson@example.com", "phone": "9876543219"}
        ]
        for data in doctors_data:
            username = data["email"].split("@")[0]
            user = User(username=username, password="password123", role="doctor")
            db.session.add(user)
            db.session.commit()
            doc = Doctor(name=data["name"], specialization=data["spec"], email=data["email"], phone=data["phone"], user_id=user.id)
            db.session.add(doc)
        db.session.commit()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/start_patient_login")
def start_patient_login():
    if current_user.is_authenticated:
        logout_user()
    return redirect(url_for("patient_login"))


@app.route("/start_staff_login")
def start_staff_login():
    if current_user.is_authenticated:
        logout_user()
    return redirect(url_for("staff_login"))


@app.route("/patient_login", methods=["GET", "POST"])
def patient_login():
    if current_user.is_authenticated:
        if current_user.role == "patient": return redirect(requested_role_next_url("patient", "patient_dashboard"))
        else: return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        user = User.query.filter_by(username=username, password=password, role="patient").first()
        if user:
            login_user(user)
            return redirect(requested_role_next_url("patient", "patient_dashboard"))

    return render_template("patient_login.html")


@app.route("/staff_login", methods=["GET", "POST"])
def staff_login():
    if current_user.is_authenticated:
        if current_user.role == "admin": return redirect(url_for("admin_dashboard"))
        elif current_user.role == "doctor": return redirect(url_for("doctor_dashboard"))
        else: return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        user = User.query.filter_by(username=username, password=password).first()
        if user and user.role in ["admin", "doctor"]:
            login_user(user)
            if user.role == "admin": return redirect(requested_role_next_url("admin", "admin_dashboard"))
            elif user.role == "doctor": return redirect(requested_role_next_url("doctor", "doctor_dashboard"))

    return render_template("staff_login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")

        # Check if user already exists
        existing_user = User.query.filter_by(username=email).first()
        if existing_user:
            return "Email already registered! Please login.", 400

        # Create new user for patient
        new_user = User(username=email, password=password, role="patient")
        db.session.add(new_user)
        db.session.commit()
        
        # We don't have a separate Patient details table right now other than what's needed for appointments,
        # but we can create a generic Patient record if needed. The User record is enough to login and book.

        login_user(new_user)
        return redirect(requested_role_next_url("patient", "patient_dashboard"))

    return render_template("register.html")

@app.route("/admin")
@login_required
def admin_dashboard():
    if current_user.role != "admin":
        abort(403)
    return render_template("admin/dashboard.html")

@app.route("/admin/doctors")
@login_required
def admin_doctors():
    if current_user.role != "admin":
        abort(403)
    doctors = Doctor.query.all()
    print("DOCTORS:", doctors)  # 👈 DEBUG
    return render_template("admin/doctors.html", doctors=doctors)

@app.route("/admin/book/<int:doctor_id>", methods=["GET", "POST"])
@login_required
def book_appointment(doctor_id):
    if current_user.role != "admin":
        abort(403)
    doctor = Doctor.query.get_or_404(doctor_id)
    patients = Patient.query.all()

    if request.method == "POST":
        appointment = Appointment(
            doctor_id=doctor.id,
            patient_id=request.form["user_id"],
            date=request.form["date"]
        )
        db.session.add(appointment)
        db.session.commit()
        return redirect(url_for("admin_doctors"))

    return render_template(
        "admin/book_appointment.html",
        doctor=doctor,
        patients=patients
    )

@app.route("/admin/patients")
@login_required
def admin_patients():
    if current_user.role != "admin":
        abort(403)

    appointments = Appointment.query.all()
    return render_template(
        "admin/patients.html",
        appointments=appointments
    )

@app.route('/patient/book', methods=['GET', 'POST'])
@login_required
def patient_book_appointment():
    if current_user.role != 'patient':
        abort(403)
    if request.method == 'POST':
        patient_email = request.form.get("patient_email")
        appointment = Appointment(
            patient_id=current_user.id,
            doctor_id=request.form["doctor_id"],
            patient_name=request.form["patient_name"],
            patient_age=request.form["patient_age"],
            patient_email=patient_email,
            date=request.form["date"],
            time=request.form["time"],
            problem=request.form["problem"]
        )
        db.session.add(appointment)
        db.session.commit()

        if patient_email:
            try:
                msg = Message('Appointment Request Received', sender=app.config['MAIL_USERNAME'], recipients=[patient_email])
                msg.body = f"Hello {appointment.patient_name},\n\nYour appointment request for {appointment.date} at {appointment.time} has been received and is pending admin review."
                mail.send(msg)
            except Exception as e:
                print(f"Failed to send email (Check credentials): {e}")

        # 👉 redirect to confirmation page
        return redirect(
            url_for('appointment_confirmed', appointment_id=appointment.id)
        )

    doctors = Doctor.query.all()
    return render_template("patient/book_appointment.html", doctors=doctors)

@app.route("/patient/appointment-confirmed/<int:appointment_id>")
@login_required
def appointment_confirmed(appointment_id):
    if current_user.role != "patient":
        abort(403)
    appointment = Appointment.query.get_or_404(appointment_id)

    # Security: only owner can see it
    if appointment.patient_id != current_user.id:
        abort(403)

    return render_template(
        "patient/appointment_confirmed.html",
        appointment=appointment
    )




@app.route('/patient/appointments')
@login_required
def patient_appointments():
    if current_user.role != 'patient':
        abort(403)
    appointments = current_user.appointments
    return render_template(
        "patient/appointments.html",
        appointments=appointments
    )

@app.route("/admin/appointments")
@login_required
def admin_appointments():
    if current_user.role != "admin":
        abort(403)

    appointments = Appointment.query.all()
    return render_template("admin/appointments.html", appointments=appointments)


@app.route("/admin/billing")
@login_required
def admin_billing():
    if current_user.role != "admin":
        abort(403)
    bills = Billing.query.all()
    return render_template("admin/billing.html", bills=bills)



@app.route("/doctor")
@login_required
def doctor_dashboard():
    if current_user.role != "doctor":
        abort(403)
    return render_template("doctor/dashboard.html")

@app.route("/doctor/appointments", methods=["GET"])
@login_required
def doctor_appointments():
    if current_user.role != "doctor":
        abort(403)

    doctor = Doctor.query.filter_by(user_id=current_user.id).first()
    appointments = []
    if doctor:
        appointments = Appointment.query.filter_by(doctor_id=doctor.id).all()

    return render_template(
        "doctor/appointments.html",
        appointments=appointments
    )



@app.route("/patient")
@login_required
def patient_dashboard():
    if current_user.role != "patient":
        abort(403)
    return render_template("patient/dashboard.html")



@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("index"))


@app.route("/admin/appointment/<int:id>/confirm", methods=["POST"])
@login_required
def admin_confirm_appointment(id):
    if current_user.role != "admin": abort(403)
    appointment = Appointment.query.get_or_404(id)
    appointment.status = 'Confirmed'
    db.session.commit()
    return redirect(url_for("admin_appointments"))

@app.route("/admin/appointment/<int:id>/suggest", methods=["POST"])
@login_required
def admin_suggest_appointment(id):
    if current_user.role != "admin": abort(403)
    appointment = Appointment.query.get_or_404(id)
    appointment.suggested_date = request.form.get("suggested_date")
    appointment.suggested_time = request.form.get("suggested_time")
    appointment.suggested_date_2 = request.form.get("suggested_date_2")
    appointment.suggested_time_2 = request.form.get("suggested_time_2")
    appointment.suggested_date_3 = request.form.get("suggested_date_3")
    appointment.suggested_time_3 = request.form.get("suggested_time_3")
    appointment.status = 'Admin Suggested'
    db.session.commit()
    return redirect(url_for("admin_appointments"))

@app.route("/patient/appointment/<int:id>/confirm", methods=["POST"])
@login_required
def patient_confirm_appointment(id):
    appointment = Appointment.query.get_or_404(id)
    if appointment.patient_id != current_user.id: abort(403)
    selected_option = request.form.get("selected_option")
    suggestion_options = {
        "1": (appointment.suggested_date, appointment.suggested_time),
        "2": (appointment.suggested_date_2, appointment.suggested_time_2),
        "3": (appointment.suggested_date_3, appointment.suggested_time_3),
    }
    selected_date, selected_time = suggestion_options.get(selected_option, (None, None))
    if not selected_date or not selected_time:
        abort(400)

    appointment.date = selected_date
    appointment.time = selected_time
    appointment.status = 'Confirmed'
    db.session.commit()
    return redirect(url_for("patient_appointments"))

@app.route("/patient/appointment/<int:id>/reject", methods=["POST"])
@login_required
def patient_reject_appointment(id):
    appointment = Appointment.query.get_or_404(id)
    if appointment.patient_id != current_user.id: abort(403)
    appointment.status = 'Rejected'
    db.session.commit()
    return redirect(url_for("patient_appointments"))

with app.app_context():
    initialize_database()


if __name__ == "__main__":
    app.run(debug=True)
