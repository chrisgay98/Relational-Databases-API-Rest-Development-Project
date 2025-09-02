from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_marshmallow import Marshmallow
from marshmallow import fields, validates, ValidationError
from sqlalchemy.exc import IntegrityError
import datetime

# ---------------- App / DB setup ----------------
app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+mysqlconnector://root:<YOUR_PASSWORD>@localhost:3306/ecommerce_api'

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
ma = Marshmallow(app)

# ---------------- Models ----------------
# Association table for many-to-many (orders <-> products)
order_product = db.Table(
    'order_product',
    db.Column('order_id', db.Integer, db.ForeignKey('orders.id'), primary_key=True),
    db.Column('product_id', db.Integer, db.ForeignKey('products.id'), primary_key=True)
)

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    address = db.Column(db.String(200), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    orders = db.relationship('Order', backref='user', lazy=True)

class Order(db.Model):
    __tablename__ = 'orders'
    id = db.Column(db.Integer, primary_key=True)
    order_date = db.Column(db.DateTime, default=datetime.datetime.utcnow, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    products = db.relationship('Product', secondary=order_product, backref='orders')

class Product(db.Model):
    __tablename__ = 'products'
    id = db.Column(db.Integer, primary_key=True)
    product_name = db.Column(db.String(100), nullable=False)
    price = db.Column(db.Float, nullable=False)

# ---------------- Schemas ----------------
class UserSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = User
        load_instance = True
    name = fields.String(required=True)
    address = fields.String(required=True)
    email = fields.Email(required=True)

class ProductSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = Product
        load_instance = True
    product_name = fields.String(required=True)
    price = fields.Float(required=True)

    @validates("price")
    def validate_price(self, value, **kwargs):
        if value < 0:
            raise ValidationError("price must be >= 0")

class OrderSchema(ma.SQLAlchemyAutoSchema):
    class Meta:
        model = Order
        load_instance = True
        include_fk = True  # include user_id
    user_id = fields.Integer(required=True)
    products = fields.List(fields.Nested(lambda: ProductSchema()), dump_only=True)

user_schema = UserSchema()
users_schema = UserSchema(many=True)
product_schema = ProductSchema()
products_schema = ProductSchema(many=True)
order_schema = OrderSchema()
orders_schema = OrderSchema(many=True)

# ---------------- Helpers ----------------
def _get_or_404(model, id_):
    obj = db.session.get(model, id_)
    if not obj:
        return None, (jsonify({"error": f"{model.__name__} {id_} not found"}), 404)
    return obj, None

# ---------------- Health route ----------------
@app.route("/")
def home():
    return {"message": "✅ E-commerce API connected to MySQL!"}

# ---------------- User endpoints ----------------
@app.route("/users", methods=["GET"])
def list_users():
    return users_schema.jsonify(User.query.all())

@app.route("/users/<int:user_id>", methods=["GET"])
def get_user(user_id):
    obj, err = _get_or_404(User, user_id)
    return err if err else user_schema.jsonify(obj)

@app.route("/users", methods=["POST"])
def create_user():
    payload = request.get_json() or {}
    try:
        user = user_schema.load(payload)
    except ValidationError as ve:
        return jsonify({"errors": ve.messages}), 400
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "email must be unique"}), 400
    return user_schema.jsonify(user), 201

@app.route("/users/<int:user_id>", methods=["PUT"])
def update_user(user_id):
    user, err = _get_or_404(User, user_id)
    if err: return err
    payload = request.get_json() or {}
    for k in ("name", "address", "email"):
        if k in payload:
            setattr(user, k, payload[k])
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "email must be unique"}), 400
    return user_schema.jsonify(user)

@app.route("/users/<int:user_id>", methods=["DELETE"])
def delete_user(user_id):
    user, err = _get_or_404(User, user_id)
    if err: return err
    db.session.delete(user)
    db.session.commit()
    return jsonify({"deleted": user_id})

# ---------------- Product endpoints ----------------
@app.route("/products", methods=["GET"])
def list_products():
    return products_schema.jsonify(Product.query.all())

@app.route("/products/<int:product_id>", methods=["GET"])
def get_product(product_id):
    obj, err = _get_or_404(Product, product_id)
    return err if err else product_schema.jsonify(obj)

@app.route("/products", methods=["POST"])
def create_product():
    payload = request.get_json() or {}
    try:
        product = product_schema.load(payload)
    except ValidationError as ve:
        return jsonify({"errors": ve.messages}), 400
    db.session.add(product)
    db.session.commit()
    return product_schema.jsonify(product), 201

@app.route("/products/<int:product_id>", methods=["PUT"])
def update_product(product_id):
    product, err = _get_or_404(Product, product_id)
    if err: return err
    payload = request.get_json() or {}
    for k in ("product_name", "price"):
        if k in payload:
            setattr(product, k, payload[k])
    db.session.commit()
    return product_schema.jsonify(product)

@app.route("/products/<int:product_id>", methods=["DELETE"])
def delete_product(product_id):
    product, err = _get_or_404(Product, product_id)
    if err: return err
    db.session.delete(product)
    db.session.commit()
    return jsonify({"deleted": product_id})

# ---------------- Order endpoints ----------------
@app.route("/orders", methods=["POST"])
def create_order():
    payload = request.get_json() or {}
    user_id = payload.get("user_id")
    if not user_id:
        return jsonify({"error": "user_id is required"}), 400
    user, err = _get_or_404(User, user_id)
    if err: return err
    dt = None
    if payload.get("order_date"):
        try:
            dt = datetime.datetime.fromisoformat(payload["order_date"])
        except Exception:
            return jsonify({"error": "order_date must be ISO-8601 like 2025-09-01T12:00:00"}), 400
    order = Order(user_id=user.id, order_date=dt or datetime.datetime.utcnow())
    db.session.add(order)
    db.session.commit()
    return order_schema.jsonify(order), 201

@app.route("/orders/<int:order_id>/add_product/<int:product_id>", methods=["PUT"])
def add_product_to_order(order_id, product_id):
    order, err = _get_or_404(Order, order_id)
    if err: return err
    product, err2 = _get_or_404(Product, product_id)
    if err2: return err2
    if product not in order.products:  # prevent duplicates
        order.products.append(product)
        db.session.commit()
    return order_schema.jsonify(order)

@app.route("/orders/<int:order_id>/remove_product/<int:product_id>", methods=["DELETE"])
def remove_product_from_order(order_id, product_id):
    order, err = _get_or_404(Order, order_id)
    if err: return err
    product, err2 = _get_or_404(Product, product_id)
    if err2: return err2
    if product in order.products:
        order.products.remove(product)
        db.session.commit()
    return order_schema.jsonify(order)

@app.route("/orders/user/<int:user_id>", methods=["GET"])
def get_user_orders(user_id):
    orders = Order.query.filter_by(user_id=user_id).all()
    return orders_schema.jsonify(orders)

@app.route("/orders/<int:order_id>/products", methods=["GET"])
def get_order_products(order_id):
    order, err = _get_or_404(Order, order_id)
    if err: return err
    return products_schema.jsonify(order.products)

# ---------------- Main ----------------
if __name__ == "__main__":
    with app.app_context():
        try:
            db.create_all()
            print("✅ Tables created/verified in MySQL.")
        except Exception as e:
            print("❌ DB init error:", e)
    app.run(debug=True)
