# OWASP: secrets management and CI/CD boundaries

Source: https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html
Retrieved: 2026-12-18T04:55:50.986185+00:00
Original response SHA-256: 60ae5452b367eee9be3ddc633d0d9b8c508d7cab865d97b6e6fc044ece39c830

Editorial evidence note (paraphrase; not a reproduction of the source):

OWASP recommends least privilege, controlled secret delivery, rotation, auditing, and separation of secrets across environments. CI/CD should receive only the access necessary for its job; sensitive backups and encryption keys also need restricted access.
