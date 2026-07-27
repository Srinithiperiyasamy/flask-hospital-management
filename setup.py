import os, shutil
os.makedirs('templates/admin', exist_ok=True)
os.makedirs('templates/doctor', exist_ok=True)
os.makedirs('templates/patient', exist_ok=True)

def write_html(path, content):
    with open(path, 'w', encoding='utf-8') as f:
        f.write(content)

# Patient files
shutil.copy('templates/dashboard.html', 'templates/patient/dashboard.html')
shutil.copy('templates/appointments.html', 'templates/patient/appointments.html')
shutil.copy('templates/appointment_confirmed.html', 'templates/patient/appointment_confirmed.html')
shutil.copy('templates/book_appointment.html', 'templates/patient/book_appointment.html')

# Doctor files
write_html('templates/doctor/dashboard.html', '<html><body><h2>Doctor Dashboard</h2><a href="/doctor/appointments">View Appointments</a> <a href="/logout">Logout</a></body></html>')
shutil.copy('templates/appointments.html', 'templates/doctor/appointments.html')

# Admin files
write_html('templates/admin/dashboard.html', '<html><body><h2>Admin Dashboard</h2><a href="/admin/doctors">Doctors</a> <a href="/admin/patients">Patients</a> <a href="/admin/appointments">Appointments</a> <a href="/admin/billing">Billing</a> <a href="/logout">Logout</a></body></html>')
shutil.copy('templates/doctors.html', 'templates/admin/doctors.html')
shutil.copy('templates/patients.html', 'templates/admin/patients.html')
shutil.copy('templates/appointments.html', 'templates/admin/appointments.html')
shutil.copy('templates/billing.html', 'templates/admin/billing.html')
shutil.copy('templates/book_appointment.html', 'templates/admin/book_appointment.html')
