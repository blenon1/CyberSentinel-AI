// CyberSentinel AI — Initialisation MongoDB
db = db.getSiblingDB("cybersentinel");

db.createCollection("raw_logs");
db.createCollection("simulated_logs");
db.createCollection("processed_logs");

db.raw_logs.createIndex({ timestamp: -1 });
db.raw_logs.createIndex({ label: 1 });
db.simulated_logs.createIndex({ timestamp: -1 });
db.processed_logs.createIndex({ timestamp: -1, risk_level: 1 });

print("MongoDB cybersentinel initialisé.");
