import pandas as pd
from flask import send_file
from functools import wraps
from flask import abort

from reportlab.pdfgen import canvas
from flask import send_file
import os
from flask import Flask, render_template, redirect, url_for, request, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash

import os

app = Flask(__name__)

app.config['SECRET_KEY'] = os.environ.get(
    'SECRET_KEY',
    'SRMSS_2026_SECRET_KEY'
)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'

db = SQLAlchemy(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(db.String(100), nullable=False)

    email = db.Column(db.String(100), unique=True, nullable=False)

    password = db.Column(db.String(255), nullable=False)

    role = db.Column(db.String(20), nullable=False)

class Driver(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(db.String(100))

    nic = db.Column(db.String(20))

    license_no = db.Column(db.String(50))

    phone = db.Column(db.String(20))


class Vehicle(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    reg_no = db.Column(db.String(50))

    capacity = db.Column(db.Integer)

    vehicle_type = db.Column(db.String(50))

    mileage = db.Column(db.Float)

class Route(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    route_no = db.Column(db.String(20))

    start_point = db.Column(db.String(100))

    destination = db.Column(db.String(100))

    distance = db.Column(db.Float)

    stops = db.Column(db.Text)

class Schedule(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    driver_id = db.Column(
        db.Integer,
        db.ForeignKey('driver.id')
    )

    vehicle_id = db.Column(
        db.Integer,
        db.ForeignKey('vehicle.id')
    )

    route_id = db.Column(
        db.Integer,
        db.ForeignKey('route.id')
    )

    departure_time = db.Column(db.String(50))

    arrival_time = db.Column(db.String(50))

    status = db.Column(
        db.String(20),
        default='Scheduled'
    )

class FuelLog(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    vehicle_id = db.Column(
        db.Integer,
        db.ForeignKey('vehicle.id')
    )

    liters = db.Column(db.Float)

    cost = db.Column(db.Float)

    date = db.Column(db.String(50))

class Maintenance(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    vehicle_id = db.Column(
        db.Integer,
        db.ForeignKey('vehicle.id')
    )

    service_type = db.Column(db.String(100))

    description = db.Column(db.Text)

    service_date = db.Column(db.String(50))

    next_service = db.Column(db.String(50))


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

def role_required(*roles):

    def decorator(f):

        @wraps(f)
        def decorated_function(*args, **kwargs):

            if current_user.role not in roles:
                abort(403)

            return f(*args, **kwargs)

        return decorated_function

    return decorator

@app.route('/')
def home():
    return redirect(url_for('login'))


@app.route('/register', methods=['GET', 'POST'])
def register():

    if request.method == 'POST':

        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        role = request.form['role']

        existing_user = User.query.filter_by(email=email).first()

        if existing_user:
            flash('Email already exists')
            return redirect(url_for('register'))

        hashed_password = generate_password_hash(password)

        new_user = User(
            name=name,
            email=email,
            password=hashed_password,
            role=role
        )

        db.session.add(new_user)
        db.session.commit()

        flash('Registration Successful')
        return redirect(url_for('login'))

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():

    if request.method == 'POST':

        email = request.form['email']
        password = request.form['password']

        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password, password):

            login_user(user)

            if user.role == 'Client':
                return redirect(url_for('client_dashboard'))

            return redirect(url_for('dashboard'))

        flash('Invalid Email or Password')

    return render_template('login.html')


@app.route('/dashboard')
@login_required
def dashboard():

    total_drivers = Driver.query.count()

    total_vehicles = Vehicle.query.count()

    total_routes = Route.query.count()

    total_schedules = Schedule.query.count()

    total_fuel_logs = FuelLog.query.count()

    total_maintenance = Maintenance.query.count()

    active_trips = Schedule.query.filter_by(status='On Route').count()

    completed_trips = Schedule.query.filter_by(status='Completed').count()

    return render_template(
        'dashboard.html',
        total_drivers=total_drivers,
        total_vehicles=total_vehicles,
        total_routes=total_routes,
        total_schedules=total_schedules,
        total_fuel_logs=total_fuel_logs,
        total_maintenance=total_maintenance,
        active_trips=active_trips,
        completed_trips=completed_trips
    )

        


@app.route('/logout')
@login_required
def logout():

    logout_user()

    flash('Logged Out Successfully')

    return redirect(url_for('login'))

@app.route('/drivers')
@login_required
@role_required('Admin', 'Supervisor', 'Staff')
def drivers():

    search = request.args.get('search', '')

    if search:
        all_drivers = Driver.query.filter(
            Driver.name.contains(search)
        ).all()
    else:
        all_drivers = Driver.query.all()

    return render_template(
        'drivers.html',
        drivers=all_drivers
    )

@app.route('/start_trip/<int:id>')
@login_required
def start_trip(id):

    schedule = Schedule.query.get_or_404(id)

    schedule.status = 'On Route'

    db.session.commit()

    flash('Trip Started')

    return redirect(url_for('schedules'))

@app.route('/complete_trip/<int:id>')
@login_required
def complete_trip(id):

    schedule = Schedule.query.get_or_404(id)

    schedule.status = 'Completed'

    db.session.commit()

    flash('Trip Completed')

    return redirect(url_for('schedules'))


@app.route('/add_driver', methods=['GET', 'POST'])
@login_required
@role_required('Admin', 'Supervisor', 'Staff')
def add_driver():

    if request.method == 'POST':

        driver = Driver(
            name=request.form['name'],
            nic=request.form['nic'],
            license_no=request.form['license_no'],
            phone=request.form['phone']
        )

        db.session.add(driver)
        db.session.commit()

        flash('Driver Added Successfully')

        return redirect(url_for('drivers'))

    return render_template('add_driver.html')

@app.route('/vehicles')
@login_required
@role_required('Admin', 'Supervisor', 'Staff')
def vehicles():

    search = request.args.get('search', '')

    if search:

        all_vehicles = Vehicle.query.filter(
            Vehicle.reg_no.contains(search)
        ).all()

    else:

        all_vehicles = Vehicle.query.all()

    return render_template(
        'vehicles.html',
        vehicles=all_vehicles
    )


@app.route('/add_vehicle', methods=['GET', 'POST'])
@login_required
def add_vehicle():

    if request.method == 'POST':

        vehicle = Vehicle(
            reg_no=request.form['reg_no'],
            capacity=request.form['capacity'],
            vehicle_type=request.form['vehicle_type'],
            mileage=request.form['mileage']
        )

        db.session.add(vehicle)
        db.session.commit()

        flash('Vehicle Added Successfully')

        return redirect(url_for('vehicles'))

    return render_template('add_vehicle.html')

@app.route('/edit_vehicle/<int:id>',
           methods=['GET', 'POST'])
@login_required
def edit_vehicle(id):

    vehicle = Vehicle.query.get_or_404(id)

    if request.method == 'POST':

        vehicle.reg_no = request.form['reg_no']

        vehicle.capacity = request.form['capacity']

        vehicle.vehicle_type = request.form['vehicle_type']

        vehicle.mileage = request.form['mileage']

        db.session.commit()

        flash('Vehicle Updated')

        return redirect(url_for('vehicles'))

    return render_template(
        'edit_vehicle.html',
        vehicle=vehicle
    )



@app.route('/delete_route/<int:id>')
@login_required
def delete_route(id):

    route = Route.query.get_or_404(id)

    db.session.delete(route)

    db.session.commit()

    flash('Route Deleted')

    return redirect(url_for('routes'))

@app.route('/edit_route/<int:id>',
           methods=['GET','POST'])
@login_required
def edit_route(id):

    route = Route.query.get_or_404(id)

    if request.method == 'POST':

        route.route_no = request.form['route_no']

        route.start_point = request.form['start_point']

        route.destination = request.form['destination']

        route.distance = request.form['distance']

        route.stops = request.form['stops']

        db.session.commit()

        flash('Route Updated')

        return redirect(url_for('routes'))

    return render_template(
        'edit_route.html',
        route=route
    )

@app.route('/delete_vehicle/<int:id>')
@login_required
def delete_vehicle(id):

    vehicle = Vehicle.query.get_or_404(id)

    db.session.delete(vehicle)

    db.session.commit()

    flash('Vehicle Deleted')

    return redirect(url_for('vehicles'))

@app.route('/routes')
@login_required
@role_required('Admin', 'Supervisor', 'Staff')
def routes():

    all_routes = Route.query.all()

    return render_template(
        'routes.html',
        routes=all_routes
    )


@app.route('/add_route', methods=['GET', 'POST'])
@login_required
def add_route():

    if request.method == 'POST':

        route = Route(
            route_no=request.form['route_no'],
            start_point=request.form['start_point'],
            destination=request.form['destination'],
            distance=request.form['distance'],
            stops=request.form['stops']
        )

        db.session.add(route)
        db.session.commit()

        flash('Route Added Successfully')

        return redirect(url_for('routes'))

    return render_template('add_route.html')

@app.route('/schedules')
@login_required
@role_required('Admin', 'Supervisor', 'Staff')
def schedules():

    all_schedules = Schedule.query.all()

    return render_template(
        'schedules.html',
        schedules=all_schedules
    )


@app.route('/add_schedule', methods=['GET', 'POST'])
@login_required
def add_schedule():

    drivers = Driver.query.all()
    vehicles = Vehicle.query.all()
    routes = Route.query.all()

    if request.method == 'POST':

        existing_schedule = Schedule.query.filter_by(
            driver_id=request.form['driver_id']
        ).first()

        if existing_schedule:

            flash('Driver already assigned')

            return redirect(url_for('add_schedule'))

        vehicle_check = Schedule.query.filter_by(
            vehicle_id=request.form['vehicle_id']
        ).first()

        if vehicle_check:

            flash('Vehicle already assigned')

            return redirect(url_for('add_schedule'))

        schedule = Schedule(
            driver_id=request.form['driver_id'],
            vehicle_id=request.form['vehicle_id'],
            route_id=request.form['route_id'],
            departure_time=request.form['departure_time'],
            arrival_time=request.form['arrival_time']
        )

        db.session.add(schedule)
        db.session.commit()

        flash('Schedule Added Successfully')

        return redirect(url_for('schedules'))

    return render_template(
        'add_schedule.html',
        drivers=drivers,
        vehicles=vehicles,
        routes=routes
    )

@app.route('/delete_schedule/<int:id>')
@login_required
def delete_schedule(id):

    schedule = Schedule.query.get_or_404(id)

    db.session.delete(schedule)

    db.session.commit()

    flash('Schedule Deleted')

    return redirect(url_for('schedules'))

@app.route('/edit_schedule/<int:id>',
           methods=['GET','POST'])
@login_required
def edit_schedule(id):
    ...

@app.route('/fuel_logs')
@login_required
def fuel_logs():

    logs = FuelLog.query.all()

    return render_template(
        'fuel_logs.html',
        logs=logs
    )


@app.route('/add_fuel', methods=['GET', 'POST'])
@login_required
def add_fuel():

    vehicles = Vehicle.query.all()

    if request.method == 'POST':

        fuel = FuelLog(

            vehicle_id=request.form['vehicle_id'],

            liters=request.form['liters'],

            cost=request.form['cost'],

            date=request.form['date']
        )

        db.session.add(fuel)

        db.session.commit()

        flash('Fuel Record Added')

        return redirect(url_for('fuel_logs'))

    return render_template(
        'add_fuel.html',
        vehicles=vehicles
    )

@app.route('/maintenance')
@login_required
def maintenance():

    records = Maintenance.query.all()

    return render_template(
        'maintenance.html',
        records=records
    )


@app.route('/add_maintenance', methods=['GET', 'POST'])
@login_required
def add_maintenance():

    vehicles = Vehicle.query.all()

    if request.method == 'POST':

        maintenance = Maintenance(

            vehicle_id=request.form['vehicle_id'],

            service_type=request.form['service_type'],

            description=request.form['description'],

            service_date=request.form['service_date'],

            next_service=request.form['next_service']
        )

        db.session.add(maintenance)

        db.session.commit()

        flash('Maintenance Record Added')

        return redirect(url_for('maintenance'))

    return render_template(
        'add_maintenance.html',
        vehicles=vehicles
    )

@app.route('/report')
@login_required
@role_required('Admin')
def report():

    file_name = "SRMSS_Report.pdf"

    ...

    c = canvas.Canvas(file_name)

    c.drawString(100, 800, "SRMSS REPORT")

    c.drawString(
        100,
        760,
        f"Total Drivers: {Driver.query.count()}"
    )

    c.drawString(
        100,
        740,
        f"Total Vehicles: {Vehicle.query.count()}"
    )

    c.drawString(
        100,
        720,
        f"Total Routes: {Route.query.count()}"
    )

    c.drawString(
        100,
        700,
        f"Total Schedules: {Schedule.query.count()}"
    )

    c.drawString(
        100,
        680,
        f"Fuel Records: {FuelLog.query.count()}"
    )

    c.drawString(
        100,
        660,
        f"Maintenance Records: {Maintenance.query.count()}"
    )

    c.save()

    return send_file(
        file_name,
        as_attachment=True
    )

@app.route('/fuel_report')
@login_required
def fuel_report():

    logs = FuelLog.query.all()

    total_liters = sum(
        log.liters
        for log in logs
    )

    total_cost = sum(
        log.cost
        for log in logs
    )

    return render_template(
        'fuel_report.html',
        total_liters=total_liters,
        total_cost=total_cost
    )

@app.route('/client_dashboard')
@login_required
def client_dashboard():

    routes = Route.query.all()

    schedules = Schedule.query.all()

    return render_template(
        'client_dashboard.html',
        routes=routes,
        schedules=schedules
    )

@app.route('/edit_driver/<int:id>', methods=['GET', 'POST'])
@login_required
@role_required('Admin', 'Supervisor', 'Staff')
def edit_driver(id):

    driver = Driver.query.get_or_404(id)

    if request.method == 'POST':

        driver.name = request.form['name']

        driver.nic = request.form['nic']

        driver.license_no = request.form['license_no']

        driver.phone = request.form['phone']

        db.session.commit()

        flash('Driver Updated')

        return redirect(url_for('drivers'))

    return render_template(
        'edit_driver.html',
        driver=driver
    )

@app.route('/delete_driver/<int:id>')
@login_required
@role_required('Admin', 'Supervisor', 'Staff')
def delete_driver(id):

    driver = Driver.query.get_or_404(id)

    db.session.delete(driver)

    db.session.commit()

    flash('Driver Deleted')

    return redirect(url_for('drivers'))

@app.route('/statistics')
@login_required
def statistics():

    total_drivers = Driver.query.count()

    total_vehicles = Vehicle.query.count()

    total_routes = Route.query.count()

    total_schedules = Schedule.query.count()

    return render_template(
        'statistics.html',

        total_drivers=total_drivers,

        total_vehicles=total_vehicles,

        total_routes=total_routes,

        total_schedules=total_schedules
    )
@app.errorhandler(403)
def forbidden(e):
    return render_template('403.html'), 403
@app.route('/myrole')
@login_required
def myrole():
    return f"Your role is: {current_user.role}"
@app.route('/export_drivers')
@login_required
@role_required('Admin', 'Supervisor')
def export_drivers():

    drivers = Driver.query.all()

    data = []

    for driver in drivers:

        data.append({

            'Name': driver.name,
            'NIC': driver.nic,
            'License Number': driver.license_no,
            'Phone': driver.phone

        })

    df = pd

@app.errorhandler(403)
def forbidden(e):
    return render_template('403.html'), 403


@app.errorhandler(404)
def not_found(e):
    return render_template('404.html'), 404


@app.errorhandler(500)
def server_error(e):
    return render_template('500.html'), 500
with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=True)

    