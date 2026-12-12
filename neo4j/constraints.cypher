// Contraintes d'unicité sur les identifiants métier
CREATE CONSTRAINT supplier_id IF NOT EXISTS FOR (n:Supplier) REQUIRE n.supplier_id IS UNIQUE;
CREATE CONSTRAINT warehouse_id IF NOT EXISTS FOR (n:Warehouse) REQUIRE n.site_id IS UNIQUE;
CREATE CONSTRAINT platform_id IF NOT EXISTS FOR (n:Platform) REQUIRE n.site_id IS UNIQUE;
CREATE CONSTRAINT customer_id IF NOT EXISTS FOR (n:Customer) REQUIRE n.customer_id IS UNIQUE;
CREATE CONSTRAINT product_sku IF NOT EXISTS FOR (n:Product) REQUIRE n.sku IS UNIQUE;
CREATE CONSTRAINT route_id IF NOT EXISTS FOR ()-[r:ROUTE_TO]-() REQUIRE r.route_id IS UNIQUE;

// Index sur les propriétés souvent filtrées
CREATE INDEX warehouse_region IF NOT EXISTS FOR (n:Warehouse) ON (n.region);
CREATE INDEX customer_city IF NOT EXISTS FOR (n:Customer) ON (n.city);
CREATE INDEX product_category IF NOT EXISTS FOR (n:Product) ON (n.category);