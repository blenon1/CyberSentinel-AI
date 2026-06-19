# Rapport de Conformité RGPD — CyberSentinel AI

> Généré le 2026-06-19T10:03:25.709240+00:00

**Projet :** CyberSentinel AI  
**Responsable :** Équipe CyberSentinel AI  
**Finalité :** Détection de cyberattaques en temps réel à des fins de recherche  
**Base légale :** Intérêt légitime (sécurité des systèmes d'information)  

## Données à Caractère Personnel

- **cicids2017_raw** (raw) : `src_ip, dst_ip` — SHA-256 + sel fixe avant gold
- **cicids2017_processed** (processed) : `src_ip, dst_ip` — SHA-256 + sel fixe avant gold

## Mesures Techniques

- Pseudonymisation des adresses IP (SHA-256 + sel)
- Chiffrement des données au repos (MinIO/S3 SSE)
- Contrôle d'accès RBAC sur les couches de données
- Journalisation de tous les accès
- Politique de rétention des données définie
- Données entraînement uniquement issues de CICIDS2017 (dataset public)

## Durées de Rétention

- **raw** : 90 jours
- **processed** : 1 an
- **gold** : 3 ans
- **quarantine** : 30 jours

## Droits des Personnes

- Droit d'accès (Art. 15 RGPD)
- Droit de rectification (Art. 16)
- Droit à l'effacement (Art. 17)
- Droit à la portabilité (Art. 20)