"""Fixture Flask app with one instance of each pattern. Fake; never run."""
import hashlib
import logging

from flask import Flask, request
from flask_login import login_required

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)


@app.route("/admin/orders")
def admin_orders():
    return "all orders"


@app.route("/orders/<order_id>", methods=["GET"])
@login_required
def get_order(order_id):
    cur = db().cursor()
    cur.execute(f"SELECT * FROM orders WHERE id = {order_id}")
    return cur.fetchone()


@app.route("/health")
def health():
    return "ok"


def hash_password(password):
    return hashlib.md5(password.encode()).hexdigest()


def load_filter(expr):
    return eval(expr)


def db():
    raise NotImplementedError


if __name__ == "__main__":
    app.run(host="0.0.0.0", debug=True)
