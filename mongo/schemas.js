function validate(coll, schema) {
  db.runCommand({
    collMod: coll,
    validator: { $jsonSchema: schema },
    validationLevel: "strict",
    validationAction: "error",
  });
}

validate("customers", {
  bsonType: "object",
  required: ["customer_id", "name", "segment", "city", "warehouse_id"],
  properties: {
    customer_id: { bsonType: "string", pattern: "^CUS-[0-9]{4}$" },
    segment: { enum: ["retail", "wholesale", "industry"] },
    credit_limit: { bsonType: "number", minimum: 0 },
    created_at: { bsonType: "date" },
    location: { bsonType: "object", required: ["type", "coordinates"] },
  },
});

validate("suppliers", {
  bsonType: "object",
  required: [
    "supplier_id",
    "name",
    "country",
    "rating",
    "contacts",
    "warehouse_ids",
  ],
  properties: {
    supplier_id: { bsonType: "string", pattern: "^SUP-[0-9]{3}$" },
    rating: { bsonType: "number", minimum: 0, maximum: 5 },
    contacts: {
      bsonType: "array",
      minItems: 1,
      items: { bsonType: "object", required: ["name", "email"] },
    },
    certifications: { bsonType: "array", items: { bsonType: "string" } },
    warehouse_ids: { bsonType: "array", minItems: 1 },
  },
});

validate("orders", {
  bsonType: "object",
  required: [
    "order_id",
    "customer_id",
    "warehouse_id",
    "order_date",
    "status",
    "lines",
    "total_amount",
  ],
  properties: {
    order_id: { bsonType: "string", pattern: "^ORD-[0-9]{5}$" },
    order_date: { bsonType: "date" },
    status: {
      enum: ["delivered", "shipped", "processing", "cancelled", "delayed"],
    },
    total_amount: { bsonType: "number", minimum: 0 },
    lines: {
      bsonType: "array",
      minItems: 1,
      maxItems: 20,
      items: {
        bsonType: "object",
        required: ["sku", "qty", "unit_price"],
        properties: {
          qty: { bsonType: "number", minimum: 1 },
          unit_price: { bsonType: "number", minimum: 0 },
        },
      },
    },
  },
});

validate("inventory", {
  bsonType: "object",
  required: ["warehouse_id", "sku", "quantity", "reorder_level"],
  properties: {
    quantity: { bsonType: "number", minimum: 0 },
    reorder_level: { bsonType: "number", minimum: 0 },
  },
});

db.customers.createIndex({ customer_id: 1 }, { unique: true });
db.suppliers.createIndex({ supplier_id: 1 }, { unique: true });
db.orders.createIndex({ order_id: 1 }, { unique: true });
db.inventory.createIndex({ warehouse_id: 1, sku: 1 }, { unique: true });
db.products.createIndex({ sku: 1 }, { unique: true });
db.sites.createIndex({ site_id: 1 }, { unique: true });
db.routes.createIndex({ route_id: 1 }, { unique: true });
db.customers.createIndex({ location: "2dsphere" });
