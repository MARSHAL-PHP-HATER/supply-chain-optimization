use("supply_chain");
// Index de performance (à appliquer après schemas.js)
db.orders.createIndex({ customer_id: 1, order_date: -1 });
db.orders.createIndex({ status: 1, warehouse_id: 1, order_date: -1 });