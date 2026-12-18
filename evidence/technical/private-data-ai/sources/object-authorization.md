# OWASP: object-level authorization

Source: https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/
Retrieved: 2026-12-18T04:55:50.413204+00:00
Original response SHA-256: 838060e500f0616879a90bc17077d23f9da72eb8946a53d959a46f8ed5c9249e

Editorial evidence note (paraphrase; not a reproduction of the source):

OWASP recommends checking whether the caller may perform the requested action on each requested object. A valid identity token alone does not establish permission to access another tenant’s records.
