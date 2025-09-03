import os

from cs50 import SQL
from flask import Flask, flash, redirect, render_template, request, session
from flask_session import Session
from werkzeug.security import check_password_hash, generate_password_hash
import sqlite3
from helpers import apology, login_required, lookup, usd

# Configure application
app = Flask(__name__)

# Custom filter
app.jinja_env.filters["usd"] = usd

# Configure session to use filesystem (instead of signed cookies)
app.config["SESSION_PERMANENT"] = False
app.config["SESSION_TYPE"] = "filesystem"
Session(app)

# Configure CS50 Library to use SQLite database
db = SQL("sqlite:///finance.db")


@app.after_request
def after_request(response):
    """Ensure responses aren't cached"""
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Expires"] = 0
    response.headers["Pragma"] = "no-cache"
    return response


@app.route("/")
@login_required
def index():

    current_holdings = []
    users = db.execute("select * FROM users where id = ?", session["user_id"])
    cash_on_hand = users[0]["cash"]
    roundedCash = usd(round(cash_on_hand, 2))
    rows = db.execute("SELECT * FROM holding2 where tracker_id = ?", session["user_id"])
    sum = 0
    for row in rows:
        symbol = row["symbol"]
        share = row["share"]
        result = lookup(symbol)
        price = result["price"]
        total = float(share) * float(price)
        roundedTotal = round(total, 2)
        holdings = {}
        holdings["symbol"] = symbol
        holdings["share"] = share
        holdings["price"] = usd(price)
        holdings["total"] = usd(roundedTotal)
        current_holdings.append(holdings)
        sum += total
    totalValue = sum + cash_on_hand
    round_value = round(totalValue, 2)

    return render_template("index.html", rows=current_holdings, cash=roundedCash, totalValue=usd(round_value))


@app.route("/buy", methods=["GET", "POST"])
@login_required
def buy():
    """Buy shares of stock"""
    if request.method == "POST":

        symbol1 = request.form.get("symbol")
        result = lookup(symbol1)
        shares = request.form.get("shares")

        if not request.form.get("shares"):
            return apology("must provide Shares", 400)

        if not shares.isdigit():
            return apology("number of shares must be positive", 400)

        if int(shares) < 1:
            return apology("number of shares must be positive", 400)

        if result is None:
            return apology(f"Stock symbol {symbol1} not found.", 400)

        if not symbol1:
            return apology("symbol is required.", 400)

        price = result["price"]
        stock_symbol = result["symbol"]
        total_exp = float(price) * float(shares)
        round_exp = round(total_exp, 2)
        rows = db.execute(
            "SELECT * FROM users WHERE id = ?", session["user_id"]
        )
        users_cash = rows[0]["cash"]
        afterCash = int(users_cash) - int(round_exp)

        if total_exp > users_cash:
            return apology("'insufficient fund' please check account balance, 400")

        db.execute("insert into trans1 (user_id, symbol, share, price) VALUES(?,?,?,?)",
                   session["user_id"], stock_symbol, shares, price)

        db.execute(
            "UPDATE users SET cash = ? WHERE id = ?", afterCash, session["user_id"]
        )
        rows_holdings = db.execute(
            "select * from holding2 WHERE tracker_id = ? and symbol = ?", session["user_id"], stock_symbol
        )
        if len(rows_holdings) == 1:
            share_holdings1 = rows_holdings[0]["share"]
            total_share = int(share_holdings1) + int(shares)
            db.execute(
                "update holding2 SET share = ? where tracker_id = ? and symbol = ?", total_share, session["user_id"], stock_symbol
            )
        else:
            db.execute(
                "insert into holding2(symbol, share, tracker_id) VALUES(?,?,?)", stock_symbol, shares, session["user_id"]
            )
        flash('Bought!')
        return redirect("/")

    return render_template("buy.html")


@app.route("/history")
@login_required
def history():

    transactions = []
    rows = db.execute(
        "SELECT * from trans1 where user_id = ?", session["user_id"]
    )
    for row in rows:
        symbol = row["symbol"]
        share = row["share"]
        price = row["price"]
        time = row["exchangeTime"]
        transacted = {
            "symbol" : symbol,
            "share" : share,
            "price" : usd(price),
            "exchangeTime" : time
            }
        transactions.append(transacted)

    print(rows)
    return render_template("history.html", rows=transactions)


@app.route("/login", methods=["GET", "POST"])
def login():
    """Log user in"""

    # Forget any user_id
    session.clear()

    # User reached route via POST (as by submitting a form via POST)
    if request.method == "POST":
        # Ensure username was submitted
        if not request.form.get("username"):
            return apology("must provide username", 403)

        # Ensure password was submitted
        elif not request.form.get("password"):
            return apology("must provide password", 403)

        # Query database for username
        rows = db.execute(
            "SELECT * FROM users WHERE username = ?", request.form.get("username")
        )

        # Ensure username exists and password is correct
        if len(rows) != 1 or not check_password_hash(
            rows[0]["hash"], request.form.get("password")
        ):
            return apology("invalid username and/or password", 403)

        # Remember which user has logged in
        session["user_id"] = rows[0]["id"]

        # Redirect user to home page
        return redirect("/")

    # User reached route via GET (as by clicking a link or via redirect)
    else:
        return render_template("login.html")


@app.route("/logout")
def logout():
    """Log user out"""

    # Forget any user_id
    session.clear()

    # Redirect user to login form
    return redirect("/")


@app.route("/quote", methods=["GET", "POST"])
@login_required
def quote():
    """Get stock quote."""
    stock_info = None
    cost_usd = None
    if request.method == "POST":
        try:
            symbol = request.form.get("symbol")
            result = lookup(symbol)
            stock_info = result
            cost_usd = usd(stock_info["price"])

        except Exception as e:
            return apology("enter any Symbol.", 400)

    return render_template("quote.html", cost_usd = cost_usd, stock_info=stock_info)

@app.route("/change", methods=["GET", "POST"])
@login_required
def change():
    """change user's password"""
    if request.method == "POST":

        password = request.form.get("password")
        new_password = request.form.get("new_password")
        new_hash = generate_password_hash(new_password, method='pbkdf2', salt_length=16)
        confirmation = request.form.get("confirmation")
        rows = db.execute(
        "SELECT * FROM users WHERE id = ?", session["user_id"]
        )

        if not password:
            return apology("Input missing password.", 400)
        if not new_password:
            return apology("Input missing new password.", 400)
        if not confirmation:
            return apology("Input missing password confirmation.", 400)
        if new_password != confirmation:
            return apology("match your passwords.", 400)

        if len(rows) != 1 or not check_password_hash(
                rows[0]["hash"], password):
            return apology("invalid password", 400)

        if len(rows) != 1 or check_password_hash(
                rows[0]["hash"], new_password):
            return apology("New password cannot be the same as the old one.", 400)

        flash('changed your password')
        db.execute("UPDATE users SET hash = ? WHERE id = ?", new_hash, session["user_id"])
        return redirect("/")

    return render_template("change.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    """Register user"""
    if request.method == "POST":


        username = request.form.get("username")
        password = request.form.get("password")
        hash = generate_password_hash(password, method='pbkdf2', salt_length=16)
        confirmation = request.form.get("confirmation")
        conn = sqlite3.connect(":memory:")

        if not username:
            return apology("Input missing username.", 400)
        if not password:
            return apology("Input missing password.", 400)
        if not confirmation:
            return apology("Input missing password confirmation.", 400)
        if password != confirmation:
            return apology("match your passwords.", 400)
        try:
            db.execute("insert into users (username, hash) VALUES(?, ?)", username, hash)
            flash('registered!')
        except ValueError as e:
            if "UNIQUE constraint failed" in str(e):
                return apology("Username already exists.", 400)

    return render_template("register.html")


@app.route("/sell", methods=["GET", "POST"])
@login_required
def sell():
    rows = db.execute("SELECT * FROM holding2 where tracker_id = ?", session["user_id"])
    holdings = []
    for row in rows:
        symbol = row["symbol"]
        holdings.append(symbol)
    options = set(holdings)

    if request.method == "POST":

        symbol1 = request.form.get("symbol")
        share1 = request.form.get("shares")
        result = lookup(symbol1)
        stock_symbol = result["symbol"]
        current_holding = db.execute(
            "select * from holding2 WHERE tracker_id = ? and symbol = ?", session["user_id"], stock_symbol
        )

        if not request.form.get("shares"):
            return apology("must provide Shares", 400)

        if int(share1) < 1:
            return apology("number of shares must be positive", 400)

        if not symbol1:
            return apology("symbol is required.", 400)

        shareToSell = current_holding[0]["share"]
        afterShare = int(shareToSell) - int(share1)
        result = lookup(symbol1)
        price = result["price"]
        total = float(price) * float(share1)
        round_total = round(total, 2)
        shareToRecord = 0 - int(share1)

        beforeCash = db.execute("select * from users where id = ?", session["user_id"])
        cash = beforeCash[0]["cash"]
        afterCash = round_total + cash

        if int(share1) > int(shareToSell):
            return apology ("can't sell more than your current holdings.", 400)

        if int(afterShare) < 1:
            db.execute(
                "DELETE FROM holding2 WHERE tracker_id = ? and symbol = ?", session["user_id"], stock_symbol
            )

        else:
            db.execute(
                "UPDATE holding2 SET share = ? WHERE tracker_id = ? and symbol = ?", afterShare, session["user_id"], stock_symbol
            )
            db.execute(
                "UPDATE users SET cash = ? WHERE id = ?", afterCash, session["user_id"]
            )
            db.execute(
                "insert into trans1 (user_id, symbol, share, price) VALUES(?,?,?,?)", session[
                    "user_id"], stock_symbol, shareToRecord, price
            )
        flash('Sold!')
        return redirect("/")

    return render_template("sell.html", options=options)
