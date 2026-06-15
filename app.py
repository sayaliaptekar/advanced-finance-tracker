from flask import Flask, render_template, request, redirect, send_file
from models import db, User, Transaction, Budget
from flask_login import (
    LoginManager,
    login_user,
    logout_user,
    current_user,
    login_required
)
from werkzeug.security import generate_password_hash, check_password_hash
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet

app = Flask(__name__)

app.config["SECRET_KEY"] = "finance123"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///finance.db"

db.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# HOME

@app.route("/")
def home():
    return redirect("/login")


# REGISTER

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]

        existing = User.query.filter_by(
            username=username
        ).first()

        if existing:
            return "Username already exists"

        hashed_password = generate_password_hash(password)

        user = User(
            username=username,
            password=hashed_password
        )

        db.session.add(user)
        db.session.commit()

        return redirect("/login")

    return render_template("register.html")


# LOGIN

@app.route("/login", methods=["GET", "POST"])
def login():

    error = None

    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]

        user = User.query.filter_by(
            username=username
        ).first()

        if user and check_password_hash(
            user.password,
            password
        ):

            login_user(user)
            return redirect("/dashboard")

        else:
            error = "Invalid username or password"

    return render_template(
        "login.html",
        error=error
    )


# LOGOUT

@app.route("/logout")
@login_required
def logout():

    logout_user()
    return redirect("/login")


# DASHBOARD

@app.route("/dashboard")
@login_required
def dashboard():

    selected_month = request.args.get("month")
    search = request.args.get("search")

    all_data = Transaction.query.filter_by(
        user_id=current_user.id
    ).all()

    data = all_data

    # MONTH FILTER

    if selected_month and selected_month != "All":

        data = []

        for t in all_data:

            month = t.date.split("-")[1]

            if month == selected_month:
                data.append(t)

    # SEARCH FILTER

    if search:

        filtered = []

        for t in data:

            if search.lower() in t.category.lower():
                filtered.append(t)

        data = filtered

    income = sum(
        [t.amount for t in data
         if t.type == "Income"]
    )

    expense = sum(
        [t.amount for t in data
         if t.type == "Expense"]
    )

    balance = income - expense

    # BUDGET

    budget_data = Budget.query.filter_by(
        user_id=current_user.id
    ).first()

    goal = budget_data.amount if budget_data else 10000

    budget_warning = expense > goal

    progress = (
        (balance / goal) * 100
        if goal > 0 else 0
    )

    # CATEGORY ANALYTICS

    category_data = {}

    for t in data:

        if t.type == "Expense":

            if t.category in category_data:
                category_data[t.category] += t.amount
            else:
                category_data[t.category] = t.amount

    categories = list(category_data.keys())
    category_amounts = list(category_data.values())

    return render_template(
        "dashboard.html",
        income=income,
        expense=expense,
        balance=balance,
        goal=goal,
        progress=progress,
        transactions=data,
        categories=categories,
        category_amounts=category_amounts,
        budget_warning=budget_warning
    )


# PROFILE PAGE (NEW)

@app.route("/profile")
@login_required
def profile():

    data = Transaction.query.filter_by(
        user_id=current_user.id
    ).all()

    income = sum(
        [t.amount for t in data
         if t.type == "Income"]
    )

    expense = sum(
        [t.amount for t in data
         if t.type == "Expense"]
    )

    balance = income - expense
    total_transactions = len(data)

    return render_template(
        "profile.html",
        total_transactions=total_transactions,
        income=income,
        expense=expense,
        balance=balance
    )


# SET BUDGET

@app.route("/budget", methods=["GET", "POST"])
@login_required
def budget():

    old_budget = Budget.query.filter_by(
        user_id=current_user.id
    ).first()

    if request.method == "POST":

        amount = request.form["amount"]

        if old_budget:
            old_budget.amount = amount

        else:

            b = Budget(
                user_id=current_user.id,
                amount=amount
            )

            db.session.add(b)

        db.session.commit()

        return redirect("/dashboard")

    return render_template("add_budget.html")


# ADD TRANSACTION

@app.route("/add", methods=["GET", "POST"])
@login_required
def add():

    if request.method == "POST":

        t = Transaction(
            user_id=current_user.id,
            type=request.form["type"],
            category=request.form["category"],
            amount=request.form["amount"],
            date=request.form["date"]
        )

        db.session.add(t)
        db.session.commit()

        return redirect("/dashboard")

    return render_template("add_transaction.html")


# EDIT

@app.route("/edit/<int:id>", methods=["GET", "POST"])
@login_required
def edit(id):

    t = Transaction.query.get(id)

    if request.method == "POST":

        t.type = request.form["type"]
        t.category = request.form["category"]
        t.amount = request.form["amount"]
        t.date = request.form["date"]

        db.session.commit()

        return redirect("/dashboard")

    return render_template(
        "edit.html",
        t=t
    )


# DELETE

@app.route("/delete/<int:id>")
@login_required
def delete(id):

    t = Transaction.query.get(id)

    db.session.delete(t)
    db.session.commit()

    return redirect("/dashboard")


# EXPORT PDF

@app.route("/export")
@login_required
def export():

    filename = "report.pdf"

    doc = SimpleDocTemplate(filename)
    styles = getSampleStyleSheet()

    data = Transaction.query.filter_by(
        user_id=current_user.id
    ).all()

    income = sum(
        [t.amount for t in data
         if t.type == "Income"]
    )

    expense = sum(
        [t.amount for t in data
         if t.type == "Expense"]
    )

    balance = income - expense

    content = []

    content.append(
        Paragraph(
            "FINANCE REPORT",
            styles["Title"]
        )
    )

    content.append(Spacer(1, 20))

    content.append(
        Paragraph(
            f"User : {current_user.username}",
            styles["Normal"]
        )
    )

    content.append(
        Paragraph(
            f"Total Income : ₹{income}",
            styles["Normal"]
        )
    )

    content.append(
        Paragraph(
            f"Total Expense : ₹{expense}",
            styles["Normal"]
        )
    )

    content.append(
        Paragraph(
            f"Balance : ₹{balance}",
            styles["Normal"]
        )
    )

    content.append(Spacer(1, 20))

    content.append(
        Paragraph(
            "Transactions",
            styles["Heading2"]
        )
    )

    for t in data:

        text = (
            f"{t.type} | "
            f"{t.category} | "
            f"₹{t.amount} | "
            f"{t.date}"
        )

        content.append(
            Paragraph(
                text,
                styles["Normal"]
            )
        )

    doc.build(content)

    return send_file(
        filename,
        as_attachment=True
    )


if __name__ == "__main__":

    with app.app_context():
        db.create_all()

    app.run(debug=True)