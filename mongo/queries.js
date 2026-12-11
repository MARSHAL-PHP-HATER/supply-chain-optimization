use("supply_chain");

// ============================================================
// Q1 : Commandes en retard d'un entrepôt, les plus récentes d'abord
// Question métier : quelles commandes de l'entrepôt WH-01 sont en retard ?
// ============================================================
db.orders.find(
  { status: "delayed", warehouse_id: "WH-01" },
  { order_id: 1, customer_id: 1, order_date: 1, total_amount: 1 }
).sort({ order_date: -1 });

// ============================================================
// Q2 : Produits à réapprovisionner (stock sous le seuil)
// Question métier : quels produits sont sous leur seuil de réapprovisionnement ?
// ============================================================
db.inventory.find(
  { $expr: { $lt: ["$quantity", "$reorder_level"] } },
  { warehouse_id: 1, sku: 1, quantity: 1, reorder_level: 1 }
);

// ============================================================
// Q3 : Fournisseurs marocains certifiés ISO 9001 et bien notés
// Question métier : quels fournisseurs locaux sont fiables ?
// ============================================================
db.suppliers.find(
  { country: "Maroc", certifications: "ISO 9001", rating: { $gte: 4 } },
  { name: 1, rating: 1, lead_time_days: 1 }
).sort({ rating: -1 });

// ============================================================
// Q4 : Clients à moins de 100 km de Casablanca (index 2dsphere)
// Question métier : quels clients sont dans la zone de Casablanca ?
// ============================================================
db.customers.find(
  { location: { $near: {
      $geometry: { type: "Point", coordinates: [-7.59, 33.57] },
      $maxDistance: 100000 } } },
  { name: 1, city: 1 }
);

// ============================================================
// Q5 (pipeline 1, $group) : Chiffre d'affaires mensuel par entrepôt
// Question métier : comment évolue le CA de chaque entrepôt (hors annulées) ?
// ============================================================
db.orders.aggregate([
  { $match: { status: { $ne: "cancelled" } } },
  { $group: {
      _id: { wh: "$warehouse_id",
             month: { $dateToString: { format: "%Y-%m", date: "$order_date" } } },
      ca: { $sum: "$total_amount" },
      nb: { $sum: 1 } } },
  { $sort: { "_id.wh": 1, "_id.month": 1 } }
]);

// ============================================================
// Q6 (pipeline 2, $unwind + $lookup) : Top 10 produits avec leur fournisseur
// Question métier : quels produits rapportent le plus et qui les fournit ?
// ============================================================
db.orders.aggregate([
  { $unwind: "$lines" },
  { $group: {
      _id: "$lines.sku",
      qty: { $sum: "$lines.qty" },
      ca: { $sum: { $multiply: ["$lines.qty", "$lines.unit_price"] } } } },
  { $sort: { ca: -1 } },
  { $limit: 10 },
  { $lookup: { from: "products", localField: "_id", foreignField: "sku", as: "p" } },
  { $unwind: "$p" },
  { $lookup: { from: "suppliers", localField: "p.supplier_id",
               foreignField: "supplier_id", as: "s" } },
  { $unwind: "$s" },
  { $project: { _id: 0, sku: "$_id", name: "$p.name",
                fournisseur: "$s.name", qty: 1, ca: 1 } }
]);

// ============================================================
// Q7 (pipeline 3, $facet) : Tableau de bord des commandes en une requête
// Question métier : répartition par statut, par montant, et meilleurs clients
// ============================================================
db.orders.aggregate([
  { $facet: {
      par_statut: [ { $group: { _id: "$status", n: { $sum: 1 } } } ],
      tranches_montant: [
        { $bucket: { groupBy: "$total_amount",
                     boundaries: [0, 2000, 5000, 10000, 50000],
                     default: "50000+",
                     output: { n: { $sum: 1 } } } } ],
      top_clients: [
        { $group: { _id: "$customer_id", ca: { $sum: "$total_amount" } } },
        { $sort: { ca: -1 } },
        { $limit: 5 } ]
  } }
]);

// ============================================================
// Q8 (pipeline 4) : Taux de livraisons en retard par entrepôt
// Question métier : quels entrepôts livrent le plus souvent après la date promise ?
// ============================================================
db.orders.aggregate([
  { $match: { status: "delivered" } },
  { $addFields: { late: { $gt: ["$shipping.delivered_date", "$shipping.promised_date"] } } },
  { $group: { _id: "$warehouse_id",
              livrees: { $sum: 1 },
              en_retard: { $sum: { $cond: ["$late", 1, 0] } } } },
  { $project: { livrees: 1, en_retard: 1,
                taux_retard: { $round: [
                  { $multiply: [{ $divide: ["$en_retard", "$livrees"] }, 100] }, 1] } } },
  { $sort: { taux_retard: -1 } }
]);