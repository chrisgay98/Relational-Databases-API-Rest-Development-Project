# E-commerce API (Flask + SQLAlchemy + Marshmallow + MySQL)

## Setup
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt

Create DB in MySQL:
CREATE DATABASE ecommerce_api;

Update DB URI in app.py, then:
python app.py

## Endpoints
Users: GET /users, GET /users/<id>, POST /users, PUT /users/<id>, DELETE /users/<id>
Products: GET /products, GET /products/<id>, POST /products, PUT /products/<id>, DELETE /products/<id>
Orders: POST /orders, PUT /orders/<oid>/add_product/<pid>, DELETE /orders/<oid>/remove_product/<pid>, GET /orders/user/<uid>, GET /orders/<oid>/products

## Testing
Import ecommerce_api.postman_collection.json into Postman.
Use Body → raw → JSON for POST/PUT.
